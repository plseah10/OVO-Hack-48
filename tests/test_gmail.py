"""The real Gmail client, run against the pretend server. No test contacts Google."""

import json
import threading
from urllib.parse import parse_qs, urlparse

import pytest

import src.mailbox
import src.pipeline
from scripts.connect_gmail import save
from scripts.fake_gmail import make_server
from src.dataset import load
from src.gmail import API, GmailBox
from src.models import ROOT, load_creator
from src.pipeline import Desk

S01 = next(i for i in load(ROOT / "data" / "test_emails.txt") if i["id"] == "s01")


class Creds:
    valid, token = True, "secret-token"

    def to_json(self):
        return json.dumps({"refresh_token": "r"})


@pytest.fixture
def real():
    s = make_server(0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    box = GmailBox(Creds(), "tester@gmail.com", 1234.9)
    assert box.base == API
    box.base = f"http://127.0.0.1:{s.server_address[1]}"
    yield box, s.store
    s.shutdown()
    s.server_close()


def test_reads_and_replies_as_the_connected_account(real, monkeypatch):
    box, store = real
    calls, opened = [], src.mailbox.urlopen

    def spy(req, **k):
        if req.full_url.startswith(box.base):  # workers left over from the app tests also use urlopen
            calls.append(req)
        return opened(req, **k)

    monkeypatch.setattr(src.mailbox, "urlopen", spy)
    thread = store.deliver(S01["raw"], "pass")["threadId"]
    clock = [1000.0]
    d = Desk(box, load_creator(), "rules", ":memory:", lambda: clock[0])
    d.poll()
    id = d.rows()[0]["id"]
    if d.rows()[0]["status"] == "queued":
        d.cancel(id)
    assert d.approve(id, "Thanks for writing!")
    out = next(m for m in store.mail.values() if "SENT" in m["labelIds"])
    assert b"<tester@gmail.com>" in out["raw"] and b"In-Reply-To: <s01@sim.example>" in out["raw"]
    assert out["threadId"] == thread
    assert calls and all(c.get_header("Authorization") == "Bearer secret-token" for c in calls)
    assert parse_qs(urlparse(calls[0].full_url).query)["q"] == ["after:1234 -from:me"]


def test_samples_cannot_reach_a_real_mailbox(real):
    with pytest.raises(RuntimeError):
        real[0].deliver(b"x")


def test_restart_remembers_mail_and_never_sends_by_itself(real, tmp_path):
    box, store = real
    clock, db, creator = [1000.0], tmp_path / "desk.db", load_creator()
    store.deliver(S01["raw"], "pass")
    d = Desk(box, creator, "rules", db, lambda: clock[0])
    d.poll()
    for before, after in (("queued", "waiting"), ("sending", "failed"), ("sent", "sent")):
        d.run("update mail set status=?, send_at=0", (before,))
        d.db.close()
        d = Desk(box, creator, "rules", db, lambda: clock[0])
        assert d.rows()[0]["status"] == after and d.release() == 0 and d.poll() == []
    d.db.close()
    assert not [m for m in store.mail.values() if "SENT" in m["labelIds"]]


def test_one_broken_email_does_not_block_the_rest(real, monkeypatch):
    box, store = real
    bad = store.deliver(S01["raw"].replace(b"s01@sim", b"bad@sim"), "pass")["id"]
    store.deliver(S01["raw"], "pass")
    ok = src.pipeline.clean
    monkeypatch.setattr(src.pipeline, "clean", lambda raw, id, t: 1 / 0 if id == bad else ok(raw, id, t))
    d = Desk(box, load_creator(), "rules", ":memory:")
    assert len(d.poll()) == 1 and d.unreadable == {bad} and d.poll() == []
    assert "UNREAD" in store.mail[bad]["labelIds"]


def test_expired_sign_in_says_what_to_do():
    from google.auth.exceptions import RefreshError

    class Expired(Creds):
        valid = False

        def refresh(self, request):
            raise RefreshError("invalid_grant")

    with pytest.raises(RuntimeError, match="connect_gmail"):
        GmailBox(Expired(), "a@gmail.com", 0).unread()


def test_reconnecting_keeps_the_start_time_and_loads(tmp_path):
    path = tmp_path / "token.json"
    with pytest.raises(RuntimeError, match="isn't connected"):
        GmailBox.load(path=path)

    class Full(Creds):
        def to_json(self):
            return json.dumps({"refresh_token": "r", "client_id": "c", "client_secret": "s"})

    save(Full(), "a@gmail.com", path, lambda: 100)
    save(Full(), "a@gmail.com", path, lambda: 200)
    box = GmailBox.load(path=path)
    assert box.account == "a@gmail.com" and box.query.startswith("after:100 ")
    save(Full(), "b@gmail.com", path, lambda: 300)
    assert GmailBox.load(path=path).query.startswith("after:300 ")
