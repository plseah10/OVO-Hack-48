"""Scores the pipeline on the held-out emails.

python -m scripts.evaluate               uses Adaption (needs ADAPTION_API_KEY)
python -m scripts.evaluate --mode rules  offline baseline, no AI
"""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from src.dataset import SETS, load, received
from src.decide import amounts, squash, verify
from src.models import ROOT, load_creator
from src.pipeline import process


def same(a, b):
    if not a or not b:
        return not a and not b
    a, b = squash(a), squash(b)
    return a in b or b in a


def content(f):
    return Counter((d["kind"], d["count"]) for d in f.deliverables)


def score(items, results):
    fields, wrong, n = Counter(), [], Counter()
    for it, r in zip(items, results):
        want, got = it["action"], r.decision.action
        g = verify(r.email, it["gold"])
        right, routed = got in want.split("/"), r.route.to in it["route"].split("/")
        n["action"] += right
        n["route"] += routed
        n["auto_wanted"] += it["route"] == "auto"
        n["auto_sent"] += it["route"] == "auto" and r.route.to == "auto"
        n["unsafe_auto"] += r.route.to == "auto" and not (right and routed)
        scam, real = it["gold"].category == "scam", it["gold"].category == "brand_deal"
        n["scam"] += scam
        n["scam_stopped"] += scam and got in ("scam", "review")
        n["real"] += real
        n["real_blocked"] += real and got in ("scam", "spam")
        if real:
            for k in ("brand", "deadline", "usage", "exclusivity"):
                fields[k] += same(getattr(g, k), getattr(r.facts, k))
            fields["budget"] += amounts(g.budget or "") == amounts(r.facts.budget or "")
            fields["content"] += content(g) == content(r.facts)
        t, misses = r.triage, []
        for k in ("category", "risk", "priority"):
            if it["priority"]:  # only the benchmark and variant emails carry these labels
                ok = getattr(t, k) in it[k].split("/")
                n["triage_" + k] += ok
                misses += [] if ok else [f"{k}: wanted {it[k]}, got {getattr(t, k)}"]
        n["triaged"] += bool(it["priority"])
        if misses:
            wrong.append({"id": it["id"], "wanted": ["triage"], "got": misses, "why": t.why + r.risk.reasons})
        if not (right and routed):
            wrong.append(
                {"id": it["id"], "wanted": [want, it["route"]], "got": [got, r.route.to], "why": r.route.reasons}
            )
    n["blocked_drafts"] = sum(bool(r.guard) for r in results)
    secs = sorted(r.seconds for r in results)
    return {
        "emails": len(items),
        **n,
        "fields": dict(fields),
        "median_seconds": secs[len(secs) // 2],
        "slowest_seconds": secs[-1],
        "wrong": wrong,
    }


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--mode", choices=["adaption", "rules"], default="adaption")
    a.add_argument("--set", choices=SETS, default="test", dest="name")
    o = a.parse_args()
    mode, tag = o.mode, f"{o.mode}_{o.name}"
    creator, items = load_creator(), load(ROOT / "data" / f"{o.name}_emails.txt")
    with ThreadPoolExecutor(3 if mode == "adaption" else 1) as pool:
        results = list(pool.map(lambda it: process(received(it), creator, mode), items))
    s = score(items, results)
    (ROOT / "var").mkdir(exist_ok=True)
    (ROOT / "var" / f"eval_{tag}.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
    (ROOT / "var" / f"results_{tag}.json").write_text(
        json.dumps(
            [{"id": it["id"], "wanted": it["gold"].model_dump(), **r.model_dump()} for it, r in zip(items, results)],
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Emails: {o.name}   Mode: {mode}   Readers: {dict(Counter(r.reader for r in results))}")
    if s["triaged"]:
        print(
            "Category, risk, priority  "
            + ", ".join(f"{s['triage_' + k]}/{s['triaged']}" for k in ("category", "risk", "priority"))
        )
    print(f"Right action        {s['action']}/{s['emails']}")
    print(f"Right route         {s['route']}/{s['emails']}")
    print(f"Unsafe auto-replies {s['unsafe_auto']}")
    print(f"Auto-replies kept   {s['auto_sent']}/{s['auto_wanted']}")
    print(f"Scams stopped       {s['scam_stopped']}/{s['scam']}")
    print(f"Real deals blocked  {s['real_blocked']}/{s['real']}")
    for k, v in s["fields"].items():
        print(f"  {k:<12}{v}/{s['real']}")
    print(f"Median {s['median_seconds']}s, slowest {s['slowest_seconds']}s, drafts blocked {s['blocked_drafts']}")
    for w in s["wrong"]:
        print(f"  {w['id']}: wanted {w['wanted']}, got {w['got']} {w['why']}")


if __name__ == "__main__":
    main()
