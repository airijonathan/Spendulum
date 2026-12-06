"""Shared UI helpers: session state, saving, formatting and small widgets.

Streamlit re-runs the page script on every click. Anything that must survive
between runs lives in st.session_state:

    ws         the workspace dict (settings, categories, budgets, rules ...)
    raw_txns   imported transactions (facts only: date, description, amount)
    txns       the same transactions with categories applied (recomputed by refresh())
"""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from spendulum import storage
from spendulum.budget import available_months
from spendulum.categorize import categorize
from spendulum.defaults import UNCATEGORIZED
from spendulum.formatting import money, month_label
from spendulum.parsing import (empty_transactions, guess_mapping, header_signature,
                               merge_dedupe, normalize, read_raw)
from spendulum.sample import SAMPLE_BUDGET_MONTH, SAMPLE_BUDGETS, SAMPLE_CSV_PATH
from spendulum.workspace import new_workspace

IMPORT_PAGE = "views/import_data.py"
TRANSACTIONS_PAGE = "views/transactions.py"
DASHBOARD_PAGE = "views/dashboard.py"


# ---- run mode ----------------------------------------------------------------

def _browser_url() -> str | None:
    try:
        return st.context.url
    except Exception:  # e.g. in tests, where there is no browser
        return None


def app_mode() -> str:
    """'local' or 'demo' for THIS visitor (see storage.choose_mode).

    Decided once per browser session: 'local' only when the browser is on the
    same computer as the app; everyone else gets 'demo' (nothing saved to disk).
    """
    if "mode" not in st.session_state:
        st.session_state.mode = storage.choose_mode(_browser_url(), os.environ.get("SPENDULUM_MODE"))
    return st.session_state.mode


# ---- state -------------------------------------------------------------------

def init_state() -> None:
    if "ws" in st.session_state:
        return
    ws, raw = new_workspace(), empty_transactions()
    if app_mode() == "local":
        try:
            loaded = storage.load_from_disk()
            if loaded:
                ws, raw = loaded
        except (ValueError, OSError) as exc:
            st.session_state.flash = ("warning", f"Couldn't read your saved data ({exc}). Starting fresh.")
    st.session_state.ws = ws
    st.session_state.raw_txns = raw
    refresh()


def ws() -> dict:
    return st.session_state.ws


def txns() -> pd.DataFrame:
    """Transactions with categories applied."""
    return st.session_state.txns


def raw_txns() -> pd.DataFrame:
    return st.session_state.raw_txns


def refresh() -> None:
    """Re-apply the rules to every transaction."""
    w = ws()
    st.session_state.txns = categorize(raw_txns(), w["rules"], w["overrides"], w["categories"])


def save() -> None:
    """Call after ANY change: re-categorizes, then autosaves (local mode only)."""
    refresh()
    if app_mode() == "local":
        try:
            storage.save_to_disk(ws(), raw_txns())
        except OSError as exc:
            st.toast(f"Couldn't save to disk: {exc}", icon=":material/error:")


def replace_all(new_ws: dict, new_raw: pd.DataFrame) -> None:
    st.session_state.ws = new_ws
    st.session_state.raw_txns = new_raw
    save()


def import_transactions(new: pd.DataFrame) -> tuple[int, int]:
    merged, added, skipped = merge_dedupe(raw_txns(), new)
    st.session_state.raw_txns = merged
    save()
    return added, skipped


def load_sample() -> tuple[int, int]:
    """Import the bundled sample statement through the normal pipeline."""
    raw, _ = read_raw(SAMPLE_CSV_PATH.read_bytes())
    mapping = guess_mapping(raw)
    df, _ = normalize(raw, mapping, SAMPLE_CSV_PATH.name)
    w = ws()
    if not w["budgets"]:
        w["budgets"][SAMPLE_BUDGET_MONTH] = dict(SAMPLE_BUDGETS)
    w["mappings"][header_signature(raw.columns)] = mapping
    return import_transactions(df)


def bump(name: str) -> None:
    """Change a widget's key so it starts fresh (used after saving an editor)."""
    st.session_state[name] = st.session_state.get(name, 0) + 1


def version(name: str) -> int:
    return st.session_state.get(name, 0)


# ---- formatting ----------------------------------------------------------------

def symbol() -> str:
    return ws()["settings"]["currency_symbol"]


def decimals() -> int:
    return int(ws()["settings"]["decimals"])


def fmt(amount: float, places: int | None = None) -> str:
    return money(amount, symbol(), decimals() if places is None else places)


def money_column_format() -> str:
    """printf-style format for st.column_config.NumberColumn, e.g. '$%,.2f'.
    For amounts that are never negative (budgets, spending)."""
    return f"{symbol().replace('%', '%%')}%,.{decimals()}f"


def signed_column_format() -> str:
    """For +/- amounts: '-17.78' (put the currency in the column label instead)."""
    return f"%,.{decimals()}f"


def all_category_options() -> list[str]:
    return [c["name"] for c in ws()["categories"]] + [UNCATEGORIZED]


# ---- small widgets ---------------------------------------------------------------

def flash(message: str, kind: str = "success") -> None:
    """Show a message on the next run (survives st.rerun())."""
    st.session_state.flash = (kind, message)


def show_flash() -> None:
    if "flash" in st.session_state:
        kind, message = st.session_state.pop("flash")
        icons = {"success": ":material/check_circle:", "warning": ":material/warning:",
                 "info": ":material/info:", "error": ":material/error:"}
        getattr(st, kind)(message, icon=icons.get(kind))


def month_picker(key: str) -> str | None:
    """Month selector shared by all pages (remembers your choice between pages)."""
    months = available_months(txns())
    if not months:
        return None
    options = months[::-1]  # newest first
    current = st.session_state.get("selected_month")
    if current not in months:
        current = months[-1]
    choice = st.selectbox("Month", options, index=options.index(current),
                          format_func=month_label, key=key)
    st.session_state.selected_month = choice
    return choice


def empty_state(message: str = "No transactions yet.") -> None:
    with st.container(border=True):
        st.markdown(f"#### {message}")
        st.markdown("Import a CSV statement from your bank, or explore Spendulum with three "
                    "months of realistic sample data.")
        c1, c2, _ = st.columns([1, 1, 2])
        if c1.button("Load sample data", type="primary", icon=":material/science:",
                     width="stretch"):
            added, _ = load_sample()
            flash(f"Loaded {added} sample transactions. Explore the dashboard, then try "
                  f"categorizing the few merchants Spendulum didn't recognise.")
            st.rerun()
        c2.page_link(IMPORT_PAGE, label="Import my statement", icon=":material/upload_file:")


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("### 💸 Spendulum")
        st.caption("Bank statements → budgets → monthly reports")
        months = available_months(txns())
        if months:
            span = month_label(months[0], short=True)
            if len(months) > 1:
                span += f" – {month_label(months[-1], short=True)}"
            st.caption(f"**{len(txns()):,}** transactions · {span}")
        if app_mode() == "demo":
            st.info("**Demo mode.** Your data stays in this browser session and is cleared when "
                    "you close the tab. Use *Settings → Your data* to download a backup.",
                    icon=":material/visibility:")
        else:
            st.caption(":material/save: Saved automatically on this computer.")
