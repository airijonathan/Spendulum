# 💸 Spendulum

[![tests](https://github.com/airijonathan/Spendulum/actions/workflows/tests.yml/badge.svg)](https://github.com/airijonathan/Spendulum/actions/workflows/tests.yml)

**Turn bank-statement CSVs into a budget dashboard and a monthly PDF report.**

Spendulum reads the CSV export from any bank, sorts every transaction into a spending
category, compares spending with budgets you can change at any time, and produces a
downloadable monthly report. It's built entirely in Python with pandas and Streamlit.

**[▶ Try the live demo →](https://spendulum.streamlit.app/)**  (click *Load sample data*, no bank file needed)

![Budget dashboard](docs/screenshots/dashboard.png)

## Features

| | |
|---|---|
| **Works with any bank** | Detects the delimiter, the header row (even with account-info lines above it), the date format (day-first, month-first or ISO), the number format (`1,234.56` or `1.234,56`) and the amount layout (one signed column, separate debit/credit columns, or `DR`/`CR` markers). The column mapping is remembered per bank format. |
| **Automatic categorizing that learns** | About 300 built-in merchant keywords handle the common cases. When you correct a transaction, Spendulum remembers the merchant and applies the fix to all its past and future transactions. Each transaction shows *why* it got its category. |
| **Budget dashboard** | Budget vs actual for every category, colour-coded by status, plus where the money went, spending vs budget over time, savings rate, and plain-English insights. |
| **Budgets that change over time** | Budgets are versioned by month: changing November's budget never rewrites September's report. One click suggests budgets from your 3-month average. |
| **Monthly PDF report** | Headline numbers, insights, budget vs actual, charts, month-over-month changes, top merchants, largest expenses, and an optional appendix of every transaction. Generated in memory and downloaded straight from the app. |
| **No duplicates** | Importing overlapping statements skips transactions you already have. |
| **Private by design** | Nothing is sent to third parties. Data is saved to a file only when the app runs on your own computer. Visitors to a hosted copy get a private session that is never written to disk, so nobody (including the app's owner) can see their statements. |

![Monthly PDF report](docs/screenshots/report.png)

## Try it

```bash
git clone https://github.com/airijonathan/Spendulum.git
cd Spendulum
python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app.py
```

Then click **Load sample data** to explore three months of realistic transactions, or
upload your own bank CSV on the **Import statements** page.

## How it works

```
 CSV file ──► parsing.py ──► categorize.py ──► budget.py ──► dashboard / report_pdf.py
            (read, detect,   (rules engine:     (budget vs      (Plotly charts /
             normalize,       override ▸ learned  actual, trends,  fpdf2 + matplotlib
             dedupe)          ▸ keywords ▸ income) suggestions)    PDF)
```

- **`spendulum/`** holds the logic as pure Python + pandas, with no UI code, so all of it is unit-tested.
- **`views/`** holds the Streamlit pages, which only display data and collect input.
- Categories are never stored on transactions. They're recomputed from the rules, so a
  rule change instantly updates the whole history.

A deeper, module-by-module walkthrough is in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md).

## Project structure

```
app.py                 entry point: page navigation
views/                 Streamlit pages: dashboard, transactions, report, import, settings
spendulum/
  parsing.py           CSV reading, format detection, normalization, de-duplication
  categorize.py        merchant normalization + rules engine
  defaults.py          default categories and keyword rules
  budget.py            budget versions, monthly summary, trends, suggestions
  insights.py          plain-English observations
  charts.py            dashboard charts
  report_pdf.py        PDF report builder
  workspace.py         the user's settings, rules and budgets (one JSON-friendly dict)
  storage.py           backup / restore / autosave
scripts/make_sample_data.py   reproducible sample statement generator
tests/                 75 pytest tests, including headless runs of every page
```

## Tests

```bash
python -m pytest
```

The tests cover amount and date parsing across regional formats, column auto-detection
on four real-world CSV layouts, de-duplication, rule precedence, budget carry-forward,
summary maths, PDF generation, backup round-trips, and smoke runs of every page using
Streamlit's `AppTest`.

## Deploy your own (free)

1. Push this folder to a GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io), click **Create app**, and pick
   the repo with `app.py` as the main file.
That's it. Spendulum is **safe by default**: it only saves data to a file when the
browser is on the same computer as the app (`localhost`). Every visitor to the hosted
app gets a private session that is never written to disk and disappears when they
close the tab. Their data is never mixed with anyone else's, and you can't see it.

Optionally, as a belt-and-braces extra, add this under **Advanced settings → Secrets**
to force that behaviour regardless of the address:
```toml
SPENDULUM_MODE = "demo"
```

## Tech stack

Python 3.12 · pandas · Streamlit · Plotly · fpdf2 · matplotlib · pytest
