"""Turn a month's numbers into short, plain-English observations.

Used on the dashboard and in the PDF report. Each rule is simple on purpose,
so it's easy to explain and to add new ones.
"""

from __future__ import annotations

import pandas as pd

from .budget import MonthSummary
from .defaults import UNCATEGORIZED
from .formatting import money, month_label, percent

# Only mention month-over-month changes that are big enough to matter
MIN_CHANGE_RATIO = 0.2


def generate_insights(summary: MonthSummary, merchants: pd.DataFrame,
                      symbol: str = "$", decimals: int = 2, limit: int = 6) -> list[str]:
    fmt = lambda x: money(x, symbol, decimals)  # noqa: E731
    tips: list[str] = []
    t = summary.table

    # 1. Overall budget
    if summary.budget > 0:
        if summary.spent > summary.budget:
            tips.append(f"You spent {fmt(summary.spent)}, which is {fmt(summary.spent - summary.budget)} "
                        f"over your total budget of {fmt(summary.budget)}.")
        else:
            tips.append(f"You spent {fmt(summary.spent)} of your {fmt(summary.budget)} budget "
                        f"({percent(summary.pct_used)}), leaving {fmt(summary.remaining)}.")
    elif summary.spent > 0:
        tips.append(f"You spent {fmt(summary.spent)}. Set budgets to track this against a target.")

    # 2. Categories over budget (worst first)
    if not t.empty:
        over = t[t["status"] == "Over budget"].copy()
        over["over_by"] = over["spent"] - over["budget"]
        for _, row in over.sort_values("over_by", ascending=False).head(3).iterrows():
            tips.append(f"{row['category']} is {percent(row['pct_used'] - 1)} over budget "
                        f"({fmt(row['over_by'])} over).")
        near = t[t["status"] == "Near limit"]
        if not near.empty:
            names = ", ".join(near["category"].head(3))
            tips.append(f"Close to the limit: {names}.")

    # 3. Savings
    if summary.income > 0:
        if summary.net >= 0:
            tips.append(f"You saved {percent(summary.savings_rate)} of your income ({fmt(summary.net)}).")
        else:
            tips.append(f"You spent {fmt(-summary.net)} more than you earned this month.")

    # 4. Biggest change vs last month: increases first (more useful to act on)
    if not t.empty and t["prev_spent"].notna().any():
        changes = t[(t["category"] != UNCATEGORIZED) & t["prev_spent"].notna() & (t["prev_spent"] > 0)].copy()
        if not changes.empty:
            changes["ratio"] = changes["change"] / changes["prev_spent"]
            changes = changes[changes["ratio"].abs() >= MIN_CHANGE_RATIO]
            increases = changes[changes["change"] > 0]
            pick = increases if not increases.empty else changes
            if not pick.empty:
                row = pick.loc[pick["change"].abs().idxmax()]
                direction = "up" if row["change"] > 0 else "down"
                tips.append(f"{row['category']} is {direction} {percent(abs(row['ratio']))} "
                            f"vs {month_label(summary.prev_month, short=True)} "
                            f"({fmt(row['prev_spent'])} → {fmt(row['spent'])}).")

    # 5. Most frequent merchant (habits show up in how OFTEN you buy, not just how much)
    if merchants is not None and not merchants.empty:
        regular = merchants[merchants["count"] >= 3].sort_values(["count", "spent"], ascending=False)
        if not regular.empty:
            top = regular.iloc[0]
            tips.append(f"Most frequent merchant: {top['merchant'].title()}, {int(top['count'])} "
                        f"times for {fmt(top['spent'])} in total.")

    # 6. Housekeeping
    if summary.uncategorized_count:
        n = summary.uncategorized_count
        tips.append(f"{n} transaction{'s are' if n != 1 else ' is'} still uncategorized.")

    return tips[:limit]
