"""The workspace: everything you've set up, apart from the transactions themselves.

It is one plain dict so it can be saved as JSON:

    settings    currency symbol, decimals
    categories  [{"name": "Groceries", "type": "expense"}, ...]
    budgets     {"2026-11": {"Groceries": 450, ...}}   (see budget.py)
    rules       {"merchant": {"starbucks": "Eating Out"},
                 "keyword":  [{"keyword": "gym", "category": "Health & Fitness"}]}
    overrides   {"<transaction id>": "Shopping"}       one-off changes
    mappings    {"<csv header signature>": {...}}      remembered bank formats

Categories are NOT stored on transactions: they're always recalculated from
the rules, so changing a rule instantly updates every transaction.
"""

from __future__ import annotations

import copy

from .defaults import DEFAULT_CATEGORIES

WORKSPACE_VERSION = 1
DEFAULT_SETTINGS = {"currency_symbol": "$", "decimals": 2}


def new_workspace() -> dict:
    return {
        "version": WORKSPACE_VERSION,
        "settings": dict(DEFAULT_SETTINGS),
        "categories": copy.deepcopy(DEFAULT_CATEGORIES),
        "budgets": {},
        "rules": {"merchant": {}, "keyword": []},
        "overrides": {},
        "mappings": {},
    }


def category_names(ws: dict, kind: str | None = None) -> list[str]:
    return [c["name"] for c in ws["categories"] if kind is None or c["type"] == kind]


def learn_merchant(ws: dict, merchant: str, category: str, txn_ids: list[str] = ()) -> None:
    """Remember that a merchant belongs to a category.

    Any one-off overrides on these transactions are cleared so the new rule
    takes effect.
    """
    ws["rules"]["merchant"][merchant] = category
    for txn_id in txn_ids:
        ws["overrides"].pop(txn_id, None)


def set_override(ws: dict, txn_id: str, category: str) -> None:
    ws["overrides"][txn_id] = category


def save_budget(ws: dict, month: str, values: dict[str, float], apply_to: str = "onward") -> None:
    """Save budgets for a month.

    apply_to="onward": this month and later months (until the next month you
                       changed), past months keep their budgets.
    apply_to="all":    replace every saved version, so all months use these.
    """
    clean = {k: float(v) for k, v in values.items() if v is not None and float(v) > 0}
    if apply_to == "all":
        ws["budgets"] = {month: clean}
    else:
        ws["budgets"][month] = clean


def rename_category(ws: dict, old: str, new: str) -> None:
    """Rename a category everywhere it's referenced."""
    for c in ws["categories"]:
        if c["name"] == old:
            c["name"] = new
    for version in ws["budgets"].values():
        if old in version:
            version[new] = version.pop(old)
    for key, cat in ws["rules"]["merchant"].items():
        if cat == old:
            ws["rules"]["merchant"][key] = new
    for rule in ws["rules"]["keyword"]:
        if rule["category"] == old:
            rule["category"] = new
    for txn_id, cat in ws["overrides"].items():
        if cat == old:
            ws["overrides"][txn_id] = new


def remove_categories(ws: dict, names: set[str]) -> None:
    """Delete categories and every rule/budget that points to them."""
    ws["categories"] = [c for c in ws["categories"] if c["name"] not in names]
    for version in ws["budgets"].values():
        for name in names:
            version.pop(name, None)
    ws["rules"]["merchant"] = {k: v for k, v in ws["rules"]["merchant"].items() if v not in names}
    ws["rules"]["keyword"] = [r for r in ws["rules"]["keyword"] if r["category"] not in names]
    ws["overrides"] = {k: v for k, v in ws["overrides"].items() if v not in names}


def upgrade(ws: dict) -> dict:
    """Fill in anything missing (e.g. from an older backup file)."""
    base = new_workspace()
    for key, value in base.items():
        ws.setdefault(key, value)
    for key, value in base["settings"].items():
        ws["settings"].setdefault(key, value)
    ws["rules"].setdefault("merchant", {})
    ws["rules"].setdefault("keyword", [])
    return ws
