"""Teaches a new user how to use the app."""

import streamlit as st


def show(creator, go):
    hold, large, risk = creator["hold_seconds"], creator["large_deal_usd"], creator["auto_reply_max_risk"]
    st.title("How to use Reply in five")
    st.write("Try it with a made-up email first. Nothing is really sent unless you connect a real Gmail.")
    st.button("Open the inbox", type="primary", key="guide_inbox", on_click=go, args=("inbox",))
    st.space("small")
    st.html(f"""<ol class="steps">
<li><b>Deliver an email</b>In the Inbox, pick a sample in the left panel and choose Deliver sample. To test your own text, open Write your own.</li>
<li><b>Open it from the list</b>Urgent emails are at the top and finished ones sink to the bottom. The important parts of the email are highlighted.</li>
<li><b>Read the advice</b>Next to the email you'll see whether it's a real deal, how risky it looks, and what to do next.</li>
<li><b>Check the reply</b>A low-risk reply goes out by itself after {hold} seconds. Choose Hold for my approval to stop it. If a reply is waiting for you, edit it if you like, then choose Approve and send.</li>
<li><b>Set your rules</b>Under Rules in the left panel you can switch auto-reply off and change your limits. Right now, deals of ${large:,} or more wait for you, and so does anything with a risk above {risk}.</li>
<li><b>See how it's going</b>Analytics counts the emails you received, the replies you approved and the spam that was caught.</li></ol>""")
    st.subheader("What each status means")
    st.table(
        {
            "Status": ["Sending soon", "Waiting for you", "Replied", "Check for safety", "Closed", "Sending failed"],
            "What it means": [
                f"An automatic reply goes out within {hold} seconds. You can still hold it.",
                "Read the draft, then approve it or close the email. The timer counts down from five minutes.",
                "The reply went out.",
                "It looks like a scam, so no reply was written. Close it, or say it's safe and write a reply.",
                "No reply will be sent. Clear spam is closed for you, and unsure cases wait for you.",
                "The reply may not have gone out. Check the Sent folder before trying again.",
            ],
        }
    )
    st.subheader("Common questions")
    with st.expander("Why is a reply waiting for me?"):
        st.write(
            "The open email lists the reasons under “Needs you because”. Common ones are a large budget, a sender who can't be confirmed, "
            "exclusivity, open-ended usage rights, or auto-reply being switched off."
        )
    with st.expander("Why can't I send my edited reply?"):
        st.write(
            "The app found something risky, such as a price that isn't in the email or wording that accepts the deal. "
            "Change it, or tick the box to confirm that you want to send it anyway."
        )
    with st.expander("Can I connect my real inbox?"):
        st.write(
            "Yes, a Gmail account. The README has the steps. Replies are then really sent, and auto-reply starts switched off. "
            "Without that setup the app uses a pretend Gmail on your computer, and its emails are cleared when the app restarts."
        )
