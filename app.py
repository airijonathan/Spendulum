"""Spendulum: turn bank-statement CSVs into a budget dashboard and monthly PDF report.

Run with:   streamlit run app.py
"""

import streamlit as st

from views.common import init_state, render_sidebar

st.set_page_config(page_title="Spendulum", page_icon="💸", layout="wide")
init_state()

pages = {
    "Overview": [
        st.Page("views/dashboard.py", title="Dashboard", icon=":material/space_dashboard:", default=True),
        st.Page("views/transactions.py", title="Transactions", icon=":material/receipt_long:"),
        st.Page("views/report.py", title="Monthly report", icon=":material/picture_as_pdf:"),
    ],
    "Manage": [
        st.Page("views/import_data.py", title="Import statements", icon=":material/upload_file:"),
        st.Page("views/settings.py", title="Settings", icon=":material/settings:"),
    ],
}

page = st.navigation(pages)
render_sidebar()
page.run()
