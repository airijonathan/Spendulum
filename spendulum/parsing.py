"""Read any bank's CSV export and turn it into one standard table.

Every bank formats its CSV differently: different column names, delimiters,
date formats, decimal separators, and some put a few "account info" lines above
the real table. The flow here is:

    read_raw()       bytes -> table of strings (finds delimiter + header row)
    guess_mapping()  which column is the date / description / amount?
    normalize()      apply the mapping -> standard DataFrame
    merge_dedupe()   add to existing transactions without duplicates

Standard columns produced by normalize():
    id, date, description, amount, source_file
where amount is signed: negative = money out, positive = money in.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import warnings
from collections import Counter

import pandas as pd

STANDARD_COLUMNS = ["id", "date", "description", "amount", "source_file"]

# Header keywords used to guess which column is which (checked in order of preference)
DATE_HINTS = ["transaction date", "trans date", "posting date", "booking date", "date",
              "tanggal", "tgl", "datum", "fecha", "value date"]
DESCRIPTION_HINTS = ["description", "details", "narrative", "transaction details",
                     "particulars", "memo", "payee", "merchant", "keterangan",
                     "remarks", "name", "reference"]
AMOUNT_HINTS = ["amount", "transaction amount", "value", "jumlah", "nominal", "mutasi",
                "betrag", "importe", "montant"]
DEBIT_HINTS = ["debit", "withdrawal", "withdrawals", "money out", "paid out", "outflow",
               "spent", "dr"]
CREDIT_HINTS = ["credit", "deposit", "deposits", "money in", "paid in", "inflow",
                "received", "cr"]
DIRECTION_HINTS = ["debit/credit", "dr/cr", "db/cr", "type", "direction", "d/c", "cr/dr"]

DEBIT_WORDS = {"d", "dr", "db", "debit", "out", "withdrawal", "af", "-"}
CREDIT_WORDS = {"c", "cr", "credit", "in", "deposit", "bij", "+"}


# --------------------------------------------------------------------------
# Step 1: read the raw file
# --------------------------------------------------------------------------

def decode_bytes(data: bytes) -> str:
    """Banks use different text encodings; try the common ones in order."""
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def sniff_delimiter(text: str) -> str:
    """Work out whether the file uses , ; tab or | between columns."""
    sample = "\n".join(text.splitlines()[:50])
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in [",", ";", "\t", "|"]}
        return max(counts, key=counts.get)


def detect_header_row(rows: list[list[str]]) -> int:
    """Find the row that holds the column names.

    Some banks put lines like "Account: ****1234" above the table. The header
    is the first row that has the 'normal' number of columns for this file and
    mentions something that looks like a date column.
    """
    filled = [sum(1 for cell in row if cell.strip()) for row in rows]
    widths = Counter(n for n in filled if n >= 2)
    if not widths:
        return 0
    typical_width = widths.most_common(1)[0][0]

    for i, row in enumerate(rows[:40]):
        if filled[i] < max(2, typical_width - 1):
            continue
        lowered = [cell.strip().lower() for cell in row]
        if any(hint in cell for cell in lowered for hint in DATE_HINTS):
            return i
    # No obvious date header: use the first row with the typical width
    for i, n in enumerate(filled):
        if n >= typical_width:
            return i
    return 0


def read_raw(data: bytes, header_row: int | None = None) -> tuple[pd.DataFrame, dict]:
    """Read CSV bytes into a DataFrame of strings.

    Returns (table, info) where info holds what was detected: the delimiter
    and header_row, so the UI can show it and let the user override it.
    """
    text = decode_bytes(data)
    delimiter = sniff_delimiter(text)
    rows = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    rows = [row for row in rows if any(cell.strip() for cell in row)]  # drop blank lines
    if not rows:
        raise ValueError("The file is empty.")

    if header_row is None:
        header_row = detect_header_row(rows)
    header_row = min(max(header_row, 0), len(rows) - 1)

    header = [cell.strip() for cell in rows[header_row]]
    header = _unique_names(header)
    width = len(header)
    body = [(row + [""] * width)[:width] for row in rows[header_row + 1:]]

    table = pd.DataFrame(body, columns=header, dtype=str)
    table = table.apply(lambda col: col.str.strip())
    info = {"delimiter": delimiter, "header_row": header_row, "total_rows": len(rows)}
    return table, info


def _unique_names(names: list[str]) -> list[str]:
    """Give blank or repeated column names a unique label."""
    seen: Counter = Counter()
    result = []
    for i, name in enumerate(names):
        name = name or f"Column {i + 1}"
        seen[name] += 1
        result.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    return result


def header_signature(columns) -> str:
    """A fingerprint of the column names, used to remember a bank's mapping."""
    return "|".join(str(c).strip().lower() for c in columns)


# --------------------------------------------------------------------------
# Step 2: parse values
# --------------------------------------------------------------------------

def guess_decimal(values) -> str:
    """Is the decimal separator '.' (1,234.56) or ',' (1.234,56)?"""
    comma_dec = dot_dec = dot_thousands = comma_thousands = 0
    for v in values:
        s = re.sub(r"[^\d.,]", "", str(v))
        if re.search(r",\d{1,2}$", s):
            comma_dec += 1
        elif re.search(r"\.\d{1,2}$", s):
            dot_dec += 1
        if re.search(r"\d\.\d{3}(?!\d)", s):
            dot_thousands += 1
        if re.search(r"\d,\d{3}(?!\d)", s):
            comma_thousands += 1
    if comma_dec > dot_dec:
        return ","
    if dot_dec > 0:
        return "."
    return "," if dot_thousands > comma_thousands else "."


def parse_amount(value, decimal: str = ".") -> float | None:
    """Turn bank-formatted money text into a float.

    Handles: '1,234.56'  '1.234,56'  '(45.00)'  '-45'  '45.00-'  '45.00 DR'
             '1,250.00 CR'  '$12.50'  'Rp 50.000'
    Returns None if there is no number.
    """
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in {"nan", "none", "-", "--"}:
        return None

    lower = s.lower()
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
    if re.match(r"^[^\d]*[-−]", s) or s.endswith(("-", "−")):
        negative = True
    if re.search(r"\b(dr|db|debit)\.?$", lower):
        negative = True
    elif re.search(r"\b(cr|credit)\.?$", lower):
        negative = False

    number = re.sub(r"[^\d.,]", "", s)
    if not re.search(r"\d", number):
        return None
    thousands = "," if decimal == "." else "."
    number = number.replace(thousands, "").replace(decimal, ".")
    try:
        result = float(number)
    except ValueError:
        return None
    return -result if negative else result


def guess_day_first(values) -> bool:
    """For dates like 05/11/2026, decide if the day comes first.

    If any first number is above 12 it must be a day (31/12/2026). If any second
    number is above 12 the month must come first (12/31/2026). Otherwise assume
    day-first, which is the most common format worldwide.
    """
    for v in values:
        m = re.match(r"^\s*(\d{1,2})[/.\-](\d{1,2})[/.\-]\d{2,4}", str(v))
        if not m:
            continue
        first, second = int(m.group(1)), int(m.group(2))
        if first > 12:
            return True
        if second > 12:
            return False
    return True


def parse_dates(values: pd.Series, day_first: bool) -> pd.Series:
    """Parse a column of date strings. Unparseable values become NaT."""
    s = values.astype(str).str.strip()
    result = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")

    # ISO-style 2026-11-05 (year first) - parse exactly, ignoring day_first
    iso = s.str.extract(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})")
    is_iso = iso[0].notna()
    if is_iso.any():
        parts = iso[is_iso].astype(int)
        result[is_iso] = pd.to_datetime(
            dict(year=parts[0], month=parts[1], day=parts[2]), errors="coerce")

    rest = ~is_iso & s.ne("") & s.str.lower().ne("nan")
    if rest.any():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result[rest] = pd.to_datetime(s[rest], dayfirst=day_first,
                                          errors="coerce", format="mixed")
    return result.dt.normalize()


# --------------------------------------------------------------------------
# Step 3: guess the column mapping
# --------------------------------------------------------------------------

def _find_column(columns, hints, exclude=(), exact_only=()) -> str | None:
    """Return the first column whose name matches a hint (hints in priority order)."""
    lowered = {c: str(c).strip().lower() for c in columns if c not in exclude}
    for hint in hints:
        for col, name in lowered.items():
            if hint in exact_only:
                if name == hint:
                    return col
            elif name == hint or hint in name:
                return col
    return None


def _numeric_share(series: pd.Series) -> float:
    """What share of the non-empty values look like money amounts?"""
    values = series.dropna().astype(str).str.strip()
    values = values[values.ne("")].head(50)
    if values.empty:
        return 0.0
    return sum(parse_amount(v) is not None for v in values) / len(values)


def guess_mapping(table: pd.DataFrame) -> dict:
    """Guess which columns hold the date, description and amount."""
    cols = list(table.columns)
    date_col = _find_column(cols, DATE_HINTS)

    direction_col = _find_column(cols, DIRECTION_HINTS, exclude={date_col},
                                 exact_only={"type", "direction", "d/c"})
    if direction_col is not None and _numeric_share(table[direction_col]) > 0.5:
        direction_col = None  # it's actually a numeric column

    used = {date_col, direction_col}
    debit_col = _find_column(cols, DEBIT_HINTS, exclude=used, exact_only={"dr"})
    credit_col = _find_column(cols, CREDIT_HINTS, exclude=used | {debit_col}, exact_only={"cr"})
    if debit_col and _numeric_share(table[debit_col]) == 0:
        debit_col = None
    if credit_col and _numeric_share(table[credit_col]) == 0:
        credit_col = None

    amount_col = _find_column(cols, AMOUNT_HINTS, exclude=used | {debit_col, credit_col})
    if amount_col is None and not (debit_col and credit_col):
        # Fall back to the first mostly-numeric column that isn't the date or a balance
        for c in cols:
            if c in used or "balance" in str(c).lower() or "saldo" in str(c).lower():
                continue
            if _numeric_share(table[c]) > 0.8:
                amount_col = c
                break

    used |= {amount_col, debit_col, credit_col}
    desc_col = _find_column(cols, DESCRIPTION_HINTS, exclude=used)
    if desc_col is None:
        # The column with the longest text is probably the description
        text_cols = [c for c in cols if c not in used]
        if text_cols:
            desc_col = max(text_cols, key=lambda c: table[c].astype(str).str.len().mean())

    amount_mode = "debit_credit" if (debit_col and credit_col and not amount_col) else "single"
    if amount_mode == "single" and amount_col is None and (debit_col or credit_col):
        amount_col = debit_col or credit_col

    sample_amounts = []
    for c in [amount_col, debit_col, credit_col]:
        if c is not None:
            sample_amounts += table[c].head(100).tolist()

    return {
        "date": date_col,
        "description": [desc_col] if desc_col else [],
        "amount_mode": amount_mode,
        "amount": amount_col,
        "debit": debit_col,
        "credit": credit_col,
        "direction": direction_col if amount_mode == "single" else None,
        "expenses_positive": False,
        "day_first": guess_day_first(table[date_col].head(200)) if date_col else True,
        "decimal": guess_decimal(sample_amounts),
    }


# --------------------------------------------------------------------------
# Step 4: build the standard table
# --------------------------------------------------------------------------

def make_ids(df: pd.DataFrame) -> pd.Series:
    """A stable id per transaction, used to skip duplicates on re-import.

    Two identical coffees on the same day are both kept: the id includes how
    many times that exact (date, description, amount) has appeared so far.
    """
    keys = (df["date"].dt.strftime("%Y-%m-%d") + "|" + df["description"].str.lower()
            + "|" + df["amount"].round(2).map("{:.2f}".format))
    occurrence = keys.groupby(keys).cumcount().astype(str)
    return (keys + "|" + occurrence).map(
        lambda k: hashlib.sha1(k.encode("utf-8")).hexdigest()[:16])


def _direction_sign(value) -> int:
    word = str(value).strip().lower().rstrip(".")
    if word in DEBIT_WORDS or word.startswith("debit") or word.startswith("withdraw"):
        return -1
    if word in CREDIT_WORDS or word.startswith("credit") or word.startswith("deposit"):
        return 1
    return 0


def normalize(table: pd.DataFrame, mapping: dict, source_name: str = "") -> tuple[pd.DataFrame, int]:
    """Apply a column mapping. Returns (standard DataFrame, number of rows skipped).

    Rows are skipped when they have no valid date or no amount (for example
    "Opening balance" or "Total" lines at the end of a statement).
    """
    if not mapping.get("date"):
        raise ValueError("Choose which column holds the date.")
    desc_cols = [c for c in (mapping.get("description") or []) if c in table.columns]
    if not desc_cols:
        raise ValueError("Choose at least one description column.")

    decimal = mapping.get("decimal", ".")
    to_number = lambda col: table[col].map(lambda v: parse_amount(v, decimal))  # noqa: E731

    if mapping.get("amount_mode") == "debit_credit":
        if not (mapping.get("debit") and mapping.get("credit")):
            raise ValueError("Choose both the debit (money out) and credit (money in) columns.")
        debit = to_number(mapping["debit"])
        credit = to_number(mapping["credit"])
        both_empty = debit.isna() & credit.isna()
        amount = credit.fillna(0).abs() - debit.fillna(0).abs()
        amount[both_empty] = float("nan")
    else:
        if not mapping.get("amount"):
            raise ValueError("Choose which column holds the amount.")
        amount = to_number(mapping["amount"]).astype(float)
        direction = mapping.get("direction")
        if direction:
            signs = table[direction].map(_direction_sign)
            amount = amount.where(signs == 0, amount.abs() * signs)
        if mapping.get("expenses_positive"):
            amount = -amount

    description = (table[desc_cols].fillna("").astype(str)
                   .agg(" ".join, axis=1).str.replace(r"\s+", " ", regex=True).str.strip())

    df = pd.DataFrame({
        "date": parse_dates(table[mapping["date"]], bool(mapping.get("day_first", True))),
        "description": description,
        "amount": pd.to_numeric(amount, errors="coerce"),
    })
    valid = df["date"].notna() & df["amount"].notna() & (df["amount"] != 0) & df["description"].ne("")
    skipped = int((~valid).sum())
    df = df[valid].copy()
    df["amount"] = df["amount"].round(2)
    df["source_file"] = source_name
    df["id"] = make_ids(df)
    df = df.sort_values("date", kind="stable").reset_index(drop=True)
    return df[STANDARD_COLUMNS], skipped


def empty_transactions() -> pd.DataFrame:
    df = pd.DataFrame({c: pd.Series(dtype="object") for c in STANDARD_COLUMNS})
    df["date"] = pd.Series(dtype="datetime64[ns]")
    df["amount"] = pd.Series(dtype="float")
    return df


def merge_dedupe(existing: pd.DataFrame, new: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    """Add new transactions, skipping any already imported.

    Returns (merged, added_count, skipped_duplicate_count).
    """
    existing = existing[STANDARD_COLUMNS] if len(existing) else empty_transactions()
    is_new = ~new["id"].isin(set(existing["id"]))
    fresh = new[is_new]
    merged = pd.concat([existing, fresh[STANDARD_COLUMNS]], ignore_index=True) if len(existing) else fresh[STANDARD_COLUMNS].copy()
    merged = merged.sort_values("date", kind="stable").reset_index(drop=True)
    return merged, int(is_new.sum()), int((~is_new).sum())
