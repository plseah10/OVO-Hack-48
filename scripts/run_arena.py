"""Runs the live agent on every labelled email. Needs ADAPTION_API_KEY.

Writes arena/answers.json (everything) and arena/triage.csv (category, risk and priority at a glance).
No official format was published, so arena/README.md documents ours.
"""

import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from scripts.evaluate import score
from src.dataset import SETS, load, received
from src.models import ROOT, load_creator
from src.pipeline import process


def answer(r):
    f, t = r.facts, r.triage
    return {
        "email_id": r.email.id,
        "category": t.category,
        "risk_level": t.risk,
        "priority": t.priority,
        "priority_reasons": t.why,
        "risk_score": r.risk.score,
        "risk_reasons": r.risk.reasons,
        "next_step": t.next_step,
        "action": r.decision.action,
        "route": r.route.to,
        "route_reasons": r.route.reasons,
        "deal": {
            "brand": f.brand,
            "contact": f.contact,
            "campaign": f.campaign,
            "platform": f.platform,
            "budget": f.budget,
            "budget_usd": [f.budget_low, f.budget_high] if f.budget_low is not None else None,
            "deliverables": f.deliverables,
            "deadline": f.deadline,
            "go_live_by": t.live_by,
            "respond_by": f.respond_by,
            "reply_by": t.reply_by,
            "usage": f.usage,
            "exclusivity": f.exclusivity,
            "payment_terms": f.payment_terms,
            "missing": t.missing,
        },
        "reply": r.draft,
        "models": {"reader": r.reader, "writer": r.writer},
    }


def main():
    creator, every = load_creator(), []
    with ThreadPoolExecutor(3) as pool:
        for name in SETS:
            items = load(ROOT / "data" / f"{name}_emails.txt")
            results = list(pool.map(lambda it: process(received(it), creator), items))
            print(name, json.dumps(score(items, results)), flush=True)
            every += [(name, it, r) for it, r in zip(items, results)]
    (ROOT / "var").mkdir(exist_ok=True)
    (ROOT / "var" / "arena_results.json").write_text(
        json.dumps([r.model_dump() for _, _, r in every], ensure_ascii=False), encoding="utf-8"
    )
    spare = [r.email.id for _, _, r in every if "backup" in r.reader or "backup" in (r.writer or "")]
    if spare:
        sys.exit(
            f"These emails used the offline backup, so nothing was written: {', '.join(spare)}. Check ADAPTION_API_KEY and try again."
        )
    out = ROOT / "arena"
    (out / "answers.json").write_text(
        json.dumps([answer(r) for _, _, r in every], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with open(out / "triage.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "Email ID",
                "Set",
                "Subject",
                "Category",
                "Risk",
                "Priority",
                "Why this priority",
                "Why this risk",
                "Next step",
            ]
        )
        for name, it, r in every:
            t = r.triage
            w.writerow(
                [
                    it["id"],
                    name,
                    it["subject"],
                    t.category,
                    t.risk,
                    t.priority,
                    ". ".join(t.why),
                    ". ".join(r.risk.reasons) or "No warning signs",
                    t.next_step,
                ]
            )
    print(f"Wrote {len(every)} answers to {out}")


if __name__ == "__main__":
    main()
