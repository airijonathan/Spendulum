import pandas as pd
import pytest

from spendulum.budget import (budget_for_month, budget_status, monthly_summary, monthly_trend,
                              round_nice, suggest_budgets)
from spendulum.categorize import categorize
from spendulum.workspace import new_workspace, save_budget


def make_txns(rows):
    df = pd.DataFrame(rows, columns=["date", "description", "amount"])
    df["date"] = pd.to_datetime(df["date"])
    df["id"] = [f"t{i}" for i in range(len(df))]
    df["source_file"] = "test"
    ws = new_workspace()
    return ws, categorize(df, ws["rules"], ws["overrides"], ws["categories"])


def test_budget_versions_carry_forward():
    budgets = {"2026-09": {"Groceries": 400}, "2026-11": {"Groceries": 450}}
    assert budget_for_month(budgets, "2026-08") == {"Groceries": 400}  # before first: use first
    assert budget_for_month(budgets, "2026-10") == {"Groceries": 400}
    assert budget_for_month(budgets, "2026-11") == {"Groceries": 450}
    assert budget_for_month(budgets, "2027-03") == {"Groceries": 450}
    assert budget_for_month({}, "2026-11") == {}


def test_saving_a_budget_does_not_rewrite_the_past():
    ws = new_workspace()
    save_budget(ws, "2026-09", {"Groceries": 400})
    save_budget(ws, "2026-11", {"Groceries": 450})
    assert budget_for_month(ws["budgets"], "2026-10")["Groceries"] == 400
    save_budget(ws, "2026-11", {"Groceries": 500}, apply_to="all")
    assert budget_for_month(ws["budgets"], "2026-10")["Groceries"] == 500


@pytest.mark.parametrize("spent, budget, status", [
    (50, 100, "On track"), (80, 100, "Near limit"), (100, 100, "On track"),
    (100.5, 100, "Over budget"), (20, 0, "No budget"),
])
def test_budget_status(spent, budget, status):
    assert budget_status(spent, budget) == status


def test_monthly_summary_maths():
    ws, df = make_txns([
        ("2026-10-05", "WHOLE FOODS", -100.00),
        ("2026-11-02", "WHOLE FOODS", -300.00),
        ("2026-11-03", "AMAZON.COM", -80.00),
        ("2026-11-04", "AMAZON.COM REFUND", 30.00),     # refund nets against Shopping
        ("2026-11-05", "TRANSFER TO SAVINGS", -500.00),  # not spending
        ("2026-11-25", "PAYROLL ACME", 2000.00),
        ("2026-11-26", "MYSTERY SHOP", -20.00),
    ])
    save_budget(ws, "2026-11", {"Groceries": 250, "Shopping": 100})
    s = monthly_summary(df, "2026-11", ws["budgets"], ws["categories"])
    rows = s.table.set_index("category")

    assert rows.loc["Groceries", "spent"] == 300
    assert rows.loc["Groceries", "status"] == "Over budget"
    assert rows.loc["Groceries", "prev_spent"] == 100 and rows.loc["Groceries", "change"] == 200
    assert rows.loc["Shopping", "spent"] == 50 and rows.loc["Shopping", "status"] == "On track"
    assert rows.loc["Uncategorized", "status"] == "No budget"
    assert s.table.iloc[0]["category"] == "Groceries"          # over-budget rows come first
    assert s.table.iloc[-1]["category"] == "Uncategorized"     # uncategorized always last

    assert s.spent == 370 and s.budget == 350 and s.income == 2000
    assert s.net == 1630 and s.savings_rate == pytest.approx(0.815)
    assert s.prev_spent == 100 and s.uncategorized_count == 1


def test_trend_and_suggestions():
    ws, df = make_txns([
        ("2026-09-02", "WHOLE FOODS", -300.00),
        ("2026-10-02", "WHOLE FOODS", -400.00),
        ("2026-11-02", "WHOLE FOODS", -437.00),
    ])
    trend = monthly_trend(df, {"2026-09": {"Groceries": 400}}, ws["categories"])
    assert trend["spent"].tolist() == [300, 400, 437]
    assert trend["budget"].tolist() == [400, 400, 400]
    assert suggest_budgets(df, ws["categories"], "2026-11") == {"Groceries": 380}
    assert suggest_budgets(df, ws["categories"], "2026-11", window=1) == {"Groceries": 440}


def test_round_nice():
    assert round_nice(437) == 440
    assert round_nice(45.3) == 46
    assert round_nice(1_234_567) == 1_300_000
    assert round_nice(0) == 0


def test_sample_data_tells_a_story(sample):
    ws, df = sample
    s = monthly_summary(df, "2026-11", ws["budgets"], ws["categories"])
    statuses = s.table.set_index("category")["status"]
    assert statuses["Shopping"] == "Over budget"
    assert statuses["Rent & Housing"] == "On track"
    assert s.uncategorized_count > 0       # some merchants are left for the user to teach
