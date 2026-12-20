"""Mail client that speaks the Gmail REST API shape, limited to the local simulator. src/gmail.py is the real one."""

import base64
import json
from email.message import EmailMessage
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

LOCAL = "http://127.0.0.1:8025"


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode()


def unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class Mailbox:
    me = "Ava's team <ava@creator.example>"
    query = ""

    def __init__(self, base=LOCAL):
        if urlparse(base).hostname not in ("127.0.0.1", "localhost"):
            raise ValueError("Only the local simulator is allowed here. Use GmailBox for a real mailbox.")
        self.base = base

    def _headers(self):
        return {"Content-Type": "application/json"}

    def _call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = Request(self.base + path, data=data, headers=self._headers())
        with urlopen(req, timeout=10) as r:
            return json.loads(r.read())

    def unread(self) -> list[str]:
        ids, token = [], None
        while True:
            q = [("labelIds", "INBOX"), ("labelIds", "UNREAD")] + ([("q", self.query)] if self.query else [])
            q += [("pageToken", token)] if token else []
            page = self._call("/gmail/v1/users/me/messages?" + urlencode(q))
            ids += [m["id"] for m in page.get("messages", [])]
            token = page.get("nextPageToken")
            if not token:
                return ids

    def get(self, id) -> tuple[bytes, str, float]:
        m = self._call(f"/gmail/v1/users/me/messages/{id}?format=raw")
        return unb64(m["raw"]), m["threadId"], int(m["internalDate"]) / 1000

    def mark_read(self, id):
        self._call(f"/gmail/v1/users/me/messages/{id}/modify", {"removeLabelIds": ["UNREAD"]})

    def send_reply(self, email, text) -> str:
        m = EmailMessage()
        m["To"], m["From"] = email.sender, self.me
        s = email.subject
        m["Subject"] = s if s.lower().startswith("re:") else "Re: " + s
        if email.message_id:
            m["In-Reply-To"] = m["References"] = email.message_id
        m["Auto-Submitted"] = "auto-replied"
        m.set_content(text)
        return self._call("/gmail/v1/users/me/messages/send", {"raw": b64(m.as_bytes()), "threadId": email.thread_id})[
            "id"
        ]

    def knows(self, address) -> bool:
        """Simulator only: does this made-up mailbox exist? Real Gmail has no such call."""
        return self._call("/sim/mailbox?" + urlencode({"address": address}))["exists"]

    def deliver(self, raw: bytes, auth="pass") -> str:
        """Simulator only: drop a message into the inbox as if a brand sent it."""
        return self._call("/sim/deliver", {"raw": b64(raw), "auth": auth})["id"]
