"""Step 1: raw message to plain text, links and sender details."""

import email
import re
from email import policy
from html.parser import HTMLParser

from .models import Email


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.links, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        if tag in ("p", "br", "div", "li", "tr"):
            self.out.append("\n")
        if tag == "a":
            self.links += [v for k, v in attrs if k == "href" and v]

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def strip_quoted(text):
    text = re.split(
        r"\n\s*On [^\n]{5,200}(?:\n[^\n]{0,100})?wrote:\s*\n|\n-{3,} ?(?:Original|Forwarded) message", text
    )[0]
    return "\n".join(x for x in text.split("\n") if not x.startswith(">"))


def clean(raw: bytes, id="", thread_id="") -> Email:
    m = email.message_from_bytes(raw, policy=policy.default)
    part, links = m.get_body(("plain", "html")), []
    text = part.get_content() if part else ""
    if part and part.get_content_type() == "text/html":
        p = _Text()
        p.feed(text)
        text, links = "".join(p.out), p.links
    text = strip_quoted(text.replace("\r\n", "\n"))
    text = re.sub(r"[ \t\u00a0]+", " ", re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", text))
    text = re.sub(r" ?\n ?", "\n", re.sub(r"\n{3,}", "\n\n", text)).strip()
    # Only the first result, added by the receiving server, can be trusted.
    auth = str((m.get_all("Authentication-Results") or [""])[0])
    ok = re.search(r"dmarc=(\w+)", auth) if auth.startswith("mx.google.com") else None
    sender = str(m.get("From", ""))
    return Email(
        id=id,
        thread_id=thread_id,
        message_id=str(m.get("Message-ID", "")),
        sender=sender,
        reply_to=str(m.get("Reply-To", "")),
        subject=str(m.get("Subject", "")),
        body=text,
        links=list(dict.fromkeys(links + re.findall(r"https?://[^\s<>\")]+", text))),
        attachments=[a.get_filename() or "unnamed" for a in m.iter_attachments()],
        auth="missing" if not ok else "pass" if ok[1] == "pass" else "fail",
        bulk=bool(
            m.get("List-Unsubscribe")
            or str(m.get("Precedence", "")).lower() in ("bulk", "list", "junk")
            or str(m.get("Auto-Submitted", "no")).lower() != "no"
            or re.search(r"no-?reply@", sender, re.I)
        ),
    )
