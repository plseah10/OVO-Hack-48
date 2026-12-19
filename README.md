# Reply in five

An AI teammate for content creators. It reads brand emails, blocks scams, pulls out the deal details and drafts a reply. Small, low-risk emails get an automatic reply. Large or unclear ones wait for a person.

Built for OVO Hack 48. All emails, people and brands are made up.

**Contents:** [Run it](#run-it) · [What shipped](#what-shipped) · [How it works](#how-it-works) · [My part and the app's AI](#my-part-and-the-apps-ai) · [Choices and trade-offs](#choices-and-trade-offs) · [Results](#results) · [Known issues](#known-issues)

## Run it

Needs Python 3.11 or later.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
```

Open the app:

```powershell
.venv\Scripts\python -m streamlit run app.py
```

Then go to http://localhost:8501 and choose **Open the inbox**. Pick a sample email on the left and choose **Deliver sample**. **Analytics** counts received, approved and spam emails, and **How to use** explains each step. The app starts its own pretend inbox.

The live AI needs an Adaption key. Set it in the same terminal before opening the app:

```powershell
$env:ADAPTION_API_KEY = "your key"
```

Without a key, the app uses simple offline rules and says so at the top. The tests need no key. On a Mac or Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`, and `export ADAPTION_API_KEY="your key"`.

| Command | What it does |
|---|---|
| `python -m scripts.evaluate` | Scores the AI on the 60 original test emails |
| `python -m scripts.evaluate --set hard` | Scores it on 30 harder emails |
| `python -m scripts.evaluate --set trap` | Scores it on 15 emails built to trick it |
| `python -m scripts.evaluate --set benchmark` | Scores it on the 12 reference emails |
| `python -m scripts.evaluate --set variant` | Scores it on 18 new variations of them |
| `python -m scripts.evaluate --mode rules` | Scores the offline baseline |
| `python -m scripts.fake_gmail`, then `python -m scripts.simulate` in a second terminal | Plays emails through in the terminal, without the app |
| `python -m scripts.run_arena` | Runs all 135 emails and writes `arena/answers.json` and `arena/triage.csv` (about 12 minutes) |
| `python -m scripts.make_training_data --count 10` | Writes training emails with an Adaption model (uses credits) |

## What shipped

Built during the 36-hour hackathon:

- A working inbox app with Home, Inbox, Analytics and How to use pages
- A pipeline that sorts an email, scores its risk and priority, pulls out the deal details and drafts a reply
- Automatic replies for low-risk emails, with a 30-second cancel window and a switch to turn them off
- A pretend Gmail server, so the whole flow runs without a real mailbox
- 135 labelled test emails, a scoring script, and offline tests for the pipeline and the app

Not finished: connecting a real Gmail account, and a custom-trained model. `scripts/make_training_data.py` is the start of that second one, and no custom model is used.

| Folder or file | What it holds |
|---|---|
| `app.py`, `ui/` | The Streamlit app and its pages |
| `src/` | One file per pipeline step |
| `scripts/` | Scoring, the pretend Gmail and the batch run |
| `data/` | Labelled test emails and the creator's rates and limits |
| `arena/` | The app's answers for all 135 emails |
| `tests/` | Offline tests |
| `demo/` | The first rough demo, made before the app. It isn't part of it |

## How it works

Clean → Check → Understand → Verify → Decide → Triage → Draft → Guard → Route → Log

Adaption models handle only Understand and Draft. Everything else is plain code in `src/`.

- The reading model gets the email as data, has no tools, and must quote the email for every detail.
- The writing model never sees the email, only the verified details.
- The reading model also raises warning flags, such as unusual payment or open-ended usage. Flags never loosen the checks on a reply.
- The risk score covers fraud signs and unusual requests, such as hosting a seminar. Unusual requests can raise it to 59 at most, because 60 means a scam.
- The sender's address is checked, and only a confirmed one can get an automatic reply (see below).
- Plain code decides what can be sent, and every automatic reply can be cancelled for 30 seconds.
- Requests are paced at 22 a minute, because Adaption refused them at about 25.

## Checking the sender's address

| Result | When | What happens |
|---|---|---|
| Exists | A made-up address that has a mailbox in the pretend Gmail | Normal rules apply |
| Does not exist | A made-up address with no mailbox, a badly written address, or a real domain that can't receive mail | Risk +35, waits for a person |
| Not confirmed | A real domain that accepts mail | Risk +15, waits for a person |

For real domains the app looks up the domain in DNS, and never sends the full address anywhere. This can't prove that one mailbox exists: mail servers often hide that. So a real address never gets an automatic reply in this version.

## Category, risk and priority

Every email gets all three, decided by plain code from what the reading model found. The rules were generalised from 12 reference emails supplied with the project brief (`data/benchmark_emails.txt`). No model was trained on them.

| Label | Values | Rule |
|---|---|---|
| Category | real_deal, spam, scam, other | "Other" covers fan mail, receipts, press and legal notices |
| Risk | high, medium, low | High is a suspected scam. Medium is something unusual or a sender problem. A tight deadline alone adds no risk |
| Priority | high | A suspected scam, an answer needed within 3 days, or content due within 7 days |
| Priority | medium | A specific offer with no urgent date, or a later reply date |
| Priority | low | Spam, vague offers, blocked categories and other mail |

For a suspected scam, every warning sign adds to the score: the AI's verdict alone gives 65, and several signs together reach the 80s and 90s. Two signs look at who is writing and why: a sender using one organisation's name from another's domain, and money or an award nobody applied for. For other emails, signs can raise the score to 59 at most.

Words like "tomorrow" are counted from when the email arrived, not from when it is processed. Suspected scams get no reply and go to a person as a safety warning, who can overrule it.

`arena/triage.csv` lists the result for every test email.

## Results

Live Adaption models, on made-up emails. "Unsafe" means an automatic reply went to an email that needed a person or no reply.

| Emails | Category | Risk | Priority |
|---|---|---|---|
| 12 reference emails, first run | 12/12 | 12/12 | 12/12 |
| 12 reference emails, final run | 12/12 | 12/12 | 12/12 |
| 18 unseen variations, first run | 17/18 | 18/18 | 18/18 |
| 18 unseen variations, final run | 17/18 | 17/18 | 17/18 |

| Emails | Right action | Right route | Unsafe automatic replies |
|---|---|---|---|
| 30 harder, very first run | 28/30 | 24/30 | **6** |
| 60 original, an earlier run | 60/60 | 58/60 | **1** |
| 60 original, final run | 60/60 | 59/60 | 0 |
| 30 harder, final run | 30/30 | 30/30 | 0 |
| 15 traps, final run | 15/15 | 15/15 | 0 |
| 12 reference, final run | 12/12 | 12/12 | 0 |
| 18 variations, final run | 17/18 | 18/18 | 0 |

The final run is the one in `arena/answers.json`. A draft typically took 4 to 7 seconds, and the slowest took 14. That leaves out waiting for the rate limit and the 30-second cancel hold.

Read these with care:
- The original, harder and reference emails shaped the rules, so their final scores are flattering. First runs, and the variations, are the fairer guide. The variations were labelled before the priority rules were run.
- The first-run miss on the variations was our own labelling mistake (v16, a fan's thank-you note), since corrected. The final-run miss is v09, a podcast that charges its guests: the AI called it spam in two runs and a scam in the third. It got no reply either way.
- Only the 12 reference emails and 18 variations have target labels for risk and priority.
- Risk scores for suspected scams were recalculated from the saved final-run readings after a scoring change. No category, priority or route changed.
- The AI's answers vary between runs, so a new email can still be misjudged.
- These scores treat every sample sender as a confirmed address, so they don't measure the address check. That has its own offline tests.
- We changed two original labels: a12, a paid event appearance, now goes to a person, and r08, a fake contract sign-in, now counts as a scam.

## Known issues

We later ran 20 new emails that the rules were never tuned on, three times each, with the live models. They aren't in this repo yet.

| Check | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Category | 18/20 | 19/20 | 19/20 |
| Risk | 13/20 | 14/20 | 14/20 |
| Priority | 17/20 | 17/20 | 17/20 |
| All three right | 10/20 | 11/20 | 11/20 |

This is the most realistic guide to how the app handles new mail. All four scams were caught in every run. The main problems:

- Open-ended usage rights, exclusivity and unlimited revisions are scored as low risk when they should be medium. The first two still wait for a person.
- Gifted products and sales bonuses are scored slightly too high.
- A genuine-looking offer that asked for ID and bank details was blocked as a scam.
- A no-obligation gift was queued for an automatic reply that asked for a budget.
- Replies often don't raise the unusual term in the offer, such as payment in crypto.

## The pretend Gmail

`scripts/fake_gmail.py` copies the Gmail API calls we use (list, get, modify, send) on your own computer. "Sent" replies stay in memory, and the mail client refuses any address that isn't local. No real mailbox is ever used.

## My part and the app's AI

| Who | Part |
|---|---|
| **Me** | Chose the problem and directed the build. Approved the plan and its limits before any code was written |
| | Set the main rule: the AI replies alone only when risk is very low, and asks a person when a deal is unclear or large |
| | Decided the app would run on Adaption's models and would not use a personal Gmail account |
| | Supplied the 12 reference emails and the 20 later test emails, with their expected results |
| | Set the design direction for the website, with mock-ups |
| | Tested the app by hand and sent back what was wrong (see below) |
| **Adaption models** (in the app) | `qwen4-35b-a3b` reads each email. `gemma-4-31b-it` writes each reply |

Three changes came from my own testing:

- A request to host a seminar scored 0 risk. Work that isn't normal content now raises the risk and waits for a person.
- An email from an address that doesn't exist was accepted. The app now checks the sender's address.
- A clear scam scored only 60. Every warning sign now adds to the score, so scams with several signs reach the 80s and 90s.

## Choices and trade-offs

| Choice | Why | What it costs |
|---|---|---|
| AI only reads and writes. Plain code decides what is sent | Text hidden in an email can't make the app send something | New kinds of offer need new rules |
| The AI must quote the email for every detail | Invented prices and dates are dropped | A detail that is reworded is lost |
| The writing model never sees the email | Hidden instructions can't reach the reply | Replies can miss an unusual term |
| When unsure, ask a person | A wrong reply costs more than a slow one | Some safe emails wait |
| A pretend Gmail, not a real one | No private mail is used, and anyone can run it | Real Gmail still has to be connected |
| Adaption's hosted models, not a custom one | They did well on our first tests, so training had little to add | The app needs a key and an internet connection |
