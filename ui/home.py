"""The landing page."""

import streamlit as st

HERO = """<div class="hero"><h1>Answer brand deals in <span>five minutes</span></h1>
<p>Reply in five reads each brand email, flags scams, pulls out the deal details and drafts a reply. Small, low-risk replies go out by themselves. The rest wait for you.</p></div>"""

# A sample email and the reply this app writes for it.
PREVIEW = """<div class="stage" role="img" aria-label="Example: a brand email with the deal details highlighted, next to the drafted reply">
<div class="shot"><div><b>Short video</b><small>From Petra Novak, sample email</small>
<p>Hi Ava, this is Petra from <mark>Quill &amp; Oak</mark>. We can offer <mark>$400</mark> for <mark>one short video</mark> about our desk lamp. Live by <mark>14 February</mark> please.</p>
<p>Looking forward to hearing from you.</p></div>
<div><b>Low offer, counter</b><small>Drafted reply</small>
<p>Hi Petra,</p><p>Thank you for reaching out about Quill &amp; Oak. Ava's team here.</p>
<p>For one short, Ava's rate is $1,200. Could you work with that, or would a smaller package suit you?</p></div></div>
<div class="note">They offered $400. Ava's usual rate for this work is $1,200, so the reply counters.</div></div>"""


def show(go):
    with st.container(key="hero", horizontal_alignment="center"):
        st.html(HERO)
        st.button("Open the inbox", type="primary", key="go_inbox", on_click=go, args=("inbox",))
        st.html(PREVIEW)
    st.space("medium")
    st.html("""<div class="three">
<div><h3>Scams get no reply</h3><p>Fake senders, upfront fees and password requests are flagged for you to check.</p></div>
<div><h3>You keep the big decisions</h3><p>Large, unclear or unusual offers always wait for your approval.</p></div>
<div><h3>No invented promises</h3><p>Each draft is checked for made-up prices and accepted terms before it can go out.</p></div></div>""")
    st.button("Learn how to use it", key="go_guide", on_click=go, args=("guide",))
