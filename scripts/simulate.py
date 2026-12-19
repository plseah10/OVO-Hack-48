"""Plays test emails into the pretend inbox and lets the AI teammate work through them.

Start the server first: python -m scripts.fake_gmail
Then: python -m scripts.simulate --mode rules --count 12
"""

import argparse
import random
import time

from src.dataset import load
from src.mailbox import Mailbox
from src.pipeline import Desk


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--mode", choices=["adaption", "rules"], default="adaption")
    a.add_argument("--count", type=int, default=12)
    a.add_argument("--gap", type=float, default=1, help="seconds between emails")
    o = a.parse_args()
    box = Mailbox()
    desk = Desk(box, mode=o.mode, db=":memory:")
    for it in random.Random(7).sample(load(), min(o.count, 60)):
        box.deliver(it["raw"], it["auth"])
        for r in desk.poll():
            print(
                f"{r.route.to.upper():<7}{r.decision.action:<9}{r.email.subject[:36]:<38}{'; '.join(r.route.reasons)[:90]}",
                flush=True,
            )
        desk.release()
        time.sleep(o.gap)
    queued = desk.db.execute("select count(*) from mail where status='queued'").fetchone()[0]
    if queued:
        print(f"Waiting {desk.creator['hold_seconds']}s for the cancel window on {queued} replies...", flush=True)
        time.sleep(desk.creator["hold_seconds"] + 0.5)
        desk.release()
    print({r[0]: r[1] for r in desk.db.execute("select status, count(*) from mail group by status")})


if __name__ == "__main__":
    main()
