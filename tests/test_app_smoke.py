"""Smoke tests: run the real Streamlit app headlessly and visit every page."""

import pytest
from streamlit.testing.v1 import AppTest

from conftest import ROOT

APP = str(ROOT / "app.py")
PAGES = ["views/dashboard.py", "views/transactions.py", "views/report.py",
         "views/import_data.py", "views/settings.py"]


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    # Demo mode never reads or writes user_data/, so tests can't touch your real data
    monkeypatch.setenv("SPENDULUM_MODE", "demo")


def start() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception
    return at


def click(at: AppTest, label: str) -> None:
    [button] = [b for b in at.button if b.label == label]
    button.click()
    at.run()
    assert not at.exception


def test_empty_app_offers_sample_data():
    at = start()
    assert any(b.label == "Load sample data" for b in at.button)


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_empty(page):
    at = start()
    at.switch_page(page)
    at.run()
    assert not at.exception


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_with_sample_data(page):
    at = start()
    click(at, "Load sample data")
    assert len(at.session_state["raw_txns"]) > 100
    at.switch_page(page)
    at.run()
    assert not at.exception


def test_dashboard_shows_over_budget_warning_and_saves_budgets():
    at = start()
    click(at, "Load sample data")
    assert any("Over budget" in w.value for w in at.warning)
    click(at, "Save budgets")
    assert any("Budgets saved" in s.value for s in at.success)
