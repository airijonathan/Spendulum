"""Small helpers for turning numbers and month keys into readable text."""

from datetime import date


def money(amount: float, symbol: str = "$", decimals: int = 2) -> str:
    """1234.5 -> '$1,234.50' ; -45 -> '-$45.00'."""
    if amount is None:
        return "–"
    amount = round(amount, decimals)
    sign = "-" if amount < 0 else ""
    return f"{sign}{symbol}{abs(amount):,.{decimals}f}"


def signed_money(amount: float, symbol: str = "$", decimals: int = 2) -> str:
    """Like money() but always shows the sign: '+$12.00' / '-$12.00'."""
    if amount is None:
        return "–"
    if round(amount, decimals) == 0:
        return money(0, symbol, decimals)
    return ("+" if amount > 0 else "") + money(amount, symbol, decimals)


def percent(ratio: float | None, decimals: int = 0) -> str:
    """0.256 -> '26%'."""
    if ratio is None:
        return "–"
    return f"{ratio * 100:.{decimals}f}%"


def month_label(month_key: str, short: bool = False) -> str:
    """'2026-11' -> 'November 2026' (or 'Nov 2026' when short=True)."""
    year, month = (int(part) for part in month_key.split("-"))
    return date(year, month, 1).strftime("%b %Y" if short else "%B %Y")


def previous_month(month_key: str) -> str:
    """'2026-01' -> '2025-12'."""
    year, month = (int(part) for part in month_key.split("-"))
    if month == 1:
        return f"{year - 1}-12"
    return f"{year}-{month - 1:02d}"
