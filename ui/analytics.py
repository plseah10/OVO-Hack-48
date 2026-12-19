"""Email, approved and spam numbers for the current inbox."""

import json
from bisect import bisect_right
from datetime import datetime, timedelta
from email.utils import parseaddr

import altair as alt
import pandas as pd
import streamlit as st

# Name: (size of one step, number of steps, label format)
RANGES = {
    "Last hour": (timedelta(minutes=5), 13, "%H:%M"),
    "Last 24 hours": (timedelta(hours=1), 24, "%H:00"),
    "Last 30 days": (timedelta(days=1), 30, "%d %b"),
}
COLOURS = {"Received": "#0891b2", "Approved": "#7c4ddb", "Spam": "#eb6834", "Other email": "#94a3b8"}
INK, GRID = "#45636e", "#dcebf0"


def steps(span, now):
    """The start time of every step in the range, oldest first."""
    size, count, _ = RANGES[span]
    t = datetime.fromtimestamp(now).replace(second=0, microsecond=0)
    if size >= timedelta(days=1):
        t = t.replace(hour=0, minute=0)
    elif size >= timedelta(hours=1):
        t = t.replace(minute=0)
    else:
        t = t.replace(minute=t.minute // 5 * 5)
    return [t - size * i for i in reversed(range(count))]


def collect(rows, approved, span, now):
    """Returns the emails in the range and the counts for each step. Everything is grouped by arrival time."""
    starts = steps(span, now)
    edges = [s.timestamp() for s in starts]
    table = [{"Time": s.strftime(RANGES[span][2]), "Received": 0, "Approved": 0, "Spam": 0} for s in starts]
    mail = []
    for row in rows:
        if row["received"] < edges[0]:
            continue
        x = json.loads(row["result"])
        m = {
            "id": row["id"],
            "received": row["received"],
            "sender": x["email"]["sender"],
            "subject": x["email"]["subject"],
            "category": x["triage"]["category"],
            "risk": x["risk"]["score"],
            "status": row["status"],
            "approved": row["id"] in approved and row["status"] == "sent",
            "took": row["replied_at"] - row["received"] if row["replied_at"] else None,
        }
        mail.append(m)
        step = table[bisect_right(edges, row["received"]) - 1]
        step["Received"] += 1
        step["Approved"] += m["approved"]
        step["Spam"] += m["category"] == "spam"
    return mail, pd.DataFrame(table)


def axes(top):
    x = alt.X(
        "Time:N",
        sort=None,
        title=None,
        axis=alt.Axis(labelAngle=0, labelOverlap=True, ticks=False, domainColor=GRID, labelColor=INK, labelPadding=8),
    )
    y = alt.Y(
        "Count:Q",
        title=None,
        scale=alt.Scale(domain=[0, max(4, top)], nice=True),
        axis=alt.Axis(
            tickMinStep=1, tickCount=4, format="d", gridColor=GRID, domain=False, ticks=False, labelColor=INK
        ),
    )
    return x, y


def colour(names):
    return alt.Color(
        "Kind:N",
        scale=alt.Scale(domain=names, range=[COLOURS[n] for n in names]),
        legend=alt.Legend(
            title=None,
            orient="top",
            labelColor=INK,
            symbolType="circle",
            symbolOpacity=1,
            symbolSize=80,
            symbolStrokeWidth=0,
        ),
    )


def total_chart(data):
    names = ["Received", "Approved", "Spam"]
    wide = data.copy()
    wide[names] = wide[names].cumsum()
    x, y = axes(int(wide["Received"].max()))
    base = alt.Chart(wide.melt("Time", names, "Kind", "Count")).encode(x=x, y=y, color=colour(names))
    near = alt.selection_point(on="pointermove", nearest=True, encodings=["x"], empty=False)
    area = base.transform_filter(alt.datum.Kind == "Received").mark_area(opacity=0.14)
    # Approved is wider and sits underneath, so it still shows when it equals Spam.
    line = base.mark_line(strokeCap="round", strokeJoin="round").encode(
        strokeWidth=alt.condition(alt.datum.Kind == "Approved", alt.value(6), alt.value(2))
    )
    dots = base.mark_point(filled=True, size=70, stroke="white", strokeWidth=2).encode(
        opacity=alt.condition(near, alt.value(1), alt.value(0))
    )
    rule = (
        alt.Chart(wide)
        .mark_rule(color=INK, strokeWidth=1)
        .encode(
            x=x,
            opacity=alt.condition(near, alt.value(0.5), alt.value(0)),
            tooltip=["Time:N", *[f"{n}:Q" for n in names]],
        )
        .add_params(near)
    )
    return (area + line + dots + rule).properties(height=270)


def new_chart(data):
    names = ["Spam", "Approved", "Other email"]
    wide = data.assign(**{"Other email": data["Received"] - data["Approved"] - data["Spam"]})
    # An approved email can also be spam, if a person chose to answer it. Count it once, as approved.
    wide["Spam"] += wide["Other email"].clip(upper=0)
    wide["Other email"] = wide["Other email"].clip(lower=0)
    long = wide.melt("Time", names, "Kind", "Count")
    long["Order"] = long["Kind"].map({n: i for i, n in enumerate(names)})
    x, y = axes(int(wide["Received"].max()))
    return (
        alt.Chart(long[long["Count"] > 0] if long["Count"].any() else long)
        .mark_bar(stroke="white", strokeWidth=2)
        .encode(
            x=x.sort(list(data["Time"])).scale(domain=list(data["Time"]), paddingInner=0.35, paddingOuter=0.2),
            y=y,
            color=colour(names),
            order="Order:Q",
            tooltip=["Time:N", alt.Tooltip("Kind:N", title="Type"), alt.Tooltip("Count:Q", title="Emails")],
        )
        .properties(height=270)
    )


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def show(desk, approved, kinds, status, go):
    st.title("Analytics")

    @st.fragment(run_every=2.0)
    def live():
        span = (
            st.segmented_control(
                "Time range", list(RANGES), default="Last hour", key="range", label_visibility="collapsed"
            )
            or "Last hour"
        )
        mail, data = collect(desk.rows(), approved, span, desk.now())
        n = len(mail)
        ok, spam = sum(m["approved"] for m in mail), sum(m["category"] == "spam" for m in mail)
        auto = sum(m["status"] == "sent" for m in mail) - ok
        scam = sum(m["category"] == "scam" for m in mail)
        wait, check = sum(m["status"] == "waiting" for m in mail), sum(m["status"] == "flagged" for m in mail)
        cards = [
            ("Emails received", n, plural(sum(m['category'] == 'real_deal' for m in mail), 'real deal')),
            ("Approved by you", ok, f"plus {auto} sent automatically"),
            ("Spam", spam, f"plus {plural(scam, 'suspected scam')}"),
            ("Waiting for you", wait, f"plus {check} to check for safety"),
        ]
        st.html(
            '<div class="cards">'
            + "".join(f"<div><span>{a}</span><strong>{b:,}</strong><small>{c}</small></div>" for a, b, c in cards)
            + "</div>"
        )
        if not n:
            st.info(
                "No emails arrived in this time range. Deliver a sample in the inbox and the numbers will appear here."
            )
            if st.button("Open the inbox", key="stats_inbox", on_click=go, args=("inbox",)):
                st.rerun()
            return
        left, right = st.columns(2)
        with left.container(border=True, key="chart_total"):
            st.markdown("**Running total**")
            st.altair_chart(
                total_chart(data),
                width="stretch",
                key="total",
                alt="Running total of received, approved and spam emails",
            )
        with right.container(border=True, key="chart_new"):
            st.markdown("**New emails by arrival time**")
            st.altair_chart(
                new_chart(data),
                width="stretch",
                key="new",
                alt="New emails in each period, split into spam, approved and other",
            )
        st.subheader("Emails")
        pick = (
            st.segmented_control(
                "Show", ["All", "Approved", "Spam", "Waiting"], default="All", key="only", label_visibility="collapsed"
            )
            or "All"
        )
        keep = {
            "All": lambda m: True,
            "Approved": lambda m: m["approved"],
            "Spam": lambda m: m["category"] == "spam",
            "Waiting": lambda m: m["status"] == "waiting",
        }[pick]
        shown = [m for m in mail if keep(m)]
        if not shown:
            st.write("No emails match this filter.")
            return
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Arrived": datetime.fromtimestamp(m["received"]),
                        "From": parseaddr(m["sender"])[0] or m["sender"],
                        "Subject": m["subject"],
                        "Type": kinds[m["category"]],
                        "Risk": m["risk"],
                        "Status": "Approved by you"
                        if m["approved"]
                        else "Sent automatically"
                        if m["status"] == "sent"
                        else status[m["status"]],
                        "Reply time": f"{int(m['took']) // 60}:{int(m['took']) % 60:02d}"
                        if m["took"] is not None
                        else "–",
                    }
                    for m in shown
                ]
            ),
            hide_index=True,
            width="stretch",
            column_config={
                "Arrived": st.column_config.DatetimeColumn(format="D MMM, HH:mm"),
                "Risk": st.column_config.NumberColumn(help="0 is safe. 60 or more means a suspected scam."),
            },
        )

    live()
