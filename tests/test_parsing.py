import pandas as pd
import pytest

from conftest import FIXTURES, load_fixture
from spendulum.parsing import (guess_day_first, guess_decimal, merge_dedupe, parse_amount,
                               parse_dates, read_raw)


@pytest.mark.parametrize("text, decimal, expected", [
    ("1,234.56", ".", 1234.56),
    ("1.234,56", ",", 1234.56),
    ("(45.00)", ".", -45.00),
    ("-45", ".", -45.0),
    ("45.00-", ".", -45.0),
    ("45.00 DR", ".", -45.0),
    ("1,250.00 CR", ".", 1250.0),
    ("$12.50", ".", 12.5),
    ("-$12.50", ".", -12.5),
    ("Rp 50.000", ",", 50000.0),
    ("150.000,00 DB", ",", -150000.0),
    ("", ".", None),
    ("n/a", ".", None),
])
def test_parse_amount(text, decimal, expected):
    assert parse_amount(text, decimal) == expected


def test_guess_decimal():
    assert guess_decimal(["1,234.56", "-12.30"]) == "."
    assert guess_decimal(["1.234,56", "-12,30"]) == ","
    assert guess_decimal(["50.000", "1.250.000"]) == ","   # dots as thousands, no decimals
    assert guess_decimal(["1,000", "25"]) == "."


def test_guess_day_first():
    assert guess_day_first(["05/11/2026", "13/11/2026"]) is True
    assert guess_day_first(["11/05/2026", "11/28/2026"]) is False
    assert guess_day_first(["2026-11-05"]) is True  # not dd/mm: falls back to default


def test_parse_dates_iso_is_never_flipped():
    parsed = parse_dates(pd.Series(["2026-11-02", "2026-01-12"]), day_first=True)
    assert list(parsed.dt.strftime("%Y-%m-%d")) == ["2026-11-02", "2026-01-12"]


def test_european_semicolon_format():
    df, mapping, skipped, info = load_fixture("european_semicolon.csv")
    assert info["delimiter"] == ";"
    assert mapping["decimal"] == "," and mapping["day_first"] is True
    assert mapping["amount"] == "Amount (EUR)"
    assert len(df) == 4 and skipped == 0
    assert df["amount"].tolist() == [-45.30, 2850.00, -10.99, -1100.00]
    assert df["date"].iloc[0] == pd.Timestamp("2026-11-03")


def test_debit_credit_with_preamble_lines():
    df, mapping, skipped, info = load_fixture("debit_credit_preamble.csv")
    assert info["header_row"] == 3                       # blank line is dropped
    assert mapping["amount_mode"] == "debit_credit"
    assert (mapping["debit"], mapping["credit"]) == ("Withdrawals", "Deposits")
    assert mapping["day_first"] is False                 # US dates (11/15/2026)
    assert len(df) == 4 and skipped == 1                 # "Closing balance" row skipped
    assert df.set_index("description")["amount"].to_dict() == {
        "STARBUCKS STORE 1234": -5.75, "PAYROLL ACME CORP": 3200.00,
        "WHOLE FOODS MARKET": -1120.40, "NETFLIX.COM": -15.49}


def test_dr_cr_suffix_and_dot_thousands():
    df, mapping, _, _ = load_fixture("drcr_suffix.csv")
    assert mapping["date"] == "Tanggal" and mapping["description"] == ["Keterangan"]
    assert mapping["amount"] == "Mutasi" and mapping["decimal"] == ","
    assert df["amount"].tolist() == [-150000.0, 8500000.0, -45500.0]


def test_direction_column_and_iso_dates():
    df, mapping, _, _ = load_fixture("type_column_iso.csv")
    assert mapping["direction"] == "Type"
    assert df["amount"].tolist() == [-4.5, -4.5, 1000.0, -20.0]
    assert df["date"].min() == pd.Timestamp("2026-11-02")


def test_identical_rows_in_one_file_are_both_kept():
    df, *_ = load_fixture("type_column_iso.csv")
    coffees = df[df["description"] == "JOES COFFEE BAR"]
    assert len(coffees) == 2 and coffees["id"].nunique() == 2


def test_reimporting_the_same_file_adds_nothing():
    df, *_ = load_fixture("debit_credit_preamble.csv")
    merged, added, skipped = merge_dedupe(df.iloc[:0], df)
    assert (added, skipped) == (4, 0)
    merged2, added2, skipped2 = merge_dedupe(merged, df)
    assert (added2, skipped2) == (0, 4) and len(merged2) == 4


def test_header_row_can_be_overridden():
    data = (FIXTURES / "debit_credit_preamble.csv").read_bytes()
    raw, info = read_raw(data, header_row=0)
    assert info["header_row"] == 0
    assert raw.columns[0] == "Account Statement"
