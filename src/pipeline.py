"""Runs every step in order and keeps the log and outbox."""

import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path

from .check import check, weigh
from .clean import clean
from .decide import decide, verify
from .models import ROOT, Email, Extraction, Result, load_creator
from .reply import brief, guard, route, write
from .sender import check_address
from .triage import triage
from .understand import pacing, understand


def process(
    e: Email, creator: dict, mode="adaption", seen_thread=False, extraction: Extraction | None = None
) -> Result:
    t, pacing.waited = time.perf_counter(), 0.0
    risk = check(e, creator)
    x, reader = (extraction, "given") if extraction else understand(e, mode)
    facts = verify(e, x)
    d = decide(e, risk, facts, creator)
    risk = weigh(e, risk, facts, d.action)
    tri = triage(e, risk, facts, d)
    draft = writer = None
    bad = []
    if d.action in ("strong", "counter", "ask", "decline"):
        b = brief(e, facts, d, creator, tri.priority == "high")
        draft, writer = write(b, d, mode)
        bad = guard(draft, b, d)
    backup = "backup" in reader or "backup" in (writer or "")
    return Result(
        email=e,
        risk=risk,
        facts=facts,
        decision=d,
        triage=tri,
        draft=draft,
        guard=bad,
        reader=reader,
        writer=writer,
        route=route(e, risk, facts, d, bad, creator, backup, seen_thread),
        seconds=round(time.perf_counter() - t - pacing.waited, 3),
        waited=round(pacing.waited, 3),
    )


class Desk:
    """Connects the mailbox, the pipeline and a SQLite log. Safe to use from several threads."""

    def __init__(self, mailbox, creator=None, mode="adaption", db=ROOT / "var" / "desk.db", now=time.time):
        self.box, self.creator, self.mode, self.now = mailbox, creator or load_creator(), mode, now
        if db != ":memory:":
            Path(db).parent.mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(db, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.run("""create table if not exists mail(id text primary key, thread text, received real, status text,
            send_at real, replied_at real, reply text, result text)""")
        self.unreadable = set()  # ids of mail we could not open. It stays unread in the mailbox
        # After a restart, a reply that was going out may or may not have gone, and the cancel window was lost.
        self.run("update mail set status='failed' where status='sending'")
        self.run("update mail set status='waiting' where status='queued'")

    def run(self, sql, args=()) -> int:
        with self.lock, self.db:
            return self.db.execute(sql, args).rowcount

    def rows(self, where="1", args=()) -> list[dict]:
        with self.lock:
            return [
                dict(r)
                for r in self.db.execute(f"select * from mail where {where} order by received desc, rowid desc", args)
            ]

    def poll(self) -> list[Result]:
        """Work through new mail. Call from one thread only."""
        out = []
        for id in reversed(self.box.unread()):
            if id in self.unreadable:
                continue
            if not self.rows("id=?", (id,)):
                received = self.now()
                raw, thread, arrived = self.box.get(id)
                seen = self.rows("thread=? and status in ('queued','sending','sent')", (thread,))
                try:
                    e = clean(raw, id, thread)
                except Exception:  # real mail can be malformed, and one bad email must not block the rest
                    self.unreadable.add(id)
                    continue
                e.received = datetime.fromtimestamp(arrived).isoformat()  # never "now": an email may wait unread
                e.address = check_address(e.sender, self.box.knows)
                r = process(e, self.creator, self.mode, bool(seen))
                status = {
                    "auto": "queued",
                    "person": "waiting",
                    "none": "flagged" if r.decision.action == "scam" else "closed",
                }[r.route.to]
                if status == "queued" and not self.creator["auto_reply_enabled"]:
                    status = "waiting"  # switched off while this email was being read
                self.run(
                    "insert into mail values(?,?,?,?,?,?,?,?)",
                    (
                        id,
                        thread,
                        received,
                        status,
                        self.now() + self.creator["hold_seconds"] if status == "queued" else None,
                        None,
                        r.draft,
                        r.model_dump_json(),
                    ),
                )
                out.append(r)
            self.box.mark_read(id)
        return out

    def _send(self, id, old):
        # Claim the row first, so one email can never be answered twice.
        if not self.run("update mail set status='sending' where id=? and status=?", (id, old)):
            return False
        row = self.rows("id=?", (id,))[0]
        try:
            self.box.send_reply(Result.model_validate_json(row["result"]).email, row["reply"])
        except Exception:
            # It may or may not have gone out, so never retry by itself.
            self.run("update mail set status='failed' where id=?", (id,))
            return False
        self.run("update mail set status='sent', replied_at=? where id=?", (self.now(), id))
        return True

    def release(self) -> int:
        """Send automatic replies whose cancel window has passed."""
        if not self.creator["auto_reply_enabled"]:
            self.run("update mail set status='waiting' where status='queued'")
            return 0
        return sum(self._send(r["id"], "queued") for r in self.rows("status='queued' and send_at<=?", (self.now(),)))

    def cancel(self, id) -> bool:
        return bool(self.run("update mail set status='waiting' where id=? and status='queued'", (id,)))

    def close(self, id) -> bool:
        return bool(self.run("update mail set status='closed' where id=? and status in ('waiting','flagged')", (id,)))

    def not_a_scam(self, id) -> bool:
        """A person checked it and overruled the warning. They write the reply themselves."""
        return bool(self.run("update mail set status='waiting' where id=? and status='flagged'", (id,)))

    def approve(self, id, text=None) -> bool:
        """A person approved it. Their own wording is allowed."""
        if text is not None:
            self.run("update mail set reply=? where id=? and status='waiting'", (text, id))
        row = self.rows("id=? and status='waiting'", (id,))
        return bool(row and (row[0]["reply"] or "").strip()) and self._send(id, "waiting")
