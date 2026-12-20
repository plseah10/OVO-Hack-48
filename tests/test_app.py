"""Drives the real app offline: deliver, hold, edit, approve and close."""

import json
import time

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from src.models import ROOT  # noqa: E402


def labels(a):
    return [b.label for b in a.button]


def until(a, ready, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        a.run()
        assert not a.exception, [e.value for e in a.exception]
        if ready(a):
            return a
        time.sleep(0.2)
    raise AssertionError(f"Timed out. Buttons: {labels(a)}")


def click(a, label):
    next(b for b in a.button if b.label == label).click()
    a.run()
    assert not a.exception, [e.value for e in a.exception]


def deliver(a, id):
    a.selectbox(key="pick").select(next(o for o in a.selectbox(key="pick").options if o.startswith(id + ":")))
    click(a, "Deliver sample")


@pytest.fixture
def app(monkeypatch):
    import streamlit as st

    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    monkeypatch.delenv("MAILBOX", raising=False)  # never touch a real mailbox
    st.cache_resource.clear()
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not a.exception, [e.value for e in a.exception]
    click(a, "Open the inbox")  # from the home page
    return a


def test_hold_edit_and_approve(app):
    assert not app.exception
    deliver(app, "c01")
    until(app, lambda a: "Hold for my approval" in labels(a))
    click(app, "Hold for my approval")
    until(app, lambda a: "Approve and send" in labels(a))
    box = next(t for t in app.text_area if t.label == "Your reply")
    good = box.value
    box.set_value(good + "\nWe accept.")
    app.run()
    assert any("commits" in e.value for e in app.error)
    assert next(b for b in app.button if b.label == "Approve and send").disabled
    next(t for t in app.text_area if t.label == "Your reply").set_value(good)
    app.run()
    click(app, "Approve and send")
    until(app, lambda a: any("Replied" in x for x in labels(a)))


def test_unfinished_reply_survives_a_page_change(app):
    deliver(app, "r02")
    until(app, lambda a: "Close without replying" in labels(a))
    next(t for t in app.text_area if t.label == "Your reply").set_value("Half a reply")
    for page in ("Analytics", "How to use", "Home", "Inbox"):
        click(app, page)
    assert next(t for t in app.text_area if t.label == "Your reply").value == "Half a reply"


def test_real_gmail_mode_waits_for_a_person(monkeypatch):
    """The real mode, with the pretend server standing in for Google."""
    import threading

    import streamlit as st

    import src.gmail
    import src.pipeline
    from scripts.fake_gmail import make_server
    from src.dataset import load

    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    it = next(i for i in load(ROOT / "data" / "test_emails.txt") if i["id"] == "s01")
    raw = it["raw"].replace(b"nadia@pebbleandpine.example", b"nadia@gmail.com")
    assert raw != it["raw"]
    server.store.deliver(raw, "pass")

    class Creds:
        valid, token = True, "t"

    def fake_load(name="Ava"):
        box = src.gmail.GmailBox(Creds(), "tester@gmail.com", 0, name)
        box.base = f"http://127.0.0.1:{server.server_address[1]}"
        return box

    real_desk = src.pipeline.Desk
    monkeypatch.setattr(src.gmail.GmailBox, "load", fake_load)
    monkeypatch.setattr(src.pipeline, "Desk", lambda box, creator, mode, db: real_desk(box, creator, mode, ":memory:"))
    monkeypatch.setattr(src.pipeline, "check_address", lambda *a: "unknown")  # what a real domain gives, without DNS
    monkeypatch.setenv("MAILBOX", "gmail")
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    st.cache_resource.clear()
    a = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    click(a, "Open the inbox")
    assert "Deliver sample" not in labels(a) and a.toggle(key="auto").value is False
    assert any("Replies are really sent" in c.value for c in a.caption)
    until(a, lambda a: any(it["subject"][:20] in x for x in labels(a)))
    assert not [m for m in server.store.mail.values() if "SENT" in m["labelIds"]]
    until(a, lambda a: "Approve and send" in labels(a))
    click(a, "Approve and send")
    assert len([m for m in server.store.mail.values() if "SENT" in m["labelIds"]]) == 1
    st.cache_resource.clear()


def test_review_email_can_be_closed(app):
    deliver(app, "r02")
    until(app, lambda a: "Close without replying" in labels(a))
    click(app, "Close without replying")
    until(app, lambda a: any("Closed" in x for x in labels(a)))


def test_scam_gets_a_warning_and_urgent_mail_comes_first(app):
    deliver(app, "E003")
    until(app, lambda a: any("UrbanStyle" in x or "Potential Fashion" in x for x in labels(a)))
    deliver(app, "E007")
    until(app, lambda a: any("Congratulations" in x for x in labels(a)))
    mail = [x for x in labels(app) if "priority" in x]
    assert "High priority" in mail[0] and "Suspected scam" in mail[0] and "Congratulations" in mail[0]
    click(app, mail[0])
    until(app, lambda a: "Checked, close it" in labels(a))
    click(app, "Checked, close it")
    until(app, lambda a: any("Closed" in x for x in labels(a)))


def test_priority_filter_shows_only_the_chosen_priority(app):
    def mail(a):
        return [x for x in labels(a) if " priority · " in x]

    def choose(value):
        app.segmented_control(key="priority").set_value(value).run()
        assert not app.exception, [e.value for e in app.exception]

    for id in ("E003", "E007", "x01"):
        deliver(app, id)
    until(app, lambda a: len(mail(a)) == 3)
    everything, total = mail(app), 0
    for value in ("High", "Medium", "Low"):
        choose(value)
        want = [x for x in everything if f"{value} priority" in x]
        assert len(mail(app)) == len(want) and all(f"{value} priority" in x for x in mail(app))
        shown = [s.value for s in app.subheader]
        if want:
            assert any(s[:48] in x for s in shown for x in want)  # the open email matches the filter
        else:
            assert not shown and any(f"No {value.lower()} priority emails" in m.value for m in app.markdown)
        total += len(want)
    assert total == 3
    choose("High")
    click(app, "Home")
    click(app, "Inbox")
    assert app.segmented_control(key="priority").value == "High"
    choose(None)  # clicking the chosen one again clears it
    assert len(mail(app)) == 3


def test_analytics_counts_only_what_a_person_approved():
    from ui.analytics import RANGES, collect, new_chart, total_chart

    now = 1_800_000_000

    def row(id, category, status, age, replied=None):
        r = {
            "email": {"sender": "A <a@b.example>", "subject": "Hi"},
            "triage": {"category": category},
            "risk": {"score": 0},
        }
        return {"id": id, "received": now - age, "replied_at": replied, "status": status, "result": json.dumps(r)}

    rows = [
        row("a", "real_deal", "sent", 5, now),
        row("b", "real_deal", "sent", 5, now),
        row("c", "spam", "closed", 600),
        row("d", "spam", "sent", 5, now),
        row("old", "spam", "closed", 90 * 86400),
    ]
    for span in RANGES:
        mail, data = collect(rows, {"a", "d"}, span, now)
        assert len(mail) == 4 and data["Time"].is_unique
        assert (data["Received"].sum(), data["Approved"].sum(), data["Spam"].sum()) == (4, 2, 2)
        total_chart(data).to_dict()
        bars = new_chart(data)
        bars.to_dict()
        assert bars.data["Count"].sum() == 4
