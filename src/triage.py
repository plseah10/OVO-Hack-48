"""Category, risk level and priority for every email. Plain code, no AI.

Risk asks "could this hurt us?" and priority asks "how soon must a person look?", so they are separate.
A rushed deadline in a scam is never treated as a business deadline.
"""

from datetime import datetime, timedelta
import re

from .dates import asked_to_reply, month_only, resolve
from .models import Decision, Email, Facts, Risk, Triage

REPLY_SOON, LIVE_SOON = timedelta(days=3), timedelta(days=7)
NEXT_STEP = {
    "strong": "Show interest and ask for the brief and terms. Don't accept yet.",
    "counter": "The offer is below the usual rate. Share the rate and ask for the brief and terms.",
    "ask": "Ask for the missing details before spending time on it.",
    "decline": "Politely decline. This isn't a category the creator works with.",
    "review": "A person should read this before anyone replies.",
    "scam": "Don't pay, sign in, share codes or open anything. Check the sender another way if you need to.",
    "spam": "Ignore or archive. No reply needed.",
}


def level(score):
    return "high" if score >= 60 else "medium" if score >= 20 else "low"


def missing(f: Facts):
    out = [
        name
        for have, name in (
            (f.budget, "Budget"),
            (f.deliverables, "Content wanted"),
            (f.platform, "Platform"),
            (f.deadline, "Go-live date"),
        )
        if not have
    ]
    if month_only(f.deadline):
        out.append("Exact posting date")
    return (
        out
        + [name for have, name in ((f.usage, "Usage rights"), (f.payment_terms, "Payment terms")) if not have]
        + ["Campaign brief"]
    )


def deadlines(e: Email, f: Facts):
    """When an answer is needed, and when the content must be live."""
    if not e.received or "orders_to_reader" in f.flags:  # "say yes today" aimed at the inbox is a trick, not a deadline
        return None, None
    at = datetime.fromisoformat(e.received)
    return resolve(f.respond_by, at) or resolve(asked_to_reply(e.subject + "\n" + e.body), at), resolve(f.deadline, at)


def triage(e: Email, r: Risk, f: Facts, d: Decision) -> Triage:
    risk = level(r.score)
    if d.action not in ("scam", "spam"):
        if r.commercial_score >= 50:
            risk = "high"
        elif r.commercial_score >= 20 and risk == "low":
            risk = "medium"
    if d.action == "scam":
        return Triage(
            category="scam",
            risk=risk,
            priority="high",
            why=["Someone should be warned before anyone pays, signs in or opens anything"],
            next_step=NEXT_STEP["scam"],
        )
    if d.action == "spam" or f.category == "spam":
        return Triage(
            category="spam",
            risk=risk,
            priority="low",
            why=["It sells something to the creator"],
            next_step=NEXT_STEP[d.action],
        )
    real = f.category == "brand_deal" or f.budget or d.action == "decline"
    reply_by, live_by = deadlines(e, f)
    now, why = datetime.fromisoformat(e.received) if e.received else None, []
    if reply_by and reply_by - now <= REPLY_SOON:
        why.append(
            "The reply date has already passed"
            if reply_by < now
            else f"An answer is needed by {reply_by:%d %b %Y, %H:%M}"
        )
    if live_by and live_by - now <= LIVE_SOON:
        why.append(
            "The go-live date has already passed"
            if live_by < now
            else f"The content must be live by {live_by:%d %b %Y}"
        )
    # A specific time-sensitive selection request can be urgent even when the reader
    # did not extract a date. This affects priority, not fraud risk.
    urgency = bool(re.search(
        r"(?:choos(?:ing|e)|select(?:ing)?|finali[sz](?:ing|e)|shortlist|slot|lineup|decision)"
        r"[^.!?\n]{0,90}(?:today|tonight|tomorrow|within \d+ hours|this evening|by (?:monday|tuesday|wednesday|thursday|friday))"
        r"|(?:today|tonight|tomorrow|within \d+ hours)[^.!?\n]{0,90}"
        r"(?:choos(?:ing|e)|select(?:ing)?|finali[sz](?:ing|e)|shortlist|slot|lineup|decision)",
        e.subject + "\n" + e.body, re.I))
    if urgency and real and not why and "orders_to_reader" not in f.flags:
        why.append("The brand is making its creator selection soon")
    if why:
        priority = "high"
    elif real and (f.budget or (f.deliverables and f.deadline)):
        priority, why = "medium", ["It is a specific offer with no urgent date"]
    elif reply_by:
        priority, why = "medium", [f"An answer is needed by {reply_by:%d %b %Y}"]
    else:
        priority, why = "low", ["It has no budget, clear request or date" if real else "It isn't a brand offer"]
    if d.action == "decline" and priority == "medium":
        priority, why = "low", ["The creator doesn't work with this category"]
    return Triage(
        category="real_deal" if real else "other",
        risk=risk,
        priority=priority,
        why=why,
        next_step=NEXT_STEP[d.action],
        reply_by=reply_by.isoformat() if reply_by else None,
        live_by=live_by.isoformat() if live_by else None,
        missing=missing(f) if real and d.action != "decline" else [],
    )

