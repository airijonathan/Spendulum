"""Generate data/sample_statement.csv: three months of realistic, made-up transactions.

Run from the project folder:   python scripts/make_sample_data.py

A fixed random seed means the file comes out the same every time. The format
(dd/mm/yyyy dates, one signed Amount column, a running Balance) mimics a
typical bank export. A few merchants are deliberately NOT covered by the
built-in rules, so you can see the "teach it once" feature in action.
"""

import csv
import random
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "sample_statement.csv"
rng = random.Random(42)

MONTHS = [(2026, 9), (2026, 10), (2026, 11)]
OPENING_BALANCE = 6200.00


def amt(low, high):
    return round(rng.uniform(low, high), 2)


def month_transactions(year, month):
    tx = []  # (day, description, amount)  negative = money out

    def add(day, desc, amount):
        tx.append((day, desc, amount))

    # Fixed monthly items
    add(1, "RENT PAYMENT OAKWOOD PROPERTY MGMT", -1450.00)
    add(1, "TRANSFER TO SAVINGS ACCT 9921", -400.00)
    add(3, "NETFLIX.COM 866-579-7172", -15.49)
    add(5, "SPOTIFY USA", -11.99)
    add(6, "PLANET FITNESS MEMBERSHIP", -24.99)
    add(8, "CITY POWER AND LIGHT ELECTRIC", -amt(78, 112))
    add(10, "COMCAST INTERNET 8772", -65.00)
    add(12, "APPLE.COM/BILL ICLOUD", -2.99)
    add(14, "T-MOBILE PHONE BILL", -45.00)
    add(25, "PAYROLL ACME ANALYTICS LTD", 4250.00)
    add(28, "MONTHLY ACCOUNT FEE", -5.00)

    # Groceries
    for _ in range(5):
        shop = rng.choice(["WHOLE FOODS MARKET #10234", "TRADER JOE'S #552",
                           "COSTCO WHSE #0482", "SAFEWAY 1789"])
        add(rng.randint(2, 28), shop, -amt(35, 135))

    # Eating out (busier in November, so it goes over budget)
    eat_count = 18 if month == 11 else 12
    places = [("STARBUCKS STORE 01234", 5, 8), ("CHIPOTLE 0876", 11, 16),
              ("UBER EATS *PENDING", 18, 34), ("DOORDASH*THAI GARDEN", 22, 38),
              ("SWEETGREEN NOMAD", 13, 17), ("SQ *MARIAS EMPANADAS", 9, 15)]
    for _ in range(eat_count):
        name, low, high = rng.choice(places)
        add(rng.randint(1, 28), name, -amt(low, high))

    # Transport
    for _ in range(4):
        add(rng.randint(1, 28), "UBER *TRIP HELP.UBER.COM", -amt(9, 28))
    for _ in range(2):
        add(rng.randint(1, 28), "SHELL OIL 57444", -amt(38, 55))
    add(rng.randint(1, 10), "METRO TRANSIT CARD RELOAD", -40.00)

    # Shopping
    for _ in range(3):
        add(rng.randint(1, 28), f"AMAZON.COM*MK{rng.randint(1000, 9999)}", -amt(15, 70))
    add(rng.randint(1, 28), "TARGET 00012345", -amt(20, 90))

    # Health, entertainment, personal care
    add(rng.randint(1, 28), "CVS PHARMACY #04521", -amt(8, 30))
    add(rng.randint(1, 28), "AMC THEATRES 1234", -amt(14, 30))
    add(rng.randint(15, 25), "GREAT CLIPS #1234", -28.00)

    # Month-specific events
    if month == 9:
        add(4, "COURSERA PLUS ANNUAL", -59.00)
        add(19, "THE BOOK NOOK", -24.50)
        add(21, "VENMO PAYMENT JAMIE", -40.00)
    if month == 10:
        add(9, "DELTA AIR LINES 0062", -342.60)
        add(9, "AIRBNB * HMXK92", -265.00)
        add(16, "IKEA BROOKLYN", -189.00)
        add(22, "THE BOOK NOOK", -18.75)
        add(27, "VENMO CASHOUT", 45.00)
    if month == 11:
        add(7, "UNIQLO USA 0123", -96.00)
        add(15, "BEST BUY 00544", -149.99)
        add(18, "AMAZON.COM REFUND MK7781", 34.99)
        add(20, "STEAM GAMES", -19.99)
        add(24, "RED CROSS DONATION", -25.00)
        add(26, "VENMO PAYMENT JAMIE", -60.00)

    return [(date(year, month, d), desc, a) for d, desc, a in tx]


def main():
    rows = []
    for year, month in MONTHS:
        rows += month_transactions(year, month)
    rows.sort(key=lambda r: r[0])

    balance = OPENING_BALANCE
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Description", "Amount", "Balance"])
        for day, desc, amount in rows:
            balance = round(balance + amount, 2)
            writer.writerow([day.strftime("%d/%m/%Y"), desc, f"{amount:.2f}", f"{balance:.2f}"])
    print(f"Wrote {len(rows)} transactions to {OUT}")


if __name__ == "__main__":
    main()
