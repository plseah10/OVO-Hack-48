"""The inbox app. Run: python -m streamlit run app.py

It starts the pretend Gmail inside this process, and nothing is really sent.
With MAILBOX=gmail it uses the Gmail account from scripts/connect_gmail.py instead, and replies are real.
"""

import html
import json
import os
import threading
import time
from email.utils import parseaddr

import streamlit as st

from scripts.fake_gmail import make_server
from src.dataset import SETS, load, to_raw
from src.gmail import GmailBox
from src.mailbox import Mailbox
from src.models import ROOT, Result, load_creator
from src.pipeline import Desk
from src.reply import brief, guard
from ui import analytics, guide, home
from ui.style import CSS, LOGO

ACTIONS = {
    "strong": "Strong deal",
    "counter": "Low offer, counter",
    "ask": "Ask for details",
    "decline": "Not a fit",
    "review": "Needs your eye",
    "scam": "Scam",
    "spam": "Spam",
}
STATUS = {
    "queued": "Sending soon",
    "waiting": "Waiting for you",
    "sending": "Sending",
    "sent": "Replied",
    "closed": "Closed",
    "flagged": "Check for safety",
    "failed": "Sending failed",
}
KINDS = {"real_deal": "Real deal", "spam": "Spam", "scam": "Suspected scam", "other": "Other"}
COLOUR = {"high": "red", "medium": "orange", "low": "gray"}

st.set_page_config(page_title="Reply in five", layout="wide")
st.html(CSS)
st.logo(LOGO, size="large")


class Office:
    """One inbox, one desk and one background worker for the whole app."""

    def __init__(self):
        creator, db = load_creator(), ":memory:"
        self.real = os.getenv("MAILBOX", "").lower() == "gmail"
        if self.real:
            self.box = GmailBox.load(creator["name"])
            db = ROOT / "var" / f"gmail-{self.box.account}.db"  # remembers what was answered after a restart
            creator["auto_reply_enabled"] = False  # real replies wait for a person until someone switches this on
        else:
            self.server = make_server(0)
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
            self.box = Mailbox(f"http://127.0.0.1:{self.server.server_address[1]}")
        self.desk = Desk(self.box, creator, "adaption" if os.getenv("ADAPTION_API_KEY") else "rules", db)
        self.error = ""
        threading.Thread(target=self.work, daemon=True).start()

    def work(self):
        while True:
            problem = ""
            for step in (self.desk.poll, self.desk.release):
                try:
                    step()
                except Exception as e:
                    problem = f"{type(e).__name__}: {e}"
            self.error = problem
            time.sleep(5 if self.real else 0.5)

    def unread(self):
        if self.real:
            return 0  # the list updates when each email is done, without asking Gmail every second
        return sum("UNREAD" in m["labelIds"] for m in list(self.server.store.mail.values()))


@st.cache_resource
def office():
    return Office()


@st.cache_resource
def approvals():
    """Ids of emails a person approved here. The mail log doesn't say who sent a reply."""
    return set()


@st.cache_data
def samples():
    items = [i for n in SETS for i in load(ROOT / "data" / f"{n}_emails.txt")]
    return {f"{i['id']}: {i['subject']}": i for i in items}


def clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def highlighted(r: Result):
    body, f, spots = r.email.body, r.facts, []
    for label, quote in [
        ("Brand", f.brand),
        ("Budget", f.budget),
        ("Go live", f.deadline),
        ("Usage", f.usage),
        ("Exclusivity", f.exclusivity),
        *[("Content", d["quote"]) for d in f.deliverables],
    ]:
        at = body.lower().find(quote.lower()) if quote else -1
        if at >= 0:
            spots.append((at, at + len(quote), label))
    out, pos = "", 0
    for a, b, label in sorted(spots):
        if a >= pos:
            out += html.escape(body[pos:a]) + f'<mark title="{label}">{html.escape(body[a:b])}</mark>'
            pos = b
    return f'<div class="mail">{out}{html.escape(body[pos:])}</div>'


o, S = office(), st.session_state
desk, creator = o.desk, o.desk.creator
for k in [k for k in S if k.startswith("edit_") or k in ("pick", "priority")]:
    S[k] = S[k]  # keeps an unfinished reply and the filter while the person looks at another page


def samples_form():
    st.header("Send a brand email")
    pick = st.selectbox("Made-up sample", list(samples()), key="pick")
    if st.button("Deliver sample", type="primary", width="stretch"):
        it = samples()[pick]
        o.box.deliver(it["raw"], it["auth"])
        st.toast("Delivered to the pretend inbox")
    with st.expander("Write your own"):
        with st.form("own", clear_on_submit=False):
            who = st.text_input(
                "From",
                "Maya <maya@orbitbottle.example>",
                key="own_from",
                help="The app checks that this address exists. Try changing one letter.",
            )
            subject = st.text_input("Subject", "Paid video for our new bottle", key="own_subject")
            text = st.text_area(
                "Email",
                "Hi Ava! I'm Maya at Orbit Bottle. We'd love one TikTok for $700, live by 5 April.",
                height=150,
                key="own_text",
            )
            real = st.checkbox("Passes the sender identity check", True, key="own_auth")
            if st.form_submit_button("Deliver") and who.strip() and text.strip():
                o.box.deliver(
                    to_raw(f"own{time.time_ns()}", " ".join(who.split()), " ".join(subject.split()), text),
                    "pass" if real else "fail",
                )
                st.toast("Delivered to the pretend inbox")


def intake():
    if o.real:
        st.header("Connected Gmail")
        st.write(o.box.account)
        st.caption("New mail is checked every 5 seconds. To test, send an email to this address from another account.")
    else:
        samples_form()
    st.header("Rules")
    creator["auto_reply_enabled"] = st.toggle("Auto-reply when low risk", creator["auto_reply_enabled"], key="auto")
    creator["large_deal_usd"] = st.number_input(
        "Ask me at or above ($)", 1, 1_000_000, creator["large_deal_usd"], 100, key="large"
    )
    creator["auto_reply_max_risk"] = st.number_input(
        "Auto-reply up to risk", 0, 29, creator["auto_reply_max_risk"], 5, key="risk"
    )
    st.caption(
        "Limits apply to emails that arrive next. Switching auto-reply off also stops replies that are about to go out."
    )


@st.fragment(run_every=1.0)
def inbox():
    rows, unread = desk.rows(), o.unread()
    if o.error:
        st.error(f"The worker hit a problem and will retry. {o.error}")
    if desk.unreadable:
        st.warning(f"{len(desk.unreadable)} email(s) could not be opened. They are still unread in the mailbox.")
    if unread:
        st.info(f"Reading {unread} new email{'s' if unread > 1 else ''}...")
    if not rows and not unread:
        st.write("No new mail yet." if o.real else "The inbox is empty. Deliver a sample from the left.")
    read = [(row, Result.model_validate_json(row["result"])) for row in rows]
    want = S.get("priority") or "All"
    if want != "All":
        read = [(row, r) for row, r in read if r.triage.priority == want.lower()]
        if rows and not read:
            st.write(f"No {want.lower()} priority emails.")
    if S.get("sel") not in {row["id"] for row, _ in read} and (read or S.get("sel")):
        S.sel = read[0][0]["id"] if read else None
        st.rerun()
    # Open work first, most urgent on top. Finished emails sink to the bottom.
    read.sort(
        key=lambda x: (x[0]["status"] in ("sent", "closed"), ["high", "medium", "low"].index(x[1].triage.priority))
    )
    for row, r in read:
        left = ""
        if row["status"] == "queued":
            left = f" in {clock(row['send_at'] - desk.now())}"
        elif row["status"] == "waiting":
            late = row["received"] + 300 - desk.now()
            left = f", {clock(late)} left" if late > 0 else ", past five minutes"
        elif row["status"] == "sent":
            left = f" in {clock(row['replied_at'] - row['received'])}"
        name = parseaddr(r.email.sender)[0] or r.email.sender
        if st.button(
            f"**{name}** \n{r.email.subject[:48]} \n{r.triage.priority.capitalize()} priority · {KINDS[r.triage.category]} \n{STATUS[row['status']]}{left}".replace(
                " \n", "  \n"
            ),
            key="open_" + row["id"],
            width="stretch",
            type="primary" if S.get("sel") == row["id"] else "secondary",
        ):
            S.sel = row["id"]
            st.rerun()
    # The open email changes by itself when the worker sends it, so redraw the page then.
    now = next((r["status"] for r in rows if r["id"] == S.get("sel")), None)
    if S.get("shown") != (S.get("sel"), now):
        S.shown = (S.get("sel"), now)
        st.rerun()


def detail(row):
    r, id = Result.model_validate_json(row["result"]), row["id"]
    f = r.facts
    left, right = st.columns([1.1, 1])
    with left.container(border=True, key="mail"):
        st.subheader(r.email.subject or "No subject")
        st.caption(f"From {r.email.sender}" + (f", replies go to {r.email.reply_to}" if r.email.reply_to else ""))
        st.html(highlighted(r))
        st.caption(
            {
                "exists": "Address check: this mailbox exists.",
                "missing": "Address check: this address does not exist.",
                "unknown": "Address check: the domain may be real, but the mailbox could not be confirmed.",
            }[r.email.address]
        )
        if r.email.attachments:
            st.caption("Attachments: " + ", ".join(r.email.attachments))
    with right.container(border=True, key="deal"):
        t = r.triage
        st.subheader(ACTIONS[r.decision.action])
        st.markdown(
            f":gray-background[{KINDS[t.category]}] :{COLOUR[t.risk]}-background[{t.risk.capitalize()} risk] :{COLOUR[t.priority]}-background[{t.priority.capitalize()} priority]"
        )
        st.write(f"**Priority:** {'. '.join(t.why)}.")
        st.write(f"**Next step:** {t.next_step}")
        st.write(
            f"**Risk {r.risk.score}/100:** "
            + (". ".join(r.risk.reasons) + "." if r.risk.reasons else "No warning signs.")
        )
        if r.route.to == "person":
            st.warning("Needs you because:\n" + "\n".join(f"- {x}" for x in r.route.reasons))
        if r.decision.action not in ("scam", "spam"):
            shown = {
                "Brand": f.brand,
                "Contact": f.contact,
                "Campaign": f.campaign,
                "Platform": f.platform,
                "Budget": f.budget,
                "Content": ", ".join(d["quote"] for d in f.deliverables),
                "Answer by": f.respond_by,
                "Go live": f.deadline,
                "Usage": f.usage,
                "Exclusivity": f.exclusivity,
                "Payment terms": f.payment_terms,
            }
            facts = st.expander("Deal details", expanded=r.route.to == "person")
            if r.decision.fair_usd:
                facts.caption(f"{creator['name']}'s usual rate for this work is ${r.decision.fair_usd:,.0f}.")
            facts.table({"Detail": list(shown), "From the email": [v or "Not stated" for v in shown.values()]})
            if t.missing:
                facts.caption("Still missing: " + ", ".join(t.missing) + ".")
        status = row["status"]
        if status == "flagged":
            st.error("This looks like a scam, so no reply was written.")
            a, b = st.columns(2)
            if a.button("Checked, close it", type="primary", width="stretch"):
                desk.close(id)
                st.rerun()
            if b.button("It's safe, let me reply", width="stretch"):
                desk.not_a_scam(id)
                st.rerun()
            return
        if status == "closed":
            st.write("No reply will be sent.")
            return
        if status in ("queued", "sending", "sent", "failed"):
            st.text_area("Reply", row["reply"], height=260, disabled=True, key=f"sent_{id}_{status}")
            if status == "queued" and st.button("Hold for my approval", type="primary"):
                if not desk.cancel(id):
                    st.toast("Too late, it has already gone out")
                st.rerun()
            if status == "failed":
                st.error("The reply may not have gone out. Check the Sent folder before trying again.")
            return
        S.setdefault(f"edit_{id}", row["reply"] or "")
        text = st.text_area(
            "Your reply",
            height=260,
            key=f"edit_{id}",
            placeholder="No draft was written. Type a reply, or close this email.",
        )
        bad = (
            guard(text, brief(r.email, f, r.decision, creator, t.priority == "high"), r.decision)
            if r.draft and text.strip()
            else []
        )
        sure = True
        if bad:
            st.error("Check before sending: " + ". ".join(bad) + ".")
            sure = st.checkbox("I've checked this and want to send it", key=f"sure_{id}")
        a, b = st.columns([1, 1.25])
        if a.button("Approve and send", type="primary", disabled=not text.strip() or not sure, width="stretch"):
            if desk.approve(id, text):
                approvals().add(id)
            st.rerun()
        if b.button("Close without replying", width="stretch"):
            desk.close(id)
            st.rerun()


def inbox_page():
    with st.sidebar:
        intake()
    st.title("Inbox")
    ai = (
        "Live Adaption models are on."
        if desk.mode == "adaption"
        else "No Adaption key found, so simple offline rules are on."
    )
    if o.real:
        st.caption(f"Real Gmail: {o.box.account}. {ai} Replies are really sent.")
    else:
        st.caption(f"Made-up emails in a pretend Gmail. {ai} Nothing is really sent.")
    S.setdefault("priority", "All")
    st.segmented_control("Priority", ["All", "High", "Medium", "Low"], key="priority")
    side, main = st.columns([1, 3])
    with side:
        inbox()
    with main:
        row = next((r for r in desk.rows() if r["id"] == S.get("sel")), None)
        if row:
            detail(row)
            with st.expander("How this email was handled"):
                x = json.loads(row["result"])
                st.write(
                    f"Read by **{x['reader']}**, reply by **{x['writer'] or 'nobody'}**, in **{x['seconds']:.1f} seconds**."
                )
                st.json({k: x[k] for k in ("triage", "risk", "facts", "decision", "guard", "route")}, expanded=False)


def go(page):
    st.query_params["page"] = page


# These are plain buttons, not st.navigation: in Streamlit 1.68 the inbox's one-second refresh can cancel
# a page change that is still waiting to run. Button clicks are never lost that way.
PAGES = {
    "home": ("Home", lambda: home.show(go)),
    "inbox": ("Inbox", inbox_page),
    "analytics": ("Analytics", lambda: analytics.show(desk, approvals(), KINDS, STATUS, go)),
    "guide": ("How to use", lambda: guide.show(creator, go)),
}
page = st.query_params.get("page")
page = page if page in PAGES else "home"
with st.container(key="nav", horizontal=True, gap="small", wrap=False):
    for name, (label, _) in PAGES.items():
        st.button(label, key=f"nav_{name}", on_click=go, args=(name,), type="primary" if name == page else "tertiary")
# Runs again only when the page name in it changes, so each page opens at the top.
st.html(
    f"""<script>/* {page} */document.querySelector('[data-testid="stMain"]')?.scrollTo(0, 0)</script>""",
    unsafe_allow_javascript=True,
)
PAGES[page][1]()
