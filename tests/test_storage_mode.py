"""Where data is saved: only on your own computer, never on a shared server."""

import pytest
from streamlit.testing.v1 import AppTest

from conftest import ROOT
from spendulum import storage
from spendulum.storage import choose_mode


@pytest.mark.parametrize("url", [
    "http://localhost:8501",
    "http://localhost:8501/transactions",
    "http://127.0.0.1:8501",
    "http://[::1]:8501",
])
def test_your_own_computer_saves_to_disk(url):
    assert choose_mode(url) == "local"


@pytest.mark.parametrize("url", [
    "https://spendulum.streamlit.app",
    "https://my-budget-app.streamlit.app/dashboard",
    "http://192.168.1.20:8501",          # another device on your Wi-Fi
    "http://localhost.evil.example",     # look-alike host
    "",
    None,                                # unknown -> safe default
])
def test_everyone_else_gets_demo_mode(url):
    assert choose_mode(url) == "demo"


def test_demo_can_be_forced_but_saving_cannot():
    assert choose_mode("http://localhost:8501", "demo") == "demo"
    assert choose_mode("https://spendulum.streamlit.app", "local") == "demo"


def test_app_with_no_settings_writes_nothing_to_disk(monkeypatch, tmp_path):
    """Run the real app with no SPENDULUM_MODE at all: it must not create a save file."""
    monkeypatch.delenv("SPENDULUM_MODE", raising=False)
    save_path = tmp_path / "workspace.json"
    monkeypatch.setattr(storage, "LOCAL_SAVE_PATH", save_path)

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    [button] = [b for b in at.button if b.label == "Load sample data"]
    button.click()
    at.run()

    assert not at.exception
    assert at.session_state["mode"] == "demo"
    assert len(at.session_state["raw_txns"]) > 100
    assert not save_path.exists()
