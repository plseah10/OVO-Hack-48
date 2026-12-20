# Reply in five

An AI assistant that helps content creators answer brand emails.

For each email, it:

- checks whether it is a real deal, spam or a scam
- pulls out the details, such as budget, content and deadline
- scores its risk and priority
- drafts a reply

Small, low-risk emails get an automatic reply, which you can stop within 30 seconds. Large, risky or unclear ones wait for your approval.

Built for OVO Hack 48. All sample emails, people and brands are made up.

**Contents:** [Run the app](#run-the-app) · [Use the app](#use-the-app) · [Turn on the AI](#turn-on-the-ai-optional) · [Connect Gmail](#connect-gmail-optional) · [OVO Arena output](#ovo-arena-output) · [Troubleshooting](#troubleshooting) · [Project details](#project-details)

## Run the app

The app comes with a pretend inbox, so you can try it without a Gmail account or an API key.

1. Install [Python](https://www.python.org/downloads/) 3.11 or later. On Windows, tick **Add python.exe to PATH** if the installer shows it.
2. On this GitHub page, choose **Code > Download ZIP**, then extract the file.
3. Open a terminal in the folder that contains `app.py`. On Windows, open the folder, type `powershell` in the address bar and press Enter.
4. Run these commands one at a time:

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

```powershell
.venv\Scripts\python -m streamlit run app.py
```

5. Open http://localhost:8501 in your browser.

Keep the terminal open while you use the app. Press **Ctrl + C** to stop it. Next time, run only the last command.

**Mac or Linux:** use `python3` in the first command, and `.venv/bin/python` in place of `.venv\Scripts\python` everywhere else.

## Use the app

1. Choose **Open the inbox**.
2. Pick a sample email on the left and choose **Deliver sample**. To test your own text, open **Write your own**.
3. Open the email from the list to see its risk, priority, deal details and suggested next step.
4. If a reply is waiting for you, edit it if needed, then choose **Approve and send**.

Nothing is really sent from the pretend inbox.

## Turn on the AI (optional)

Without a key, the app uses simple built-in rules. With an Adaption API key, it uses live AI models, which is how we measured our results.

Set your key in the terminal, then start the app from the same window:

```powershell
$env:ADAPTION_API_KEY = "your key"
```

On a Mac or Linux:

```bash
export ADAPTION_API_KEY="your key"
```

The Inbox page then says "Live Adaption models are on". The key lasts until you close the terminal.

## Connect Gmail (optional)

This lets the app read and answer real emails. **Use a spare Gmail account, because replies are really sent.**

You sign in on Google's own page, so the app never sees your password.

### 1. Create a Google project

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a new project.
2. With that project selected, open the [Gmail API page](https://console.cloud.google.com/apis/library/gmail.googleapis.com) and choose **Enable**.

### 2. Set up the sign-in page

1. Open [Google Auth Platform](https://console.cloud.google.com/auth/overview) and choose **Get started**.
2. Enter an app name and your email address.
3. For the audience, choose **External**.
4. Enter your contact email, accept Google's policy and choose **Create**.
5. Go to **Audience > Test users > Add users** and add your spare Gmail address.

Leave the app in **Testing**. You don't need to publish it.

### 3. Download the client file

1. Go to **Clients > Create client**.
2. Choose **Desktop app**, then **Create**.
3. Download the JSON file straight away, because Google may not let you download it later.
4. In the project folder, create a folder named `var`.
5. Move the file into `var` and rename it `gmail_client.json`.

On Windows, these commands do steps 4 and 5:

```powershell
New-Item -ItemType Directory -Force var
```

```powershell
Move-Item "$HOME\Downloads\client_secret*.json" var\gmail_client.json
```

### 4. Sign in

```powershell
.venv\Scripts\python -m scripts.connect_gmail
```

1. Your browser opens. Choose your spare Gmail account.
2. Google warns that the app isn't verified. This is expected, because it is your own test project. Choose **Continue**.
3. Allow the Gmail permission. If there is a tick box, tick it.

The terminal shows "Connected to" and your address when it works.

### 5. Start the app with Gmail

```powershell
$env:MAILBOX = "gmail"
```

```powershell
.venv\Scripts\python -m streamlit run app.py
```

On a Mac or Linux, use `export MAILBOX=gmail` for the first command.

To test it, send your spare Gmail an email from another address. It appears in the app's Inbox shortly after.

### Good to know

- The app only reads new inbox emails that arrive after you connect, and marks them as read.
- Auto-reply is off each time the app starts. You can turn it on under **Rules**.
- If you set an Adaption key, the text of each new email is sent to Adaption.
- The sign-in expires after 7 days. Repeat step 4, then restart the app.
- Run only one copy of the app at a time.
- To go back to the pretend inbox, open a new terminal and start the app normally.
- To disconnect, delete the `var` folder and remove the app from your [Google connections](https://myaccount.google.com/connections).

### Keep your keys private

Never share or upload your API key or anything in `var`. That folder holds your Gmail access and emails. Git ignores it, and this repository contains no keys or sign-in files.

If one gets out, delete the key or client where you created it and make a new one.

## OVO Arena output

**[arena/answers.json](arena/answers.json)** holds our agent's answers for all 135 labelled test emails. Live Adaption models read every email and wrote every reply in it: `qwen4-35b-a3b` reads, and `gemma-4-31b-it` writes.

| Result | Count |
|---|---|
| Category | 95 real deals, 21 scams, 12 spam, 7 other |
| Risk | 21 high, 30 medium, 84 low |
| Priority | 30 high, 73 medium, 32 low |
| Route | 40 automatic replies, 62 for a person, 33 with no reply |
| Drafted replies | 88 |

Each answer includes the category, risk, priority, reasons, next step, deal details, route, drafted reply and the models used. For example, here is part of the answer for email `s01`:

```json
{
  "email_id": "s01",
  "category": "real_deal",
  "risk_level": "low",
  "priority": "medium",
  "risk_score": 0,
  "next_step": "Show interest and ask for the brief and terms. Don't accept yet.",
  "action": "strong",
  "route": "auto",
  "models": { "reader": "qwen4-35b-a3b", "writer": "gemma-4-31b-it" }
}
```

For a quick view, open [arena/triage.csv](arena/triage.csv) in Excel. [arena/README.md](arena/README.md) explains the format and when the output was made. See [Results](docs/HOW_IT_WORKS.md#results) for the scores.

To generate it again with your own Adaption key, which replaces both files:

```powershell
.venv\Scripts\python -m scripts.run_arena
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognized | Reinstall Python with **Add python.exe to PATH** ticked, then open a new terminal. |
| `requirements.txt` not found | Open the terminal in the folder that contains `app.py`. |
| The page doesn't open | Check that the terminal is still running, and use the address it shows. |
| "Save the OAuth client file from Google Cloud" | `var/gmail_client.json` is missing. Repeat Gmail step 3. |
| "Access blocked" or `access_denied` | Add your spare Gmail as a test user in Gmail step 2. |
| "Google refused access" | Enable the Gmail API in Gmail step 1, and allow the Gmail permission when you sign in. |
| "The Gmail sign-in has expired" | Repeat Gmail step 4, then restart the app. |

## Project details

The AI only reads emails and writes drafts. Ordinary code decides what can be sent, so instructions hidden in an email can't trigger a reply. The AI can still misjudge new emails.

See [How it works](docs/HOW_IT_WORKS.md) for the design, test results, known issues and trade-offs.

| Folder or file | What it holds |
|---|---|
| `app.py`, `ui/` | The app and its pages |
| `src/` | The email pipeline, one file per step |
| `scripts/` | The pretend Gmail, Gmail sign-in and scoring tools |
| `data/` | Sample emails, and the creator's rates and limits |
| `arena/` | The app's answers for 135 test emails |
| `tests/` | Offline tests |
| `demo/` | An early demo, not used by the app |

To run the tests, which need no key or Gmail:

```powershell
.venv\Scripts\python -m pytest -q
```
