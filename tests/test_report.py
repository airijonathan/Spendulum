import re

from spendulum import storage
from spendulum.budget import monthly_summary, top_merchants
from spendulum.insights import generate_insights
from spendulum.report_pdf import build_report
from spendulum.workspace import learn_merchant


def page_count(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?!s)", pdf))


def test_pdf_is_built(sample):
    ws, df = sample
    pdf = build_report("2026-11", df, ws, include_transactions=True)
    assert pdf.startswith(b"%PDF")
    assert page_count(pdf) >= 4


def test_pdf_without_transaction_list_is_shorter(sample):
    ws, df = sample
    full = build_report("2026-11", df, ws, include_transactions=True)
    short = build_report("2026-11", df, ws, include_transactions=False)
    assert page_count(short) < page_count(full)


def test_pdf_works_without_budgets_or_previous_month(sample):
    ws, df = sample
    ws["budgets"] = {}
    pdf = build_report("2026-09", df, ws, include_transactions=False)  # first month: no "previous"
    assert pdf.startswith(b"%PDF")


def test_pdf_handles_unicode_currency(sample):
    ws, df = sample
    ws["settings"]["currency_symbol"] = "₹"
    assert build_report("2026-11", df, ws, include_transactions=False).startswith(b"%PDF")


def test_insights_mention_over_budget_category(sample):
    ws, df = sample
    s = monthly_summary(df, "2026-11", ws["budgets"], ws["categories"])
    tips = generate_insights(s, top_merchants(df, "2026-11", ws["categories"], n=None))
    assert any("Shopping" in t and "over budget" in t for t in tips)


def test_backup_round_trip(sample):
    ws, df = sample
    learn_merchant(ws, "marias empanadas", "Eating Out")
    ws2, df2 = storage.loads(storage.dumps(ws, df))
    assert ws2["rules"] == ws["rules"] and ws2["budgets"] == ws["budgets"]
    cols = ["id", "date", "description", "amount", "source_file"]
    assert df2[cols].reset_index(drop=True).equals(df[cols].reset_index(drop=True).astype(df2[cols].dtypes))


def test_restore_rejects_other_files():
    import pytest
    with pytest.raises(ValueError):
        storage.loads(b'{"hello": "world"}')
    with pytest.raises(ValueError):
        storage.loads(b"not json at all")
