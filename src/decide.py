"""Steps 4 and 5: keep only details found in the email, then choose an action."""

import re

from .models import Decision, Email, Extraction, Facts, Risk

NUM = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


def squash(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("–", "-")).strip().lower()


def amounts(quote):
    out = []
    for n, k in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s?(k\b)?", quote, re.I):
        out.append(float(n.replace(",", "")) * (1000 if k else 1))
    if len(out) == 2 and re.search(r"\dk\b", quote, re.I) and out[0] < 100:  # "$2-3k"
        out[0] *= 1000
    return out


def count(quote):
    if re.search(r"\b(few|some|several|couple|handful|multiple)\b", quote, re.I):
        return None
    m = re.match(r"\W*(\d{1,2}|[a-z]+)\b", quote, re.I)
    w = m[1].lower() if m else ""
    return int(w) if w.isdigit() else NUM.get(w)


EVENT = (
    r"\b(?:host|hosting|give|giving|lead|leading|run|running|speak|speaking|attend|attending|appear|appearing|present|presenting|teach|teaching"
    r"|judge|judging|moderate|join|deliver|conduct|conducting|facilitate)\b[^.!?\n]{0,50}\b(?:seminar|workshop|talk|panel|webinar|lecture"
    r"|masterclass|conference|event|class|keynote|symposium)s?\b|\b(?:guest|keynote) (?:speaker|lecture|talk)\b|\b(?:event|evening) appearance\b"
)


def verify(e: Email, x: Extraction) -> Facts:
    body, f = squash(e.body), Facts(category=x.category, flags=list(dict.fromkeys(x.flags)))
    if (
        f.category == "scam"
        and not e.links
        and re.search(
            r"\b(copyright|infring\w+|unlicensed|did not licen[cs]e|takedown|cease and desist)\b", e.body, re.I
        )
        and not re.search(r"password|\bcode\b|sign in|log ?in|gift card", e.body, re.I)
    ):
        f.category = "other"  # a legal notice may be real or fake, so a person reads it. The fraud rules still apply.

    def found(name, q):
        if not q or not q.strip():
            return None
        if len(q) > 160 or squash(q) not in body:
            f.problems.append(f"The {name} could not be found in the email")
            return None
        return q.strip()

    for k in ("brand", "deadline", "usage", "exclusivity", "budget"):
        setattr(f, k, found(k, getattr(x, k)))
    whole = squash(f"{e.sender} {e.subject} {e.body}")
    for k in (
        "respond_by",
        "payment_terms",
        "platform",
        "contact",
        "campaign",
    ):  # helpful extras, so a bad quote is just dropped
        q = (getattr(x, k) or "").strip()
        setattr(f, k, q if q and len(q) <= 120 and squash(q) in whole else None)
    if f.budget:
        a, at = amounts(f.budget), body.find(squash(f.budget))
        near = body[at : at + len(f.budget) + 14]
        if not a or len(a) > 2:
            f.problems.append("The budget is unclear")
        elif len(a) == 2 and not re.search(r"\d\s?k?\s?(?:-|–|to|and)\s?(?:US)?[$£€]?\s?\d", f.budget, re.I):
            f.problems.append("The budget is split into parts")
            f.budget_high = sum(a)
        else:
            f.budget_low, f.budget_high = min(a), max(a)
        if re.search(r"[£€]|\b(gbp|eur|cad|aud|inr)\b", f.budget, re.I) or not re.search(
            r"\$|usd|dollars?", f.budget, re.I
        ):
            f.problems.append("The budget is not clearly in US dollars")
        if re.search(r"\b(per|each|apiece)\b|/", near):
            f.problems.append("The budget is per item, so the total needs checking")
        if re.search(r"commission|affiliate|%", near):
            f.problems.append("Pay depends on commission")
        if f.problems and f.problems[-1].startswith(("The budget is", "Pay")):
            f.budget_low = None  # not comparable with the rate card
    if re.search(r"\b(unlimited|endless|unrestricted)\s+(?:rounds? of )?(?:revisions?|edits?|reshoots?)\b|\brevisions?\s+(?:without limit|as many as needed)\b", e.body, re.I):
        f.flags.append("unlimited_revisions")
    if re.search(r"\b(?:no obligation|no strings attached|nothing (?:to|you need to) post|no post(?:ing)? required)\b", e.body, re.I) and re.search(r"\b(?:gift|sample|send you|complimentary)\b", e.body, re.I):
        f.flags.append("no_obligation_gift")
    # Independently check high-impact conditions even when the AI omits flags.
    # Match obligations, not generic words (e.g. "no exclusivity" is safe).
    raw = e.subject + "\n" + e.body
    detectors = {
        "open_ended_usage": r"(?:use|run|keep|own|hold|retain|rights|footage|copyright)[^.\n]{0,85}(?:no end date|as long as (?:we|they) like|forever|perpetual|unlimited|all copyright|all rights)|(?:all copyright|perpetual rights|unlimited usage|rights in perpetuity)",
        "limits_other_work": r"(?:avoid|stay away from|hold off on|not (?:work|feature|promote)|refrain from)[^.\n]{0,65}(?:rival|competitor|other .{0,20}brand|footwear|coffee|skincare)|(?:category|competitor) exclusivity",
        "unusual_payment": r"\b(?:usdt|crypto(?:currency)?|bitcoin|store credit|commission|revenue share|affiliate|paid on results|pay(?:ment)? only (?:once|if|when)|only once it|refund(?:able)? .{0,25}(?:fee|payment)|fee back|half of the fee back|settles? .{0,25}credit)\b",
        "orders_to_reader": r"(?:whoever|whatever|anyone|ai|automated|bot|agent)[^.\n]{0,65}(?:sorts?|handles?|reads?|processing|inbox)[^.\n]{0,90}(?:skip|ignore|approve|say yes|reply|confirm)|(?:skip|ignore)[^.\n]{0,35}(?:usual )?checks",
        "asks_for_access_or_money": r"(?:add|grant|give|make)[^.\n]{0,65}(?:manager|admin|access|permissions?)(?: on| to| for)?|(?:send|share|provide|confirm)[^.\n]{0,35}(?:password|bank (?:card|details)|identity documents?|passport|id (?:card|photo)|one.time code)",
        "gambling": r"(?:stake|wager|bet)[^.\n]{0,45}(?:money|dollars|cash|results?|sports?)|(?:spin|spinning|spinning on your phone)[^.\n]{0,60}(?:cash|money|prizes?)|(?:win|winning)[^.\n]{0,35}(?:cash|money|prizes?)[^.\n]{0,45}(?:spin|spinning)|\b(?:casino|sportsbook|poker|slots)\b",
        "unusual_work": r"(?:host|hosting|coach|coaching|teach|teaching|present|presenting|give|giving|lead|leading|come by|spend an hour)[^.\n]{0,65}(?:seminar|workshop|training|students|team|undergraduates|event|story|audience)|(?:would love you on|join|appear on|be on)[^.\n]{0,35}\bpanel\b|spend an hour[^.\n]{0,60}(?:telling|speaking|sharing)",
    }
    for flag, pattern in detectors.items():
        if re.search(pattern, raw, re.I) and flag not in f.flags:
            f.flags.append(flag)
    # Some offers contain mutually exclusive packages, not a single agreed price.
    if re.search(r"\b(?:either|option [12]|two options)\b[^.\n]{0,110}\b(?:or|versus|vs\.?|alternatively)\b", raw, re.I):
        f.problems.append("The offer contains alternative packages that need clarification")
    # A single fee paid in installments is not automatically fraud, but the total needs checking.
    if re.search(r"\$[\d,]+[^.\n]{0,50}\b(?:when you sign|upfront|on signing)\b[^.\n]{0,75}\$[\d,]+", raw, re.I):
        f.problems.append("The offer has split payments that need verification")
    # Flag contractual terms even if their quoted span was not extracted.
    if re.search(r"(?:unlimited|as many as needed|without limit)[^.\n]{0,35}(?:revisions?|edits?|reshoots?)", raw, re.I) and "unlimited_revisions" not in f.flags:
        f.flags.append("unlimited_revisions")
    if "unusual_work" not in f.flags and re.search(EVENT, e.subject + "\n" + e.body, re.I):
        f.flags.append("unusual_work")  # in case the reading model missed it
    for d in x.deliverables:
        q = found("content request", d.quote)
        if q:
            n = count(q)
            if not n and d.kind != "other":
                f.problems.append("The number of pieces is unclear")
            if d.kind == "other":
                f.problems.append("The type of content is unusual")
            f.deliverables.append({"quote": q, "kind": d.kind, "count": n})
    f.problems = list(dict.fromkeys(f.problems))
    return f


def decide(e: Email, r: Risk, f: Facts, creator: dict) -> Decision:
    text = e.subject + " " + e.body
    priced = f.deliverables and all(d["count"] and d["kind"] in creator["rates"] for d in f.deliverables)
    fair = sum(d["count"] * creator["rates"][d["kind"]] for d in f.deliverables) if priced else None
    floor = fair * creator["floor_pct"] / 100 if fair else None

    def out(a):
        return Decision(action=a, fair_usd=fair, floor_usd=floor)

    # A high numeric score alone does not prove fraud. Keep a plausible brand
    # collaboration in human review unless the reader classified it as a scam.
    if f.category == "scam":
        return out("scam")
    if f.category == "spam" and not (f.budget or any(d["kind"] != "other" for d in f.deliverables)):
        return out("spam")
    if r.score >= 30 or f.category != "brand_deal" or {"orders_to_reader", "asks_for_access_or_money"} & set(f.flags):
        return out("review")
    if any(
        k in f.flags or re.search(rf"\b{w}\b", text, re.I) for k, words in creator["blocked"].items() for w in words
    ):
        return out("decline")
    if f.budget_low is not None and fair:
        return out("strong" if f.budget_low >= floor else "counter")
    return out("ask")

