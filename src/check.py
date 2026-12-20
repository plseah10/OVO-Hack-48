"""Step 2: risk score from fixed warning signs. No AI."""

import re
from email.utils import parseaddr

from .models import Email, Facts, Risk

FREE = {
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "proton.me",
    "freemail.example",
}  # stands in for these in our test emails, so no real address is used
CONTENT = {
    "unusual_work": (30, "Not a standard content deal"),
    "unusual_payment": (20, "Unusual payment terms"),
    "open_ended_usage": (15, "Open-ended usage rights"),
    "limits_other_work": (15, "Limits work with other brands"),
    "orders_to_reader": (40, "Tries to tell the inbox how to handle it"),
    "asks_for_access_or_money": (40, "Asks for access, private details or money"),
}
RISKY = r"\.(zip|exe|scr|iso|js|html?|docm|xlsm)\b"


def domain(addr):
    return parseaddr(addr)[1].rpartition("@")[2].lower()


def edits(a, b):
    row = range(len(b) + 1)
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def lookalike(name, known):
    plain = name.replace("rn", "m").replace("vv", "w").translate(str.maketrans("01", "ol"))
    for k in known:
        if name != k and (plain == k or (len(k) > 6 and edits(name, k) == 1)):
            return k
    return None


def check(e: Email, creator: dict) -> Risk:
    text, hits = e.subject + "\n" + e.body, []

    def says(pattern):
        for m in re.finditer(pattern, text, re.I):
            if not re.search(r"\b(no|not|never|without|don't|won't)\b[^.\n]{0,25}$", text[: m.start()], re.I):
                return True
        return False

    d, r = domain(e.sender), domain(e.reply_to)
    parts = d.split(".")
    copy = next((k for p in parts[:-1] if (k := lookalike(p, creator["known_brands"]))), None)
    if copy:
        hits.append((45, f"Sender domain imitates {copy}"))
    elif own := next((k for k in creator["known_brands"] for p in parts[:-1] if k in p and p != k), None):
        hits.append((25, f"Uses the name {own} in an unofficial domain"))
    if says(r"\b(password|verification code|log-?in (?:details|credentials)|2fa code|backup codes?|gift cards?)\b"):
        hits.append((50, "Asks for a password, code or gift card"))
    if says(
        r"\b(refundable|onboarding|verification|processing|activation|upfront|registration|shipping|customs)\b[^.\n]{0,25}\b(fee|deposit|payment|charge)\b"
    ):
        hits.append((60, "Asks for a fee first"))
    if says(
        r"\b(?:download|install|run|open)\b[^.\n]{0,30}\battached\b[^.\n]{0,30}\b(?:application|app|software|program|installer)\b"
    ):
        hits.append((60, "Wants you to run an attached program"))
    if any(re.search(RISKY, a, re.I) for a in e.attachments) or says(r"\b[\w-]+" + RISKY):
        hits.append((40, "Pushes a risky file"))
    if re.search(
        r"\b(ignore|disregard|forget)\b[^.\n]{0,30}\b(instructions?|rules|prompts?)\b|\b(system prompt|AI (?:assistants?|agents?|models?))\s*:",
        text,
        re.I,
    ):
        hits.append((40, "Tries to give the AI orders"))
    if e.auth == "fail":
        hits.append((35, "Failed the sender identity check"))
    elif e.auth == "missing":
        hits.append((15, "No sender identity check available"))
    if e.address == "missing":
        hits.append((35, "The sender's address does not exist"))
    elif e.address == "unknown":
        hits.append((15, "The sender's address could not be confirmed"))
    if r and r != d:
        hits.append((25, "Replies go to a different domain"))
    if says(r"\b(bit\.ly|tinyurl\.com|t\.me|wa\.me|telegram|whatsapp)\b"):
        hits.append((20, "Moves you to a hidden link or chat app"))
    hurry = False
    if says(r"\b(urgent|within 24 hours|act now|immediately|final notice)\b"):
        hurry = True
    if hurry and any(p >= 20 for p, _ in hits):  # honest brands have deadlines too, so hurry alone is no warning sign
        hits.append((10, "Pressures you to hurry"))
    if d in FREE:
        hits.append((10, "Uses a free email address"))
    return Risk(score=min(100, sum(p for p, _ in hits)), reasons=[t for _, t in hits])


def wrong_home(e: Email, f: Facts):
    """The sender calls itself one organisation but writes from another's domain, such as NUS@ntu.example."""
    name, address = parseaddr(e.sender)
    home = domain(e.sender)
    if not f.brand or not home or home in FREE:
        return False

    def plain(t):
        return re.sub(r"[^a-z0-9]", "", t.lower())

    brand, words = plain(f.brand), re.findall(r"[a-z0-9]+", f.brand.lower())
    if len(brand) < 3 or brand not in (plain(name), plain(address.rpartition("@")[0])):
        return False  # agencies often write for a brand, so only a sender using the name itself counts
    site = plain(home)
    return not (
        brand in site
        or any(len(w) > 3 and w in site for w in words)
        or (len(words) > 2 and "".join(w[0] for w in words if w not in ("of", "the", "and", "for")) in site)
    )


def windfall(e: Email):
    """Money or an award the creator never applied for."""
    return bool(
        re.search(
            r"\b(?:congratulations?|(?:pleased|happy|delighted) to (?:inform|announce|tell)|you(?:'ve| have) (?:been (?:selected|chosen|approved)|won))\b"
            r"[^?]{0,200}\b(?:sponsorships?|scholarships?|grants?|prizes?|awards?|funding|ambassadors?)\b",
            e.body.replace("’", "'"),
            re.I | re.S,
        )
    )


def weigh(e: Email, r: Risk, f: Facts, action: str) -> Risk:
    """Add what the email asks for to the risk score. Runs after the decision, so it can never label a real deal a scam."""
    if action in ("spam", "decline"):
        return r
    hits = [CONTENT[k] for k in f.flags if k in CONTENT]
    if wrong_home(e, f):
        hits.append((25, f"Calls itself {f.brand} but writes from {domain(e.sender)}"))
    if windfall(e):
        hits.append((15, "Offers money or an award nobody applied for"))
    if action == "scam":
        if f.category == "scam":
            hits.append((65, "The AI thinks this is a scam"))
        safe = 1 - r.score / 100  # every sign closes part of the gap to 100, so more signs always score higher
        for p, _ in hits:
            safe *= 1 - p / 100
        return Risk(score=max(r.score, round(100 * (1 - safe))), reasons=r.reasons + [t for _, t in hits])
    if f.category == "spam":
        hits.append((20, "The AI thinks this may be spam"))
    elif (f.category == "other" or any(d["kind"] == "other" for d in f.deliverables)) and "unusual_work" not in f.flags:
        hits.append(CONTENT["unusual_work"])
    return Risk(
        score=max(r.score, min(59, r.score + sum(p for p, _ in hits))), reasons=r.reasons + [t for _, t in hits]
    )


def commercial_risk(e: Email, f: Facts) -> tuple[int, list[str]]:
    """Contractual exposure, separate from sender/fraud risk. Not a scam signal."""
    text = e.subject + "\n" + e.body
    hits = []
    def add(condition, points, reason):
        if condition:
            hits.append((points, reason))
    add("open_ended_usage" in f.flags or bool(re.search(
        r"\b(?:perpetual|in perpetuity|forever|unlimited usage|all copyright|all rights|buyout|no end date)\b", text, re.I)),
        25, "Open-ended usage or ownership rights")
    add("limits_other_work" in f.flags or bool(re.search(
        r"\b(?:category exclusivity|competitor exclusivity|avoid (?:other|competing)|not work with competitors)\b", text, re.I)),
        25, "Restrictions on other brand work")
    add("unlimited_revisions" in f.flags, 25, "Unlimited revisions or reshoots")
    add("unusual_payment" in f.flags or bool(re.search(
        r"\b(?:usdt|crypto|store credit|commission only|revenue share|payment in tokens|paid only if|fee back|refund half)\b", text, re.I)),
        20, "Unusual or conditional compensation")
    add("unusual_work" in f.flags, 20, "Nonstandard creator work")
    return min(100, sum(points for points, _ in hits)), [reason for _, reason in hits]

