"""A pretend Gmail server on this computer. It copies the Gmail API calls we use.

Nothing leaves the machine: "sent" replies are only stored in memory.
Run: python -m scripts.fake_gmail
"""

import email
import json
import re
import threading
import time
import uuid
from email import policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from src.dataset import people
from src.mailbox import b64, unb64

API = "/gmail/v1/users/me/messages"


class Store:
    def __init__(self):
        self.mail, self.lock = {}, threading.Lock()
        self.people = people()  # every mailbox that exists in this pretend world

    def add(self, raw, labels, thread=None):
        id = uuid.uuid4().hex[:16]
        self.mail[id] = {
            "id": id,
            "threadId": thread or id,
            "labelIds": labels,
            "raw": raw,
            "internalDate": str(int(time.time() * 1000)),
        }
        return self.mail[id]

    def deliver(self, raw, auth):
        # Like Gmail: discard any result the sender forged, then add our own.
        m = email.message_from_bytes(raw, policy=policy.default)
        del m["Authentication-Results"]
        head = f"Authentication-Results: mx.google.com; spf={auth}; dkim={auth}; dmarc={auth}\r\n".encode()
        parent = re.findall(r"<[^>]+>", str(m.get("In-Reply-To", "")))
        thread = next((x["threadId"] for x in self.mail.values() for p in parent if p.encode() in x["raw"]), None)
        return self.add(head + m.as_bytes(), ["INBOX", "UNREAD"], thread)


def view(m, full=False):
    out = {k: m[k] for k in ("id", "threadId")}
    return {**out, "labelIds": m["labelIds"], "internalDate": m["internalDate"], "raw": b64(m["raw"])} if full else out


def make_server(port=8025):
    store = Store()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, body):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/sim/mailbox":
                return self.reply(200, {"exists": q.get("address", [""])[0].lower() in store.people})
            with store.lock:
                if u.path == API:
                    want, at, size = (
                        set(q.get("labelIds", [])),
                        int(q.get("pageToken", ["0"])[0]),
                        int(q.get("maxResults", ["100"])[0]),
                    )
                    hits = [m for m in reversed(store.mail.values()) if want <= set(m["labelIds"])]
                    out = {"messages": [view(m) for m in hits[at : at + size]], "resultSizeEstimate": len(hits)}
                    if at + size < len(hits):
                        out["nextPageToken"] = str(at + size)
                    return self.reply(200, out)
                m = store.mail.get(u.path.removeprefix(API + "/"))
                return self.reply(200, view(m, True)) if m else self.reply(404, {"error": {"code": 404}})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            with store.lock:
                if self.path == "/sim/deliver":
                    return self.reply(200, view(store.deliver(unb64(body["raw"]), body.get("auth", "pass"))))
                if self.path == API + "/send":
                    return self.reply(200, view(store.add(unb64(body["raw"]), ["SENT"], body.get("threadId"))))
                hit = re.fullmatch(re.escape(API) + r"/(\w+)/modify", self.path)
                if hit and hit[1] in store.mail:
                    m = store.mail[hit[1]]
                    m["labelIds"] = [x for x in m["labelIds"] if x not in body.get("removeLabelIds", [])] + body.get(
                        "addLabelIds", []
                    )
                    return self.reply(200, view(m))
            self.reply(404, {"error": {"code": 404}})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.store = store
    return server


if __name__ == "__main__":
    print("Pretend Gmail running at http://127.0.0.1:8025 (Ctrl+C to stop)")
    make_server().serve_forever()
