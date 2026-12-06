"""Budget vs actual maths.

Budgets are stored per month, like versions:

    {"2026-09": {"Groceries": 400, ...},
     "2026-11": {"Groceries": 450, ...}}

The budget for a month is the most recent version at or before that month
(Sep and Oct use the 2026-09 version; Nov onward uses 2026-11). Changing your
budget in November therefore never rewrites September's report. Months before
your first saved budget use that first budget.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd

from .defaults import UNCATEGORIZED
from .formatting import previous_month

# A category is "near limit" once it has used this share of its budget
NEAR_LIMIT = 0.8
STATUS_ORDER = {"Over budget": 0, "Near limit": 1, "On track": 2, "No budget": 3}


def names_of_type(categories: list[dict], kind: str) -> list[str]:
    return [c["name"] for c in categories if c["type"] == kind]


def with_month(df: pd.DataFrame) -> pd.DataFrame:
    """Add a 'month' column like '2026-11'."""
    out = df.copy()
    out["month"] = out["date"].dt.strftime("%Y-%m") if len(out) else pd.Series(dtype="object")
    return out


def available_months(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return []
    return sorted(df["date"].dt.strftime("%Y-%m").unique().tolist())


def budget_for_month(budgets: dict[str, dict[str, float]], month: str) -> dict[str, float]:
    """The budget that applies to a month (see the module docstring)."""
    if not budgets:
        return {}
    earlier = [m for m in budgets if m <= month]
    version = max(earlier) if earlier else min(budgets)
    return dict(budgets[version])


def spending_by_category(df: pd.DataFrame, month: str, categories: list[dict]) -> pd.Series:
    """Net spending per expense category in a month (refunds reduce it)."""
    spend_cats = set(names_of_type(categories, "expense")) | {UNCATEGORIZED}
    if df.empty:
        return pd.Series(dtype=float)
    d = with_month(df)
    d = d[(d["month"] == month) & d["category"].isin(spend_cats)]
    return (-d.groupby("category")["amount"].sum()).astype(float)


def income_total(df: pd.DataFrame, month: str, categories: list[dict]) -> float:
    if df.empty:
        return 0.0
    d = with_month(df)
    d = d[(d["month"] == month) & d["category"].isin(names_of_type(categories, "income"))]
    return float(d["amount"].sum())


def budget_status(spent: float, budget: float) -> str:
    if not budget or budget <= 0:
        return "No budget"
    if abs(spent - budget) < 0.01:
        return "On track"  # spent exactly as planned, typical for fixed bills like rent
    ratio = spent / budget
    if ratio > 1:
        return "Over budget"
    if ratio >= NEAR_LIMIT:
        return "Near limit"
    return "On track"


@dataclass
class MonthSummary:
    month: str
    table: pd.DataFrame          # one row per category (see monthly_summary)
    income: float
    spent: float
    budget: float
    remaining: float
    pct_used: float | None
    net: float                   # income - spent
    savings_rate: float | None   # net / income
    prev_month: str
    prev_spent: float | None     # None when there's no data for the previous month
    txn_count: int
    uncategorized_count: int


def monthly_summary(df: pd.DataFrame, month: str, budgets: dict,
                    categories: list[dict]) -> MonthSummary:
    """Everything the dashboard and the PDF report need for one month.

    table columns: category, budget, spent, remaining, pct_used, status,
                   prev_spent, change
    """
    months = available_months(df)
    budget = budget_for_month(budgets, month)
    spent = spending_by_category(df, month, categories)
    prev = previous_month(month)
    has_prev = prev in months
    prev_spent = spending_by_category(df, prev, categories) if has_prev else pd.Series(dtype=float)

    rows = []
    for name in names_of_type(categories, "expense") + [UNCATEGORIZED]:
        b = float(budget.get(name, 0) or 0)
        s = float(spent.get(name, 0.0))
        if b <= 0 and abs(s) < 0.005:
            continue
        p = float(prev_spent.get(name, 0.0)) if has_prev else None
        rows.append({
            "category": name,
            "budget": b,
            "spent": s,
            "remaining": b - s,
            "pct_used": s / b if b > 0 else None,
            "status": budget_status(s, b),
            "prev_spent": p,
            "change": (s - p) if p is not None else None,
        })

    table = pd.DataFrame(rows, columns=["category", "budget", "spent", "remaining", "pct_used",
                                        "status", "prev_spent", "change"])
    if not table.empty:
        table["_order"] = table["status"].map(STATUS_ORDER)
        table["_last"] = table["category"].eq(UNCATEGORIZED)
        table = (table.sort_values(["_last", "_order", "spent"], ascending=[True, True, False])
                 .drop(columns=["_order", "_last"]).reset_index(drop=True))

    total_spent = float(spent.sum()) if len(spent) else 0.0
    total_budget = float(sum(v for k, v in budget.items()
                             if k in names_of_type(categories, "expense")))
    income = income_total(df, month, categories)
    net = income - total_spent

    month_rows = with_month(df)
    month_rows = month_rows[month_rows["month"] == month] if len(month_rows) else month_rows
    return MonthSummary(
        month=month,
        table=table,
        income=income,
        spent=total_spent,
        budget=total_budget,
        remaining=total_budget - total_spent,
        pct_used=(total_spent / total_budget) if total_budget > 0 else None,
        net=net,
        savings_rate=(net / income) if income > 0 else None,
        prev_month=prev,
        prev_spent=float(prev_spent.sum()) if has_prev else None,
        txn_count=int(len(month_rows)),
        uncategorized_count=int((month_rows["category"] == UNCATEGORIZED).sum()) if len(month_rows) else 0,
    )


def monthly_trend(df: pd.DataFrame, budgets: dict, categories: list[dict]) -> pd.DataFrame:
    """One row per month: spent, income, budget. Used for the trend chart."""
    rows = []
    expense = names_of_type(categories, "expense")
    for m in available_months(df):
        b = budget_for_month(budgets, m)
        rows.append({
            "month": m,
            "spent": float(spending_by_category(df, m, categories).sum()),
            "income": income_total(df, m, categories),
            "budget": float(sum(v for k, v in b.items() if k in expense)),
        })
    return pd.DataFrame(rows, columns=["month", "spent", "income", "budget"])


def round_nice(x: float) -> float:
    """Round UP to a tidy number: 437 -> 440, 1,234,567 -> 1,300,000."""
    if x <= 0:
        return 0
    step = 10 ** max(math.floor(math.log10(x)) - 1, 0)
    return math.ceil(x / step) * step


def suggest_budgets(df: pd.DataFrame, categories: list[dict], up_to_month: str,
                    window: int = 3) -> dict[str, float]:
    """Suggest a budget per category from your average spending.

    Uses the last `window` months of data up to and including `up_to_month`.
    """
    months = [m for m in available_months(df) if m <= up_to_month][-window:]
    if not months:
        return {}
    totals: dict[str, float] = {}
    for m in months:
        for cat, amount in spending_by_category(df, m, categories).items():
            if cat != UNCATEGORIZED:
                totals[cat] = totals.get(cat, 0.0) + float(amount)
    return {cat: round_nice(total / len(months)) for cat, total in totals.items() if total > 0}


def top_merchants(df: pd.DataFrame, month: str, categories: list[dict],
                  n: int | None = 5) -> pd.DataFrame:
    """Biggest merchants by net spend in a month: merchant, spent, count (n=None: all)."""
    spend_cats = set(names_of_type(categories, "expense")) | {UNCATEGORIZED}
    d = with_month(df)
    if d.empty:
        return pd.DataFrame(columns=["merchant", "spent", "count"])
    d = d[(d["month"] == month) & d["category"].isin(spend_cats)]
    grouped = d.groupby("merchant_key").agg(spent=("amount", lambda s: -s.sum()),
                                            count=("amount", "size"))
    grouped = grouped[grouped["spent"] > 0].sort_values("spent", ascending=False)
    if n is not None:
        grouped = grouped.head(n)
    return grouped.reset_index().rename(columns={"merchant_key": "merchant"})


def largest_expenses(df: pd.DataFrame, month: str, categories: list[dict], n: int = 10) -> pd.DataFrame:
    spend_cats = set(names_of_type(categories, "expense")) | {UNCATEGORIZED}
    d = with_month(df)
    if d.empty:
        return d
    d = d[(d["month"] == month) & d["category"].isin(spend_cats) & (d["amount"] < 0)]
    return d.sort_values("amount").head(n)
