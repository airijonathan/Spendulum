"""Settings: currency, categories, rules, and your data (backup / restore / reset)."""

from datetime import date

import pandas as pd
import streamlit as st

from spendulum import storage
from spendulum.categorize import default_keyword_pairs
from spendulum.defaults import CATEGORY_TYPES, UNCATEGORIZED
from spendulum.parsing import empty_transactions
from spendulum.workspace import new_workspace, remove_categories, rename_category
from views.common import (app_mode, bump, flash, raw_txns, replace_all, save, show_flash, version,
                          ws)

st.title("Settings")
show_flash()
w = ws()

general, cats, rules, data = st.tabs(["General", "Categories", "Rules", "Your data"])

# ---- General --------------------------------------------------------------------------
with general:
    with st.form("general"):
        c1, c2 = st.columns(2)
        symbol = c1.text_input("Currency symbol", value=w["settings"]["currency_symbol"], max_chars=5,
                               help="Shown before amounts, e.g. $, €, £, Rp, ₹, S$")
        dec = c2.selectbox("Decimal places", [2, 0], index=0 if w["settings"]["decimals"] == 2 else 1,
                           help="Use 0 for currencies without cents (e.g. IDR, JPY).")
        if st.form_submit_button("Save", type="primary"):
            w["settings"]["currency_symbol"] = symbol.strip() or "$"
            w["settings"]["decimals"] = int(dec)
            save()
            flash("Settings saved.")
            st.rerun()

# ---- Categories -------------------------------------------------------------------------
with cats:
    st.caption("**expense** categories count as spending and can have a budget. **income** is money "
               "coming in. **transfer** is moving your own money (to savings, paying off a card) and "
               "is left out of spending totals. Add a row to create a category; select rows and "
               "delete them to remove one.")
    original = pd.DataFrame(w["categories"])
    edited = st.data_editor(
        original, num_rows="dynamic", hide_index=True, key=f"cat_editor_{version('cat_editor')}",
        column_config={
            "name": st.column_config.TextColumn("Category", required=True, max_chars=40),
            "type": st.column_config.SelectboxColumn("Type", options=CATEGORY_TYPES, required=True,
                                                     default="expense"),
        })
    if st.button("Save categories", type="primary"):
        edited = edited.dropna(subset=["name"]).copy()
        edited["name"] = edited["name"].astype(str).str.strip()
        edited["type"] = edited["type"].fillna("expense")
        names = edited["name"].tolist()
        if any(not n for n in names):
            st.error("Category names can't be empty.")
        elif len(set(names)) != len(names):
            st.error("Each category needs a unique name.")
        elif UNCATEGORIZED in names:
            st.error(f'"{UNCATEGORIZED}" is reserved for transactions that have no category yet.')
        else:
            # Rows that kept their index but changed name were renamed: update references.
            for idx in edited.index.intersection(original.index):
                old, new = original.at[idx, "name"], edited.at[idx, "name"]
                if old != new:
                    rename_category(w, old, new)
            deleted = set(original.loc[original.index.difference(edited.index), "name"])
            remove_categories(w, deleted)
            w["categories"] = edited[["name", "type"]].to_dict(orient="records")
            bump("cat_editor")
            save()
            flash("Categories saved.")
            st.rerun()

# ---- Rules ----------------------------------------------------------------------------------
with rules:
    options = [c["name"] for c in w["categories"]]

    st.subheader("Learned merchants")
    st.caption("Created when you change a transaction's category with *Remember for this merchant* "
               "on. These win over keyword rules.")
    merchants = pd.DataFrame(sorted(w["rules"]["merchant"].items()), columns=["merchant", "category"])
    m_edit = st.data_editor(
        merchants, num_rows="dynamic", hide_index=True, key=f"merchant_rules_{version('rules')}",
        column_config={
            "merchant": st.column_config.TextColumn("Merchant", required=True),
            "category": st.column_config.SelectboxColumn("Category", options=options, required=True),
        })

    st.subheader("Your keyword rules")
    st.caption("If a description contains this word or phrase (as a whole word, ignoring case and "
               "punctuation), use this category. These win over the built-in keywords.")
    keywords = pd.DataFrame(w["rules"]["keyword"], columns=["keyword", "category"])
    k_edit = st.data_editor(
        keywords, num_rows="dynamic", hide_index=True, key=f"keyword_rules_{version('rules')}",
        column_config={
            "keyword": st.column_config.TextColumn("Keyword", required=True),
            "category": st.column_config.SelectboxColumn("Category", options=options, required=True),
        })

    c1, c2 = st.columns([1, 3])
    if c1.button("Save rules", type="primary"):
        m_edit = m_edit.dropna()
        k_edit = k_edit.dropna()
        w["rules"]["merchant"] = {str(m).strip().lower(): c for m, c in
                                  zip(m_edit["merchant"], m_edit["category"]) if str(m).strip()}
        w["rules"]["keyword"] = [{"keyword": str(k).strip(), "category": c} for k, c in
                                 zip(k_edit["keyword"], k_edit["category"]) if str(k).strip()]
        bump("rules")
        save()
        flash("Rules saved and every transaction re-categorized.")
        st.rerun()

    n_overrides = len(w["overrides"])
    st.subheader("One-off changes")
    st.caption(f"{n_overrides} transaction{'s' if n_overrides != 1 else ''} changed individually "
               "(with *Remember for this merchant* off).")
    if st.button("Clear one-off changes", disabled=n_overrides == 0):
        w["overrides"] = {}
        save()
        flash("One-off changes cleared.")
        st.rerun()

    with st.expander("Built-in keyword rules"):
        st.caption("Used when none of your own rules match. Longer phrases are checked first, so "
                   '"uber eats" (Eating Out) wins over "uber" (Transport).')
        builtin = pd.DataFrame(default_keyword_pairs(), columns=["keyword", "category"])
        grouped = builtin.groupby("category", sort=False)["keyword"].apply(", ".join).reset_index()
        st.dataframe(grouped, hide_index=True,
                     column_config={"category": "Category",
                                    "keyword": st.column_config.TextColumn("Keywords", width="large")})

# ---- Your data -------------------------------------------------------------------------------
with data:
    if app_mode() == "demo":
        st.info("**Demo mode:** nothing is saved on the server. Download a backup to keep your work "
                "and restore it next time.", icon=":material/visibility:")
    else:
        st.caption(f"Your data is saved automatically to `{storage.LOCAL_SAVE_PATH}`.")

    st.subheader("Backup")
    st.download_button("Download backup (.json)", icon=":material/download:",
                       data=storage.dumps(w, raw_txns()),
                       file_name=f"spendulum-backup-{date.today():%Y-%m-%d}.json",
                       mime="application/json",
                       help="Transactions, budgets, categories, rules and saved bank formats.")

    st.subheader("Restore")
    backup = st.file_uploader("Spendulum backup file", type=["json"], key=f"restore_{version('restore')}")
    if backup is not None and st.button("Restore from this backup", type="primary"):
        try:
            new_ws, new_raw = storage.loads(backup.getvalue())
        except ValueError as exc:
            st.error(str(exc))
        else:
            replace_all(new_ws, new_raw)
            bump("restore")
            flash(f"Restored {len(new_raw):,} transactions and your settings.")
            st.rerun()

    st.subheader("Start over")
    confirm = st.checkbox("I understand this can't be undone (download a backup first)")
    c1, c2, _ = st.columns([1, 1, 2])
    if c1.button("Delete all transactions", disabled=not confirm,
                 help="Keeps your categories, budgets and rules."):
        w["overrides"] = {}
        replace_all(w, empty_transactions())
        flash("All transactions deleted. Your settings, budgets and rules were kept.", "info")
        st.rerun()
    if c2.button("Reset everything", disabled=not confirm):
        replace_all(new_workspace(), empty_transactions())
        st.session_state.pop("selected_month", None)
        flash("Spendulum has been reset.", "info")
        st.rerun()
