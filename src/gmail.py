"""The real Gmail. Same calls as the pretend one, plus a Google sign-in.

Connect once with: python -m scripts.connect_gmail
"""

import json
import threading

from .mailbox import Mailbox
from .models import ROOT

API = "https://gmail.googleapis.com"
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]  # read, mark as read and send. No permanent delete
CLIENT = ROOT / "var" / "gmail_client.json"  # downloaded from Google Cloud
TOKEN = ROOT / "var" / "gmail_token.json"  # written by connect_gmail. Anyone holding it can use the mailbox
AGAIN = "Run: python -m scripts.connect_gmail"


class GmailBox(Mailbox):
    def __init__(self, creds, account, since, name="Ava"):
        self.base, self.creds, self.account = API, creds, account
        self.me = f"{name}'s team <{account}>"
        # Leave older unread mail alone, and never answer ourselves.
        self.query = f"after:{int(since)} -from:me"
        self.lock = threading.Lock()  # the worker and the app both use this mailbox

    @classmethod
    def load(cls, name="Ava", path=TOKEN):
        from google.oauth2.credentials import Credentials

        if not path.exists():
            raise RuntimeError(f"Gmail isn't connected yet. {AGAIN}")
        saved = json.loads(path.read_text(encoding="utf-8"))
        return cls(Credentials.from_authorized_user_info(saved, SCOPES), saved["account"], saved["since"], name)

    def _headers(self):
        from google.auth.exceptions import RefreshError
        from google.auth.transport.requests import Request

        with self.lock:
            if not self.creds.valid:
                try:
                    self.creds.refresh(Request())
                except RefreshError as e:
                    raise RuntimeError(f"The Gmail sign-in has expired or was removed. {AGAIN}, then restart the app") from e
            return {**super()._headers(), "Authorization": f"Bearer {self.creds.token}"}

    def address(self) -> str:
        return self._call("/gmail/v1/users/me/profile")["emailAddress"]

    def knows(self, address) -> bool:
        return False  # made-up addresses never exist in the real world

    def deliver(self, raw, auth="pass"):
        raise RuntimeError("Samples can only be delivered to the pretend inbox")
