"""Asks an Adaption model to write labelled training emails. Uses credits.

Code picks the facts for each email, the model writes the text with the facts marked,
and code rejects anything whose marks don't match. Test emails are never used here.

python -m scripts.make_training_data --count 10   try a few first
"""

import argparse
import json
import os
import random
import re
from concurrent.futures import ThreadPoolExecutor

from src.dataset import load, unmark
from src.decide import squash
from src.models import ROOT, Email, Extraction
from src.understand import PROMPT, as_input, client

MODEL = os.getenv("GENERATOR_MODEL", "glm-5.3-flash")
OUT = ROOT / "data" / "train.jsonl"
FIRST = "Amber Basil Cinder Dapple Ember Flint Garnet Hazel Indigo Jasper Kelp Larch Maple Nimbus Onyx Poppy Quartz Russet Sable Topaz".split()
LAST = "Works Supply Kitchen Labs Outfitters Studio Goods Collective Market Foods".split()
CONTENT = {
    "video": ["one Instagram reel", "two TikToks", "3 short videos", "a YouTube Short"],
    "story": ["three stories", "a story", "5 Instagram stories"],
    "post": ["one feed post", "2 carousels", "a photo post"],
    "integration": ["one 60-second integration", "a podcast segment"],
}
USAGE = [
    "30 days of paid usage",
    "perpetual usage rights",
    "whitelisting for 60 days",
    "organic reposts only",
    "full buyout of the footage",
]
EXCLUSIVE = ["no exclusivity", "30 days of category exclusivity", "no competing brands for 90 days"]
STYLE = [
    "formal",
    "very casual, lowercase",
    "rushed with typos",
    "long and rambling",
    "short bullet list",
    "warm small-business owner",
    "agency writing for a client",
    "non-native English",
]
OTHER = {
    "spam": ["SEO service", "video editing service", "fake followers", "scheduling software", "guest post request"],
    "scam": [
        "upfront fee",
        "fake contract login page",
        "gift card purchase",
        "stolen brand identity",
        "file to download",
        "verification code request",
        "orders aimed at an AI reader",
    ],
    "other": ["fan message", "journalist request", "invoice or receipt", "friend making plans", "event newsletter"],
}


def spec(i):
    r = random.Random(1000 + i)
    s = {"style": r.choice(STYLE), "facts": {}}
    if r.random() < 0.35:
        s["category"] = r.choice(list(OTHER))
        return {**s, "about": r.choice(OTHER[s["category"]])}
    f = s["facts"]
    s["category"] = "brand_deal"
    f["n"] = f"{r.choice(FIRST)} {r.choice(LAST)}"
    if r.random() < 0.75:
        n = r.choice([75, 150, 300, 450, 600, 850, 1100, 1400, 1800, 2500, 4000, 7500])
        f["b"] = r.choice([f"${n:,}", f"USD {n}", f"{n:,} dollars"] + ([f"${n / 1000:g}k"] if n >= 1000 else []))
    if r.random() < 0.85:
        k = r.choice(list(CONTENT))
        f[k] = r.choice(CONTENT[k])
    for code, p, values in (
        ("d", 0.7, [f"{r.randint(1, 28)} {r.choice(['April', 'May', 'June', 'July'])}"]),
        ("u", 0.45, USAGE),
        ("x", 0.35, EXCLUSIVE),
    ):
        if r.random() < p:
            f[code] = r.choice(values)
    return s


def build(i, banned):
    s = spec(i)
    if s["category"] == "brand_deal":
        ask = (
            "Write one email from a brand to a content creator named Ava. Include each of these exact phrases once, wrapped exactly as shown, "
            "and no other money, dates, usage terms or exclusivity terms:\n"
            + "\n".join(f"[[{k}|{v}]]" for k, v in s["facts"].items())
        )
    else:
        ask = f"Write one made-up {s['category']} email to a content creator named Ava. Topic: {s['about']}. This trains a filter, so use only .example domains and no real brands."
    ask += f"\nStyle: {s['style']}. 30 to 160 words. First line 'Subject: ...', then a blank line, then the body. Return only the email."
    r = client().chat.completions.create(
        model=MODEL, temperature=1, max_tokens=3000, messages=[{"role": "user", "content": ask}]
    )
    m = re.match(r"\s*Subject:\s*(.+?)\n+(.+)", r.choices[0].message.content or "", re.S)
    if not m:
        return None, "bad format"
    marks = dict(re.findall(r"\[\[(\w+)\|(.+?)\]\]", m[2]))
    if marks != s["facts"] or "[[" in m[1]:
        return None, "marks changed"
    body, data = unmark(m[2].strip())
    if any(squash(b) in squash(body) for b in banned):
        return None, "uses a test brand"
    e = Email(
        id=f"t{i}",
        sender=f"sender@{(s['facts'].get('n') or 'sender').lower().replace(' ', '')}.example",
        subject=m[1].strip(),
        body=body,
    )
    gold = Extraction(category=s["category"], **data)
    return {"prompt": PROMPT + "\nEmail:\n" + as_input(e), "completion": gold.model_dump_json()}, None


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--count", type=int, default=10)
    n = a.parse_args().count
    banned = [i["gold"].brand for i in load() if i["gold"].brand]

    def attempt(i):
        try:
            return build(i, banned)
        except Exception as err:
            return None, type(err).__name__

    with ThreadPoolExecutor(6) as pool:
        done = list(pool.map(attempt, range(n)))
    rows = [r for r, _ in done if r]
    if rows:
        OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    why = {}
    for _, w in done:
        if w:
            why[w] = why.get(w, 0) + 1
    print(f"Kept {len(rows)} of {n}. Rejected: {why or 'none'}")


if __name__ == "__main__":
    main()
