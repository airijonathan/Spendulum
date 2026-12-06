"""Sort transactions into categories with rules that learn from your edits.

For each transaction the FIRST rule that matches wins:

    1. One-off override   - you changed just this one transaction
    2. Learned merchant   - you taught Spendulum "this merchant is Eating Out"
    3. Your keywords      - keyword rules you added in Settings
    4. Built-in keywords  - the defaults in defaults.py
    5. Money in           - any other positive amount is treated as Income
    6. Uncategorized      - nothing matched; waiting for you to teach it
"""

from __future__ import annotations

import re
from functools import lru_cache

import pandas as pd

from .defaults import DEFAULT_KEYWORDS, INCOME, UNCATEGORIZED

# Words that carry no meaning about WHO you paid; removed to find the merchant
NOISE_WORDS = {
    "pos", "purchase", "purchased", "debit", "credit", "card", "visa", "mastercard",
    "mc", "eftpos", "contactless", "payment", "pmt", "trx", "txn", "ref", "id", "no",
    "online", "www", "com", "co", "inc", "ltd", "llc", "pty", "corp", "sq", "tst",
    "paypal", "pp", "pending", "recurring", "intl", "international", "the", "store",
    "dd", "so", "fpo", "bill", "billpay", "ach", "pymt", "trf", "xfer",
    "and", "of", "at", "for", "to", "from",
}


def clean_text(text: str) -> str:
    """Lowercase, drop apostrophes, turn punctuation into spaces.

    "McDonald's #123" -> "mcdonalds 123" ; "APPLE.COM/BILL" -> "apple com bill"
    """
    text = str(text).lower().replace("'", "").replace("’", "")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def merchant_key(description: str) -> str:
    """A short, stable name for the merchant, used to remember your edits.

    "POS 1234 STARBUCKS #567 SEATTLE" -> "starbucks seattle"
    Numbers (card numbers, store numbers, dates, references) and noise words
    are removed, and only the first three meaningful words are kept.
    """
    words = [w for w in clean_text(description).split()
             if not any(ch.isdigit() for ch in w) and w not in NOISE_WORDS and len(w) > 1]
    key = " ".join(words[:3])
    return key or clean_text(description)


@lru_cache(maxsize=None)
def _compile(keyword: str) -> re.Pattern:
    """Whole-word match: 'bar' matches 'joe's bar' but not 'barber'."""
    return re.compile(r"(?<![a-z0-9])" + re.escape(clean_text(keyword)) + r"(?![a-z0-9])")


def build_keyword_list(pairs: list[tuple[str, str]]) -> list[tuple[re.Pattern, str, str]]:
    """Sort (keyword, category) pairs longest-first and pre-compile them."""
    pairs = [(k, c) for k, c in pairs if clean_text(k)]
    pairs.sort(key=lambda kc: len(clean_text(kc[0])), reverse=True)
    return [(_compile(k), k, c) for k, c in pairs]


def default_keyword_pairs() -> list[tuple[str, str]]:
    return [(kw, cat) for cat, kws in DEFAULT_KEYWORDS.items() for kw in kws]


class Categorizer:
    """Holds the rules and categorizes one transaction at a time."""

    def __init__(self, rules: dict, overrides: dict, categories: list[dict]):
        self.valid = {c["name"] for c in categories}
        self.types = {c["name"]: c["type"] for c in categories}
        self.overrides = {k: v for k, v in (overrides or {}).items() if v in self.valid}
        self.merchants = {k: v for k, v in (rules.get("merchant") or {}).items() if v in self.valid}
        self.user_keywords = build_keyword_list(
            [(r["keyword"], r["category"]) for r in rules.get("keyword") or []
             if r.get("category") in self.valid])
        self.default_keywords = build_keyword_list(
            [(k, c) for k, c in default_keyword_pairs() if c in self.valid])

    def _keyword_match(self, text: str, amount: float, keywords) -> tuple[str, str] | None:
        for pattern, keyword, category in keywords:
            if pattern.search(text):
                # Income keywords only apply to money coming IN
                if self.types.get(category) == "income" and amount < 0:
                    continue
                return category, keyword
        return None

    def categorize(self, txn_id: str, description: str, amount: float) -> tuple[str, str]:
        """Return (category, reason) for one transaction."""
        if txn_id in self.overrides:
            return self.overrides[txn_id], "Changed by you (this transaction only)"

        key = merchant_key(description)
        if key in self.merchants:
            return self.merchants[key], f'Learned merchant "{key}"'

        text = clean_text(description)
        hit = self._keyword_match(text, amount, self.user_keywords)
        if hit:
            return hit[0], f'Your keyword "{hit[1]}"'
        hit = self._keyword_match(text, amount, self.default_keywords)
        if hit:
            return hit[0], f'Keyword "{hit[1]}"'

        if amount > 0 and INCOME in self.valid:
            return INCOME, "Money in"
        return UNCATEGORIZED, "No rule matched yet"


def categorize(df: pd.DataFrame, rules: dict, overrides: dict, categories: list[dict]) -> pd.DataFrame:
    """Return a copy of df with merchant_key, category and matched_by columns."""
    out = df.copy()
    if out.empty:
        for col in ["merchant_key", "category", "matched_by"]:
            out[col] = pd.Series(dtype="object")
        return out

    engine = Categorizer(rules, overrides, categories)
    results = [engine.categorize(i, d, a)
               for i, d, a in zip(out["id"], out["description"], out["amount"])]
    out["merchant_key"] = out["description"].map(merchant_key)
    out["category"] = [r[0] for r in results]
    out["matched_by"] = [r[1] for r in results]
    return out
