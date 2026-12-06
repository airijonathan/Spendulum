import pandas as pd

from conftest import load_fixture
from spendulum.categorize import Categorizer, categorize, merchant_key
from spendulum.defaults import INCOME, UNCATEGORIZED
from spendulum.workspace import learn_merchant, new_workspace, remove_categories, set_override


def engine(ws):
    return Categorizer(ws["rules"], ws["overrides"], ws["categories"])


def test_merchant_key_strips_noise():
    assert merchant_key("POS 1234 STARBUCKS #567 SEATTLE") == "starbucks seattle"
    assert merchant_key("AMAZON.COM*MK1241") == "amazon"
    assert merchant_key("SQ *MARIAS EMPANADAS") == "marias empanadas"
    assert merchant_key("McDonald's 0042") == "mcdonalds"
    assert merchant_key("CITY POWER AND LIGHT ELECTRIC") == "city power light"


def test_longest_keyword_wins():
    ws = new_workspace()
    assert engine(ws).categorize("a", "UBER EATS *PENDING", -20)[0] == "Eating Out"
    assert engine(ws).categorize("b", "UBER *TRIP", -20)[0] == "Transport"


def test_whole_word_matching():
    ws = new_workspace()
    # "bar" is an Eating Out keyword but must not match inside "BARBER"
    assert engine(ws).categorize("a", "JOES BARBER SHOP", -20)[0] != "Eating Out"


def test_money_in_falls_back_to_income():
    ws = new_workspace()
    assert engine(ws).categorize("a", "SOMEONE PAID ME", 50)[0] == INCOME
    assert engine(ws).categorize("b", "MYSTERY SHOP 42", -20)[0] == UNCATEGORIZED


def test_income_keywords_ignore_money_out():
    ws = new_workspace()
    # "bonus" is an income keyword, but a payment OUT isn't income
    assert engine(ws).categorize("a", "BONUS ROUND ARCADE", -10)[0] != INCOME


def test_rule_precedence():
    ws = new_workspace()
    e = engine(ws)
    assert e.categorize("t1", "STARBUCKS 123", -5)[0] == "Eating Out"        # built-in keyword

    ws["rules"]["keyword"].append({"keyword": "starbucks", "category": "Other"})
    assert engine(ws).categorize("t1", "STARBUCKS 123", -5)[0] == "Other"    # your keyword beats built-in

    learn_merchant(ws, "starbucks", "Groceries")
    assert engine(ws).categorize("t1", "STARBUCKS 123", -5)[0] == "Groceries"  # learned beats keywords

    set_override(ws, "t1", "Shopping")
    assert engine(ws).categorize("t1", "STARBUCKS 123", -5)[0] == "Shopping"  # override beats all
    assert engine(ws).categorize("t2", "STARBUCKS 123", -5)[0] == "Groceries"  # ...but only for t1


def test_learning_applies_to_every_transaction_from_that_merchant():
    df, *_ = load_fixture("type_column_iso.csv")
    ws = new_workspace()
    before = categorize(df, ws["rules"], ws["overrides"], ws["categories"])
    assert (before["category"] == UNCATEGORIZED).sum() == 1

    learn_merchant(ws, merchant_key("MYSTERY SHOP 42"), "Shopping")
    after = categorize(df, ws["rules"], ws["overrides"], ws["categories"])
    assert (after["category"] == UNCATEGORIZED).sum() == 0
    assert "Learned merchant" in after.loc[after["description"] == "MYSTERY SHOP 42", "matched_by"].iloc[0]


def test_rules_pointing_to_deleted_categories_are_ignored():
    ws = new_workspace()
    learn_merchant(ws, "mystery shop", "Shopping")
    remove_categories(ws, {"Shopping"})
    assert "mystery shop" not in ws["rules"]["merchant"]
    assert engine(ws).categorize("a", "AMAZON.COM", -10)[0] == UNCATEGORIZED


def test_regional_formats_get_sensible_categories():
    df, *_ = load_fixture("drcr_suffix.csv")
    ws = new_workspace()
    cats = categorize(df, ws["rules"], ws["overrides"], ws["categories"])["category"].tolist()
    assert cats == ["Groceries", INCOME, "Transport"]


def test_categorize_empty_frame():
    empty = pd.DataFrame(columns=["id", "date", "description", "amount", "source_file"])
    ws = new_workspace()
    out = categorize(empty, ws["rules"], ws["overrides"], ws["categories"])
    assert {"category", "merchant_key", "matched_by"} <= set(out.columns)
