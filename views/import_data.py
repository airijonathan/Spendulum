"""Import: upload bank CSVs, check the detected columns, preview, import."""

import hashlib

import streamlit as st

from spendulum.categorize import categorize
from spendulum.defaults import UNCATEGORIZED
from spendulum.parsing import guess_mapping, header_signature, normalize, read_raw
from views.common import (TRANSACTIONS_PAGE, flash, fmt, import_transactions, load_sample,
                          signed_column_format, symbol, raw_txns, show_flash, ws)

st.title("Import bank statements")
st.caption("Download your statement as a **CSV** file from your bank's website or app, then upload "
           "it here. Spendulum works out which columns hold the date, description and amount. "
           "Check the preview, then import. Importing the same file twice won't create duplicates.")
show_flash()

with st.container(border=True):
    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    c1.markdown("**No bank file handy?** Load three months of realistic sample data to try every feature.")
    if c2.button("Load sample data", icon=":material/science:", width="stretch"):
        added, skipped = load_sample()
        flash(f"Loaded {added} sample transactions"
              + (f" ({skipped} were already imported)" if skipped else "") + ".")
        st.rerun()

files = st.file_uploader("Bank statement CSV files", type=["csv", "txt"], accept_multiple_files=True)


def pick(options: list, value, fallback: int = 0) -> int:
    """Index of value in options, for a selectbox default."""
    return options.index(value) if value in options else fallback


def import_one(uploaded) -> None:
    data = uploaded.getvalue()
    file_key = hashlib.md5(data).hexdigest()[:10]
    w = ws()

    with st.container(border=True):
        st.subheader(uploaded.name)
        try:
            raw, info = read_raw(data)
        except ValueError as exc:
            st.error(f"Couldn't read this file: {exc}")
            return

        header_row = st.number_input(
            "Header row (lines to skip before the column names)", min_value=0,
            max_value=max(info["total_rows"] - 1, 0), value=info["header_row"], step=1,
            key=f"header_{file_key}",
            help="Spendulum detected this automatically. Change it if the column names look wrong "
                 "in the preview below.")
        if header_row != info["header_row"]:
            raw, info = read_raw(data, header_row=int(header_row))

        signature = header_signature(raw.columns)
        saved = w["mappings"].get(signature)
        guess = {**guess_mapping(raw), **(saved or {})}
        if saved:
            st.success("Recognised this bank format: using the column mapping you saved last time.",
                       icon=":material/check_circle:")

        with st.expander("Raw file preview"):
            st.dataframe(raw.head(10), hide_index=True)

        cols = list(raw.columns)
        k = f"{file_key}_{hashlib.md5(signature.encode()).hexdigest()[:6]}"  # new widgets if columns change

        st.markdown("**Which column is which?**")
        c1, c2 = st.columns(2)
        date_col = c1.selectbox("Date column", cols, index=pick(cols, guess["date"]), key=f"date_{k}")
        desc_cols = c2.multiselect("Description column(s)", cols,
                                   default=[c for c in guess["description"] if c in cols],
                                   key=f"desc_{k}",
                                   help="Pick more than one if your bank splits the description "
                                        "across columns; they'll be joined together.")

        modes = ["single", "debit_credit"]
        mode = st.radio("How does this file show amounts?", modes, horizontal=True,
                        index=pick(modes, guess["amount_mode"]), key=f"mode_{k}",
                        format_func={"single": "One amount column (+ / −)",
                                     "debit_credit": "Separate money-out and money-in columns"}.get)
        c1, c2 = st.columns(2)
        amount_col = debit_col = credit_col = direction_col = None
        expenses_positive = False
        if mode == "single":
            amount_col = c1.selectbox("Amount column", cols, index=pick(cols, guess["amount"]),
                                      key=f"amount_{k}")
            dir_options = ["(none)"] + cols
            direction = c2.selectbox(
                "Debit/credit indicator column (optional)", dir_options,
                index=pick(dir_options, guess.get("direction") or "(none)"), key=f"dir_{k}",
                help="Only if your bank has a separate column saying DR/CR or Debit/Credit.")
            direction_col = None if direction == "(none)" else direction
            expenses_positive = st.checkbox(
                "Spending is shown as positive numbers (flip the signs)",
                value=bool(guess.get("expenses_positive")), key=f"flip_{k}",
                help="Tick this if purchases appear as positive amounts and payments/income as "
                     "negative. This is common in credit-card exports.")
        else:
            debit_col = c1.selectbox("Money out (debit) column", cols,
                                     index=pick(cols, guess["debit"]), key=f"debit_{k}")
            credit_col = c2.selectbox("Money in (credit) column", cols,
                                      index=pick(cols, guess["credit"], min(1, len(cols) - 1)),
                                      key=f"credit_{k}")

        c1, c2 = st.columns(2)
        day_first = c1.radio("Date format", [True, False], horizontal=True,
                             index=0 if guess["day_first"] else 1, key=f"dayfirst_{k}",
                             format_func=lambda v: "Day first (31/12/2026)" if v else "Month first (12/31/2026)")
        decimal = c2.radio("Number format", [".", ","], horizontal=True,
                           index=pick([".", ","], guess["decimal"]), key=f"decimal_{k}",
                           format_func=lambda v: "1,234.56" if v == "." else "1.234,56")

        mapping = {
            "date": date_col, "description": desc_cols, "amount_mode": mode,
            "amount": amount_col, "debit": debit_col, "credit": credit_col,
            "direction": direction_col, "expenses_positive": expenses_positive,
            "day_first": day_first, "decimal": decimal,
        }
        try:
            preview, skipped = normalize(raw, mapping, uploaded.name)
        except ValueError as exc:
            st.warning(str(exc), icon=":material/warning:")
            return
        if preview.empty:
            st.warning("No transactions found with these settings. Check the columns above.",
                       icon=":material/warning:")
            return

        categorized = categorize(preview, w["rules"], w["overrides"], w["categories"])
        already = int(preview["id"].isin(set(raw_txns()["id"])).sum())

        st.markdown("**Preview**")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Transactions", f"{len(preview):,}")
        m2.metric("Money in", fmt(preview.loc[preview["amount"] > 0, "amount"].sum()))
        m3.metric("Money out", fmt(-preview.loc[preview["amount"] < 0, "amount"].sum()))
        first, last = preview["date"].min(), preview["date"].max()
        m4.metric("Dates", f"{first:%b %Y}" if f"{first:%Y-%m}" == f"{last:%Y-%m}"
                  else f"{first:%b %Y} – {last:%b %Y}", help=f"{first:%d %b %Y} to {last:%d %b %Y}")
        st.dataframe(
            categorized[["date", "description", "amount", "category"]].head(15), hide_index=True,
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
                "description": "Description",
                "amount": st.column_config.NumberColumn(f"Amount ({symbol()})", format=signed_column_format()),
                "category": "Category (auto)",
            })
        notes = []
        if len(preview) > 15:
            notes.append(f"Showing the first 15 of {len(preview):,}.")
        if skipped:
            notes.append(f"{skipped} row{'s' if skipped != 1 else ''} skipped (no date or amount, "
                         f"e.g. opening/closing balance lines).")
        if notes:
            st.caption(" ".join(notes))
        st.caption("Check the signs: **spending should be negative** and income positive. If it's "
                   "the other way round, tick *flip the signs* above.")

        new_count = len(preview) - already
        if new_count == 0:
            st.info("Everything in this file has already been imported.", icon=":material/done_all:")
            return
        label = f"Import {new_count:,} transaction{'s' if new_count != 1 else ''}"
        if st.button(label, type="primary", icon=":material/download_done:", key=f"import_{k}"):
            w["mappings"][signature] = mapping  # remember this bank's format
            added, dupes = import_transactions(preview)
            needs = int((categorized["category"] == UNCATEGORIZED).sum())
            msg = f"Imported {added:,} transactions from {uploaded.name}"
            if dupes:
                msg += f", skipped {dupes} already imported"
            msg += "."
            if needs:
                msg += f" {needs} need a category: open the Transactions page to teach Spendulum."
            flash(msg)
            st.rerun()


for f in files or []:
    import_one(f)

if not raw_txns().empty:
    st.page_link(TRANSACTIONS_PAGE, label="Review your transactions", icon=":material/arrow_forward:")
