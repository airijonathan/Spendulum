# How Spendulum works

A walkthrough of the code, in the order data flows through it. Read it alongside the
source files. Each section ends with questions an interviewer might ask, and short
answers.

---

## 1. The big picture

```
Bank CSV
   │  parsing.py      read the file, work out its format, turn it into a standard table
   ▼
Standard transactions   (id, date, description, amount, source_file)
   │  categorize.py   apply rules → category + "why"
   ▼
Categorized transactions
   │  budget.py       compare with budgets, month by month
   ▼
Monthly summary  ──►  views/dashboard.py   (on screen)
                 ──►  report_pdf.py        (PDF download)
```

There are two layers:

- **`spendulum/`** is the logic. It's plain Python and pandas and never imports Streamlit,
  so every function can be tested on its own.
- **`views/`** is the user interface. Streamlit pages call the logic and display the results.

This split is called **separation of concerns**. If you later swapped Streamlit for a
different web framework, the whole `spendulum/` package would still work unchanged.

---

## 2. Reading any bank's CSV (`parsing.py`)

Every bank exports differently. Spendulum handles this in four steps.

**`read_raw()`** opens the file:
- It tries several **text encodings** (`utf-8-sig`, `cp1252`, `latin-1`), because older bank
  systems don't all use UTF-8.
- It **sniffs the delimiter** (`,` `;` tab `|`). European banks often use `;` because the
  comma is their decimal separator.
- It **finds the header row**. Some banks add lines like "Account: ****1234" above the
  table. The header is the first row with the file's typical number of columns that
  mentions something date-like.

**`guess_mapping()`** decides which column is which by matching header names against
keyword lists (`DATE_HINTS`, `AMOUNT_HINTS`, …). It also checks that an "amount"
column actually contains numbers.

**Parsing values:**
- `guess_decimal()` looks at the shape of the numbers. If a value ends in `,` plus 1–2
  digits (`1.234,56`), the decimal separator is a comma.
- `parse_amount()` handles `(45.00)`, `45.00-`, `45.00 DR` (negative) and `1,250.00 CR`
  (positive).
- `guess_day_first()`: if any first number in a date is above 12, the date must be
  day-first (31/12/2026). If any second number is above 12, it's month-first.
- ISO dates (2026-11-05) are parsed separately so they can never be flipped.

**`normalize()`** applies the mapping and produces the standard table. Amounts are
**signed**: negative means money out. Rows with no valid date or amount ("Closing
balance") are skipped and counted.

**De-duplication** (`make_ids()` and `merge_dedupe()`): each transaction gets an id
that hashes its date, description, amount *and how many times that exact combination has
appeared in the file*. That last part matters: two identical $4.50 coffees on the same
day are both kept, but importing the same statement twice adds nothing.

> **Q: Why not just use `pd.read_csv`?**
> It assumes a clean file. Bank exports have preamble lines, inconsistent row lengths
> and regional number formats. Reading rows with Python's `csv` module first lets
> Spendulum inspect the structure before building the DataFrame.

---

## 3. Categorizing (`categorize.py`, `defaults.py`)

**`merchant_key()`** reduces a messy description to a stable merchant name:
`"POS 1234 STARBUCKS #567 SEATTLE"` → `"starbucks seattle"`. It lowercases, strips
punctuation, removes words containing digits (card numbers, store numbers, dates) and
noise words (POS, PURCHASE, VISA…), and keeps the first three words.

**The rules engine** (`Categorizer.categorize()`) tries rules in priority order, and the
first match wins:

| # | Rule | Where it comes from |
|---|------|---------------------|
| 1 | One-off override | you changed just this transaction |
| 2 | Learned merchant | you changed a transaction with "Remember for this merchant" on |
| 3 | Your keywords | Settings → Rules |
| 4 | Built-in keywords | `defaults.py` |
| 5 | Money in → Income | any positive amount not matched above |
| 6 | Uncategorized | waiting for you |

The details:
- **Whole-word matching:** "bar" matches "Joe's Bar" but not "BARBER".
- **Longest keyword first:** "uber eats" (Eating Out) is checked before "uber" (Transport).
- **Income keywords only match money coming in:** a payment *to* "Bonus Round Arcade"
  isn't income.

**Learning:** when you change a category on the Transactions page, `learn_merchant()`
saves `merchant_key → category`, and every transaction from that merchant updates
immediately.

**Categories are never stored on transactions.** Only the raw facts (date, description,
amount) are saved. Categories are recomputed from the rules every time. That's why a
new rule instantly fixes your whole history, and why there's no "stale category" bug.

> **Q: Why rules and not machine learning / AI?**
> Rules are transparent: every transaction shows *why* it got its category. They're
> free, work offline, keep bank data private, and learn from the user's corrections.
> A natural next step would be to send only the *uncategorized* merchants to an AI
> model as suggestions.

---

## 4. Budgets (`budget.py`, `workspace.py`)

**Budgets are versioned by month:**

```python
{"2026-09": {"Groceries": 400},
 "2026-11": {"Groceries": 450}}
```

`budget_for_month()` uses the most recent version **at or before** the month. September
and October use 400, and November onward uses 450. Editing November's budget therefore
never rewrites September's report. It's the same idea as effective-dated records in
finance systems.

**`monthly_summary()`** produces everything the dashboard and PDF need:
- **spent per category, net of refunds.** A $30 Amazon refund reduces Shopping.
- **status:** *on track* below 80%, *near limit* from 80% to 100%, *over budget* above 100%.
  Spending exactly the budget counts as on track (typical for rent).
- **totals:** income, spending, net savings, and **savings rate** = (income − spending) ÷ income.
- **change vs the previous month**, per category.

**Category types:** *expense* counts as spending, *income* is money in, and *transfer*
(to savings, a credit-card payoff) is excluded from both. Without this, moving $500 to
savings would look like $500 of spending.

**`suggest_budgets()`** averages the last 3 months of spending per category and rounds
**up** to a tidy number (437 → 440) with `round_nice()`.

> **Q: How do you avoid double-counting credit-card payments?**
> The card payment from the bank account is a *transfer*, and the individual purchases
> on the card statement are the real expenses. Classifying the payment as a transfer
> keeps it out of spending.

---

## 5. Insights (`insights.py`)

These are simple, readable rules that turn numbers into sentences: overall budget use,
categories over budget (worst first), savings rate, the biggest month-over-month
*increase*, the most frequent merchant (habits show up in frequency), and how many
transactions are still uncategorized. The dashboard and the PDF share the same function,
so they always agree.

---

## 6. The PDF report (`report_pdf.py`)

- **fpdf2** lays out the pages: title, KPI tiles, insights, a budget-vs-actual table with
  meter bars and status pills, then the comparison tables.
- **matplotlib** draws the charts as PNG images **in memory** (`io.BytesIO`), which
  are placed into the PDF.
- `build_report()` returns the PDF as **bytes**, and Streamlit's `st.download_button`
  sends those bytes to the browser. No file is ever written to the server.
- The font is DejaVu Sans, which ships with matplotlib, so currency symbols like € ₹ ¥
  work without downloading anything.
- On the Report page, `@st.cache_data` caches the PDF, keyed on a snapshot of the
  data, so it's only rebuilt when something actually changes.

---

## 7. Charts and design choices (`charts.py`, `theme.py`)

- **"Where the money went" uses one colour, ranked largest first.** With 15+
  categories, giving each its own colour would make them impossible to tell apart,
  and a pie chart makes close values hard to compare.
- **"Budget vs actual" is a meter list.** Each row is a category with its own limit.
  Colour shows status (green / amber / red), always with an icon and text label,
  because roughly 1 in 12 men are colour-blind.
- **Spending and budget share one axis**, because they're the same unit. There are no
  dual-axis charts.
- **The same colours appear in the dashboard and the PDF** because both read `theme.py`.

---

## 8. Streamlit state and saving (`views/common.py`, `storage.py`)

**Streamlit re-runs the whole page script on every click.** Anything that must survive
lives in `st.session_state`:
- `ws`: the workspace (settings, categories, budgets, rules, saved bank formats)
- `raw_txns`: imported transactions (facts only)
- `txns`: the same transactions with categories applied (recomputed by `refresh()`)

After any change, pages call `save()`, which re-categorizes everything and, in
**local mode**, writes `user_data/workspace.json`. It writes to a temp file first and
then swaps it in, so a crash can't leave a half-written file.

**Which mode? It's safe by default** (`storage.choose_mode()`). When a visitor opens the
app, Spendulum looks at the address in their browser (`st.context.url`):
- `localhost` / `127.0.0.1`: the browser is on the same computer as the app, so it's
  *you*. That's **local mode**: data is autosaved to the file.
- anything else (e.g. `yourapp.streamlit.app`): **demo mode**. Nothing is written to
  disk. Data stays in that visitor's session and disappears when they close the tab.
  They can download a JSON backup if they want to keep it.

Why it matters: on a shared server, one save file would mix every visitor's bank data
together, and they'd see each other's transactions. Anything that isn't positively
recognised as local falls back to demo mode, and there's deliberately **no setting that
can force saving on**, so it can't be misconfigured. `SPENDULUM_MODE=demo` can force
demo mode as an extra safety net.

> **Q: Can the app's owner see what visitors upload?**
> No. The uploaded file is processed in memory on the server and never stored, and in
> demo mode nothing is written to disk or sent anywhere. (The file does travel to the
> server, because that's where the Python code runs; that's true of any web app.)

> **Q: What would you change to support many users properly?**
> Add authentication, store each user's workspace in a database (for example PostgreSQL)
> keyed by user id, and encrypt it at rest. The `storage.py` interface (`dumps` and
> `loads`) is the only place that would need to change.

---

## 9. Tests (`tests/`)

Run them with `python -m pytest`:
- `test_parsing.py`: amount formats, decimal and date detection, four real-world CSV
  layouts, duplicates
- `test_categorize.py`: merchant keys, keyword matching, rule precedence, learning
- `test_budget.py`: budget versions, status thresholds, summary maths, suggestions
- `test_report.py`: PDF generation, unicode currencies, insights, backup round-trip
- `test_app_smoke.py`: runs the real app headlessly with Streamlit's `AppTest`, loads
  sample data, and visits every page

---

## 10. Ideas for extending it

- **AI suggestions:** send only the uncategorized merchants to an LLM and show its
  suggestion, which the user accepts or rejects.
- **Recurring payments:** detect subscriptions (same merchant, similar amount, roughly
  every 30 days) and flag price increases.
- **Rollover budgets:** carry unspent money into next month's budget.
- **Multi-currency:** convert foreign transactions using historical exchange rates.
- **Forecasting:** project end-of-month spending from the pace so far.
