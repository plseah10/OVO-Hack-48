"""Turns words such as "tomorrow" or "within 48 hours" into a date, counted from when the email arrived."""

import re
from datetime import datetime, timedelta

WORDS = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "couple of": 2,
    "a couple of": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
    "fourteen": 14,
    "twenty-four": 24,
    "thirty-six": 36,
    "forty-eight": 48,
    "seventy-two": 72,
}
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
NUMBER = r"\d{1,3}|" + "|".join(sorted(WORDS, key=len, reverse=True))
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b"
SPAN = rf"(?:within|in|over|next)\s+(?:the\s+)?(?:next\s+)?(?:{NUMBER})[\s-]+(?:hour|day|week)s?"
DATE = rf"\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{MONTH}(?:,?\s+20\d\d)?|{MONTH}\s+\d{{1,2}}(?!\d)(?:st|nd|rd|th)?(?:,?\s+20\d\d)?|20\d\d-\d\d-\d\d"
WHEN = (
    rf"(?:{SPAN}|{DATE}|today|tonight|this (?:morning|afternoon|evening|week)|tomorrow|end of (?:the )?(?:day|week)|"
    rf"(?:next |this )?(?:{'|'.join(DAYS)})|as soon as possible|asap|right away)\b"
)


def resolve(quote, received: datetime):
    """The moment the words point to, or None when they are too vague. A bare date means the end of that day."""
    t = re.sub(r"\s+", " ", (quote or "").lower().replace("’", "'"))
    if not t:
        return None
    end = received.replace(hour=23, minute=59, second=0, microsecond=0)
    clock = re.search(r"\b(\d{1,2})(?::(\d\d))?\s?([ap])\.?m\b", t)

    def at(day):
        if clock:
            hour = int(clock[1]) % 12 + (12 if clock[3] == "p" else 0)
            return day.replace(hour=hour, minute=int(clock[2] or 0))
        return day

    def build(y, m, d):
        try:
            day = end.replace(year=int(y) if y else received.year, month=m, day=d)
            if not y and day < received - timedelta(days=30):  # "12 February" written in December is next year
                day = day.replace(year=day.year + 1)
            return at(day)
        except ValueError:
            return None

    if m := re.search(r"\b(20\d\d)-(\d\d)-(\d\d)\b", t):
        return build(m[1], int(m[2]), int(m[3]))
    if m := re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH}),?(?:\s+(20\d\d))?", t):
        return build(m[3], MONTHS.index(m[2][:3]) + 1, int(m[1]))
    if m := re.search(rf"\b({MONTH})\s+(\d{{1,2}})(?!\d)(?:st|nd|rd|th)?,?(?:\s+(20\d\d))?", t):
        return build(m[3], MONTHS.index(m[1][:3]) + 1, int(m[2]))
    if m := re.search(rf"\b({NUMBER})[\s-]+(hour|day|week)s?\b", t):
        n = int(m[1]) if m[1].isdigit() else WORDS[m[1]]
        return (
            received + timedelta(hours=n) if m[2] == "hour" else end + timedelta(days=n * (7 if m[2] == "week" else 1))
        )
    if re.search(r"\b(today|tonight|this (?:morning|afternoon|evening)|end of (?:the )?day|eod|midnight)\b", t):
        return at(end)
    if "tomorrow" in t:
        return at(end + timedelta(days=1))
    if re.search(r"\b(asap|as soon as possible|right away|immediately)\b", t):
        return end
    if m := re.search(rf"\b(next )?({'|'.join(DAYS)})\b", t):
        ahead = (DAYS.index(m[2]) - received.weekday()) % 7
        if m[1] and ahead < 7 - received.weekday():
            ahead += 7  # "next Friday" is the one in the following week
        return at(end + timedelta(days=ahead))
    if re.search(r"\b(this|end of (?:the )?) ?week\b", t):
        return end + timedelta(days=6 - received.weekday())
    if "next week" in t:
        return end + timedelta(days=7 - received.weekday())
    if m := re.search(rf"\b({MONTH})(?:\s+(20\d\d))?", t):  # a month alone: count from its first day
        day = build(m[2], MONTHS.index(m[1][:3]) + 1, 1)
        this_month = day and (day.month == received.month) and (not m[2] or day.year == received.year)
        return None if this_month else day
    return None


def month_only(quote):
    """True for "March 2027", where the exact day still has to be agreed."""
    return bool(re.fullmatch(rf"\W*(?:in |early |mid-?|late )*{MONTH}(?:\s+20\d\d)?\W*", (quote or "").lower().strip()))


def asked_to_reply(text):
    """Plain-code search for a reply deadline, in case the reading model missed it."""
    ask = r"(?:repl(?:y|ies)|respon[ds]\w*|confirm\w*|answer|let (?:us|me) know|(?:get back to|contact) (?:us|me)|hear from you|need to know|decid\w+|decision|(?:pick|choos|select|finali[sz])\w*[^.!?\n]{0,15}creators?)"
    m = re.search(rf"\b{ask}\b[^.!?\n]{{0,40}}?\b((?:by |before |until )?{WHEN})", text, re.I)
    return m[1] if m else None
