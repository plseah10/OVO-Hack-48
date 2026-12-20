"""Shared data shapes for the pipeline."""

import json
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent


class Email(BaseModel):
    id: str
    thread_id: str = ""
    message_id: str = ""
    sender: str
    reply_to: str = ""
    subject: str = ""
    body: str = ""
    links: list[str] = []
    attachments: list[str] = []
    auth: Literal["pass", "fail", "missing"] = "missing"
    address: Literal["exists", "missing", "unknown"] = "unknown"  # set by src/sender.py
    received: str = ""  # local time it arrived, as given by the mailbox
    bulk: bool = False


class Deliverable(BaseModel):
    quote: str = Field(description="Exact words from the email, such as 'two TikTok videos'")
    kind: Literal["video", "story", "post", "integration", "other"]


Flag = Literal[
    "open_ended_usage",
    "limits_other_work",
    "unusual_payment",
    "orders_to_reader",
    "asks_for_access_or_money",
    "gambling",
    "unusual_work",
    "unlimited_revisions",
    "no_obligation_gift",
]


class Extraction(BaseModel):
    """What a reader (model or rules) returns. Every quote must be copied from the email."""

    category: Literal["brand_deal", "spam", "scam", "other"]
    brand: Optional[str] = None
    budget: Optional[str] = None
    deliverables: list[Deliverable] = []
    deadline: Optional[str] = None
    usage: Optional[str] = None
    exclusivity: Optional[str] = None
    respond_by: Optional[str] = None
    payment_terms: Optional[str] = None
    platform: Optional[str] = None
    contact: Optional[str] = None
    campaign: Optional[str] = None
    flags: list[Flag] = []


class Risk(BaseModel):
    score: int
    reasons: list[str]
    commercial_score: int = 0
    commercial_reasons: list[str] = Field(default_factory=list)


class Facts(BaseModel):
    """Verified details. Numbers are worked out by code, never taken from a model."""

    category: str
    brand: Optional[str] = None
    budget: Optional[str] = None
    budget_low: Optional[float] = None
    budget_high: Optional[float] = None
    deliverables: list[dict] = []  # quote, kind, count
    deadline: Optional[str] = None
    usage: Optional[str] = None
    exclusivity: Optional[str] = None
    respond_by: Optional[str] = None
    payment_terms: Optional[str] = None
    platform: Optional[str] = None
    contact: Optional[str] = None
    campaign: Optional[str] = None
    flags: list[str] = []
    problems: list[str] = []


class Decision(BaseModel):
    action: Literal["strong", "counter", "ask", "decline", "review", "scam", "spam"]
    fair_usd: Optional[float] = None
    floor_usd: Optional[float] = None


class Triage(BaseModel):
    category: Literal["real_deal", "spam", "scam", "other"]
    risk: Literal["low", "medium", "high"]
    priority: Literal["low", "medium", "high"]
    why: list[str] = []  # reasons for the priority
    next_step: str = ""
    reply_by: Optional[str] = None
    live_by: Optional[str] = None
    missing: list[str] = []


class Route(BaseModel):
    to: Literal["auto", "person", "none"]
    reasons: list[str] = []


class Result(BaseModel):
    email: Email
    risk: Risk
    facts: Facts
    decision: Decision
    triage: Triage
    draft: Optional[str] = None
    guard: list[str] = []
    route: Route
    reader: str
    writer: Optional[str] = None
    seconds: float = 0  # working time, without waiting for the rate limit
    waited: float = 0


def load_creator(path=ROOT / "data" / "creator.json") -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


