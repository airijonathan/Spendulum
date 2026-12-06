"""Transactions: review categories and teach Spendulum by fixing them."""

import streamlit as st

from spendulum.budget import available_months
from spendulum.defaults import UNCATEGORIZED
from spendulum.formatting import month_label
from spendulum.workspace import learn_merchant, set_override
from views.common import (all_category_options, bump, empty_state, flash, fmt,
                          signed_column_format, symbol, save, show_flash, txns, version, ws)

st.title("Transactions")
show_flash()

df = txns()
if df.empty:
    empty_state()
    st.stop()

w = ws()

# ---- filters ---------------------------------------------------------------------
months = available_months(df)[::-1]
remembered = st.session_state.get("selected_month")
f1, f2, f3, f4 = st.columns([1, 1, 1.4, 1], vertical_alignment="bottom")
month = f1.selectbox("Month", ["all"] + months,
                     index=1 + months.index(remembered) if remembered in months else 0,
                     format_func=lambda m: "All months" if m == "all" else month_label(m))
category = f2.selectbox("Category", ["all"] + all_category_options(),
                        format_func=lambda c: "All categories" if c == "all" else c)
search = f3.text_input("Search descriptions", placeholder="e.g. amazon")
only_uncat = f4.toggle("Only uncategorized", value=False)
if month != "all":
    st.session_state.selected_month = month

view = df
if month != "all":
    view = view[view["date"].dt.strftime("%Y-%m") == month]
if only_uncat:
    view = view[view["category"] == UNCATEGORIZED]
elif category != "all":
    view = view[view["category"] == category]
if search.strip():
    view = view[view["description"].str.contains(search.strip(), case=False, regex=False)]
view = view.sort_values("date", ascending=False).reset_index(drop=True)

# ---- summary --------------------------------------------------------------------------
uncategorized_total = int((df["category"] == UNCATEGORIZED).sum())
m1, m2, m3, m4 = st.columns(4)
m1.metric("Shown", f"{len(view):,}")
m2.metric("Money in", fmt(view.loc[view["amount"] > 0, "amount"].sum()))
m3.metric("Money out", fmt(-view.loc[view["amount"] < 0, "amount"].sum()))
m4.metric("Uncategorized (all months)", f"{uncategorized_total:,}")

if uncategorized_total:
    st.info("Choose a category in the **Category** column. With *Remember for this merchant* on, "
            "Spendulum applies it to every past and future transaction from the same merchant.",
            icon=":material/school:")

remember = st.toggle("Remember for this merchant", value=True,
                     help="On: saves a rule for the merchant, so all its transactions update. "
                          "Off: changes only this one transaction.")

# ---- editable table ---------------------------------------------------------------------
table = view[["date", "description", "amount", "category", "matched_by"]]
edited = st.data_editor(
    table,
    key=f"txn_editor_{version('txn_editor')}",
    hide_index=True,
    height=min(640, 38 * (len(table) + 1) + 3),
    disabled=["date", "description", "amount", "matched_by"],
    column_config={
        "date": st.column_config.DateColumn("Date", format="DD MMM YYYY", width="small"),
        "description": st.column_config.TextColumn("Description", width="large"),
        "amount": st.column_config.NumberColumn(f"Amount ({symbol()})", format=signed_column_format(), width="small"),
        "category": st.column_config.SelectboxColumn("Category", options=all_category_options(),
                                                     required=True, width="medium"),
        "matched_by": st.column_config.TextColumn("Why this category", width="medium"),
    },
)

changed = edited.index[edited["category"] != table["category"]]
if len(changed):
    messages = []
    for i in changed:
        row = view.loc[i]
        new_category = edited.at[i, "category"]
        if remember:
            same = df[df["merchant_key"] == row["merchant_key"]]
            if new_category == UNCATEGORIZED:
                w["rules"]["merchant"].pop(row["merchant_key"], None)
            else:
                learn_merchant(w, row["merchant_key"], new_category, same["id"].tolist())
            others = len(same) - 1
            messages.append(f'"{row["merchant_key"]}" → {new_category}'
                            + (f" (also updated {others} other transaction{'s' if others != 1 else ''})"
                               if others else ""))
        else:
            if new_category == UNCATEGORIZED:
                w["overrides"].pop(row["id"], None)
            else:
                set_override(w, row["id"], new_category)
            messages.append(f'"{row["description"]}" → {new_category} (this transaction only)')
    save()
    bump("txn_editor")
    flash("Saved: " + "; ".join(messages))
    st.rerun()

st.download_button("Download these rows as CSV", icon=":material/download:",
                   data=view[["date", "description", "amount", "category"]]
                   .assign(date=view["date"].dt.strftime("%Y-%m-%d"))
                   .to_csv(index=False).encode("utf-8"),
                   file_name="spendulum-transactions.csv", mime="text/csv")
