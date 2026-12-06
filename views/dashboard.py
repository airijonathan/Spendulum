"""Budget dashboard: how this month's spending compares with your budget."""

import pandas as pd
import streamlit as st

from spendulum import charts
from spendulum.budget import (budget_for_month, monthly_summary, monthly_trend, spending_by_category,
                              suggest_budgets, top_merchants)
from spendulum.formatting import month_label, percent, signed_money
from spendulum.insights import generate_insights
from spendulum.workspace import category_names, save_budget
from views.common import (TRANSACTIONS_PAGE, bump, decimals, empty_state, flash, fmt,
                          money_column_format, month_picker, save, show_flash, symbol, txns,
                          version, ws)

st.title("Budget dashboard")
show_flash()

if txns().empty:
    empty_state()
    st.stop()

w = ws()
top_left, _ = st.columns([1, 3])
with top_left:
    month = month_picker(key="dashboard_month")

s = monthly_summary(txns(), month, w["budgets"], w["categories"])
short_prev = month_label(s.prev_month, short=True)

# ---- headline numbers --------------------------------------------------------
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Spent", fmt(s.spent),
          delta=(f"{signed_money(s.spent - s.prev_spent, symbol(), 0)} vs {short_prev}"
                 if s.prev_spent is not None else None),
          delta_color="inverse", border=True,
          help="Spending in expense categories, net of refunds. Transfers and income are excluded.")
k2.metric("Budget", fmt(s.budget) if s.budget else "Not set",
          delta=f"{percent(s.pct_used)} used" if s.pct_used is not None else None,
          delta_color="off", delta_arrow="off", border=True)
k3.metric("Left to spend" if s.remaining >= 0 else "Over budget by",
          fmt(abs(s.remaining)) if s.budget else "–", border=True)
k4.metric("Income", fmt(s.income), border=True)
k5.metric("Savings rate", percent(s.savings_rate),
          delta=f"{fmt(s.net, 0)} {'saved' if s.net >= 0 else 'overspent'}" if s.income else None,
          delta_color="normal" if s.net >= 0 else "inverse", border=True,
          help="(Income − spending) ÷ income.")

# ---- alerts --------------------------------------------------------------------
over = s.table[s.table["status"] == "Over budget"] if not s.table.empty else pd.DataFrame()
if not over.empty:
    items = ", ".join(f"**{r.category}** ({fmt(-r.remaining)} over)" for r in over.itertuples())
    st.warning(f"Over budget: {items}", icon=":material/warning:")
if s.uncategorized_count:
    c1, c2 = st.columns([4, 1], vertical_alignment="center")
    c1.info(f"{s.uncategorized_count} transaction{'s' if s.uncategorized_count != 1 else ''} in "
            f"{month_label(month)} {'need' if s.uncategorized_count != 1 else 'needs'} a category.",
            icon=":material/help:")
    c2.page_link(TRANSACTIONS_PAGE, label="Categorize now", icon=":material/arrow_forward:")
if not w["budgets"]:
    st.info("You haven't set any budgets yet. Open **Edit budgets** below. Tip: *Fill in from my "
            "3-month average* gives you a realistic starting point.", icon=":material/lightbulb:")

# ---- budget vs actual + where the money went ------------------------------------
left, right = st.columns([7, 5], gap="large")
with left:
    st.subheader("Budget vs actual")
    if s.table.empty:
        st.caption("No spending in this month.")
    else:
        st.html(charts.meter_list_html(s.table, symbol(), decimals()))
        with st.expander("Show as table"):
            st.dataframe(
                s.table[["category", "budget", "spent", "remaining", "pct_used", "status"]],
                hide_index=True,
                column_config={
                    "category": "Category",
                    "budget": st.column_config.NumberColumn("Budget", format=money_column_format()),
                    "spent": st.column_config.NumberColumn("Spent", format=money_column_format()),
                    "remaining": st.column_config.NumberColumn("Left", format=money_column_format()),
                    "pct_used": st.column_config.NumberColumn("Used", format="percent"),
                    "status": "Status",
                })

with right:
    st.subheader("Where the money went")
    fig = charts.spending_by_category(s.table, symbol(), decimals())
    if fig:
        st.plotly_chart(fig, theme=None, config={"displayModeBar": False})
    else:
        st.caption("No spending in this month.")

    tips = generate_insights(s, top_merchants(txns(), month, w["categories"], n=None),
                             symbol(), decimals())
    if tips:
        with st.container(border=True):
            st.markdown("**Key insights**")
            st.markdown("\n".join(f"- {t}" for t in tips))

# ---- trend --------------------------------------------------------------------------
st.subheader("Spending vs budget by month")
trend_fig = charts.monthly_trend(monthly_trend(txns(), w["budgets"], w["categories"]),
                                 month, symbol(), decimals())
if trend_fig:
    st.plotly_chart(trend_fig, theme=None, config={"displayModeBar": False})

# ---- budget editor ------------------------------------------------------------------
with st.expander("Edit budgets", expanded=not w["budgets"], icon=":material/edit:"):
    st.caption(f"Budgets you save here apply to **{month_label(month)} and later months**. "
               "Earlier months keep their own budgets, so past reports don't change. "
               "Months before your first budget use that first budget.")
    expense = category_names(w, "expense")
    current = budget_for_month(w["budgets"], month)
    suggested = suggest_budgets(txns(), w["categories"], month)
    draft = st.session_state.get("budget_draft")
    base = draft if draft is not None else current
    spent_now = spending_by_category(txns(), month, w["categories"])

    editor_df = pd.DataFrame({
        "Category": expense,
        "Monthly budget": [float(base.get(c, 0.0)) for c in expense],
        f"Spent in {month_label(month, short=True)}": [float(spent_now.get(c, 0.0)) for c in expense],
        "3-month average": [float(suggested.get(c, 0.0)) for c in expense],
    })
    edited = st.data_editor(
        editor_df, hide_index=True, key=f"budget_editor_{version('budget_editor')}",
        disabled=[c for c in editor_df.columns if c != "Monthly budget"],
        column_config={
            "Monthly budget": st.column_config.NumberColumn(format=money_column_format(), min_value=0,
                                                            step=1.0, required=True),
            editor_df.columns[2]: st.column_config.NumberColumn(format=money_column_format()),
            "3-month average": st.column_config.NumberColumn(format=money_column_format()),
        })
    if draft is not None:
        st.caption(":material/info: Filled in from your average spending. Review, then save.")
    st.markdown(f"Total monthly budget: **{fmt(edited['Monthly budget'].fillna(0).sum())}**")

    c1, c2, c3 = st.columns([1, 1.4, 2], vertical_alignment="bottom")
    apply_to = c3.radio("Apply to", ["onward", "all"], horizontal=True,
                        format_func={"onward": f"{month_label(month, short=True)} onward",
                                     "all": "All months"}.get)
    if c1.button("Save budgets", type="primary", icon=":material/save:"):
        values = dict(zip(edited["Category"], edited["Monthly budget"].fillna(0)))
        save_budget(w, month, values, apply_to=apply_to)
        st.session_state.pop("budget_draft", None)
        bump("budget_editor")
        save()
        flash("Budgets saved.")
        st.rerun()
    if c2.button("Fill in from my 3-month average", icon=":material/auto_fix_high:",
                 disabled=not suggested):
        st.session_state.budget_draft = {c: suggested.get(c, 0.0) for c in expense}
        bump("budget_editor")
        st.rerun()
