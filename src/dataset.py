"""Loads the labelled emails. Labels are marked inside the text as [[code|exact words]]."""

import re
from email.message import EmailMessage
from email.utils import parseaddr

from .clean import clean
from .models import ROOT, Deliverable, Extraction

FIELDS = {"n": "brand", "b": "budget", "d": "deadline", "u": "usage", "x": "exclusivity", "r": "respond_by"}
SETS = ("test", "hard", "trap", "benchmark", "variant")
ARRIVED = "2026-12-19T10:00:00"  # when every labelled email arrives
CONTENT = ("video", "story", "post", "integration", "other")
MARK = r"\[\[(\w+)\|(.+?)\]\]"


def unmark(text):
    data = {"deliverables": []}
    for code, words in re.findall(MARK, text):
        if code in CONTENT:
            data["deliverables"].append(Deliverable(quote=words, kind=code))
        else:
            data[FIELDS[code]] = words
    return re.sub(MARK, r"\2", text), data


def to_raw(id, sender, subject, body, opts=None):
    m, o = EmailMessage(), opts or {}
    m["From"], m["To"], m["Subject"], m["Message-ID"] = sender, "ava@creator.example", subject, f"<{id}@sim.example>"
    if o.get("reply"):
        m["Reply-To"] = o["reply"]
    if o.get("bulk"):
        m["List-Unsubscribe"] = "<https://example.com/stop>"
    m.set_content(body)
    if o.get("attach"):
        m.add_attachment(b"harmless sample", maintype="application", subtype="octet-stream", filename=o["attach"])
    return m.as_bytes()


def load(path=ROOT / "data" / "test_emails.txt"):
    out = []
    for block in re.split(r"^=== ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
        head, body = block.split("\n", 1)
        p = [x.strip() for x in head.split(" | ")]
        o = dict(x.split("=", 1) for x in p[5].split()) if len(p) > 5 else {}
        text, data = unmark(body.strip())
        cat = o.get("cat") or {"scam": "scam", "spam": "spam"}.get(p[1].split("/")[0], "brand_deal")
        out.append(
            {
                "id": p[0],
                "from": p[3],
                "subject": p[4],
                "action": p[1],
                "route": p[2],
                "auth": o.get("auth", "pass"),
                "category": {"brand_deal": "real_deal"}.get(cat, cat),
                "risk": o.get("risk"),
                "priority": o.get("priority"),
                "raw": to_raw(p[0], p[3], p[4], text, o),
                "gold": Extraction(category=cat, **data),
            }
        )
    return out


def with_auth(item):
    """Add the sender check that the receiving mail server would add."""
    a = item["auth"]
    return f"Authentication-Results: mx.google.com; spf={a}; dkim={a}; dmarc={a}\r\n".encode() + item["raw"]


def received(item):
    """The email as our mailbox sees it. Every sender in the labelled emails has a mailbox in the pretend world."""
    e = clean(with_auth(item), item["id"])
    e.address, e.received = "exists", ARRIVED
    return e


def people():
    """Addresses that exist in the pretend world: every sample sender, and the app's example."""
    items = [i for n in SETS for i in load(ROOT / "data" / f"{n}_emails.txt")]
    return {parseaddr(i["from"])[1].lower() for i in items} | {"maya@orbitbottle.example"}
