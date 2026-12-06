"""Monthly report: preview the month, then download it as a PDF."""

import streamlit as st

from spendulum import storage
from spendulum.budget import monthly_summary, top_merchants
from spendulum.categorize import categorize
from spendulum.formatting import month_label, percent
from spendulum.insights import generate_insights
from spendulum.report_pdf import build_report
from views.common import (empty_state, fmt, month_picker, raw_txns, show_flash, symbol, decimals,
                          txns, ws)

st.title("Monthly report")
show_flash()

if txns().empty:
    empty_state()
    st.stop()


@st.cache_data(max_entries=12, show_spinner="Building your PDF…")
def make_pdf(month: str, include_transactions: bool, snapshot: bytes) -> bytes:
    """Cached on the exact data: the PDF is rebuilt only when something changes."""
    w, raw = storage.loads(snapshot)
    df = categorize(raw, w["rules"], w["overrides"], w["categories"])
    return build_report(month, df, w, include_transactions=include_transactions)


w = ws()
c1, c2 = st.columns([1, 3])
with c1:
    month = month_picker(key="report_month")

s = monthly_summary(txns(), month, w["budgets"], w["categories"])
tips = generate_insights(s, top_merchants(txns(), month, w["categories"], n=None), symbol(), decimals())

with st.container(border=True):
    st.markdown(f"### {month_label(month)}")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Income", fmt(s.income))
    k2.metric("Spent", fmt(s.spent))
    k3.metric("Budget used", percent(s.pct_used) if s.pct_used is not None else "–")
    k4.metric("Savings rate", percent(s.savings_rate))
    if tips:
        st.markdown("\n".join(f"- {t}" for t in tips))

    st.markdown("**The PDF includes:** headline numbers, key insights, budget vs actual for every "
                "category, a spending breakdown chart, spending vs budget over recent months, "
                "the change vs last month, top merchants and largest expenses.")
    include = st.checkbox("Also include every transaction in the month (appendix)", value=True)

    pdf = make_pdf(month, include, storage.dumps(w, raw_txns()))
    st.download_button(f"Download {month_label(month)} report (PDF)", data=pdf,
                       file_name=f"spendulum-report-{month}.pdf", mime="application/pdf",
                       type="primary", icon=":material/download:")

if s.uncategorized_count:
    st.caption(f":material/info: {s.uncategorized_count} transactions this month are still "
               "uncategorized. Categorize them first for a more accurate report.")
