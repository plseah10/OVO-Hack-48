"""Signs in to a real Gmail once and saves the permission in var/, which git ignores.

Run: python -m scripts.connect_gmail
"""

import json
import time
from urllib.error import HTTPError

from src.gmail import CLIENT, SCOPES, TOKEN, GmailBox


def save(creds, account, path=TOKEN, now=time.time):
    """Reconnecting the same account keeps its start time, so mail that came in meanwhile is still read."""
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    since = old["since"] if old.get("account") == account else int(now())
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({**json.loads(creds.to_json()), "account": account, "since": since}), encoding="utf-8")


def main():
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CLIENT.exists():
        raise SystemExit(f"Save the OAuth client file from Google Cloud as {CLIENT} first. The README has the steps.")
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES)
    print("Opening your browser. Sign in with the TEST Gmail account.")
    creds = flow.run_local_server(host="127.0.0.1", port=0, prompt="consent select_account")
    try:
        account = GmailBox(creds, "", 0).address()
    except HTTPError as e:
        if e.code != 403:
            raise
        raise SystemExit(
            "Google refused access. Check that the Gmail API is enabled in your project, "
            "and that you ticked the Gmail permission when signing in. Then run this again."
        ) from e
    save(creds, account)
    print(f"Connected to {account}. Only mail that arrives after the first connection is read.")


if __name__ == "__main__":
    main()
