"""Default categories and keyword rules.

This is plain data so it's easy to read and tweak. A keyword matches when it
appears as a whole word (or phrase) in a transaction's description, ignoring
case and punctuation. Longer keywords are checked first, so "uber eats"
(Eating Out) wins over "uber" (Transport).
"""

# Special category names used by the logic
INCOME = "Income"
TRANSFERS = "Transfers & Savings"
UNCATEGORIZED = "Uncategorized"

# Category types:
#   expense  -> counts as spending and can have a budget
#   income   -> money coming in (salary etc.), not budgeted
#   transfer -> moving your own money around (to savings, card payments), ignored in totals
DEFAULT_CATEGORIES = [
    {"name": "Rent & Housing", "type": "expense"},
    {"name": "Utilities & Bills", "type": "expense"},
    {"name": "Groceries", "type": "expense"},
    {"name": "Eating Out", "type": "expense"},
    {"name": "Shopping", "type": "expense"},
    {"name": "Transport", "type": "expense"},
    {"name": "Health & Fitness", "type": "expense"},
    {"name": "Entertainment", "type": "expense"},
    {"name": "Subscriptions", "type": "expense"},
    {"name": "Travel", "type": "expense"},
    {"name": "Education", "type": "expense"},
    {"name": "Personal Care", "type": "expense"},
    {"name": "Gifts & Donations", "type": "expense"},
    {"name": "Fees & Charges", "type": "expense"},
    {"name": "Other", "type": "expense"},
    {"name": INCOME, "type": "income"},
    {"name": TRANSFERS, "type": "transfer"},
]

CATEGORY_TYPES = ["expense", "income", "transfer"]

DEFAULT_KEYWORDS: dict[str, list[str]] = {
    "Rent & Housing": [
        "rent", "rent payment", "landlord", "property mgmt", "property management",
        "mortgage", "hoa", "strata", "lease", "kost", "sewa",
    ],
    "Utilities & Bills": [
        "electric", "electricity", "power and light", "water bill", "water utility",
        "gas bill", "utility", "utilities", "internet", "broadband", "comcast",
        "xfinity", "verizon", "at t", "t mobile", "vodafone", "spectrum",
        "phone bill", "mobile bill", "telkomsel", "indihome", "pln", "insurance",
        "geico", "state farm", "allstate",
    ],
    "Groceries": [
        "grocery", "groceries", "supermarket", "whole foods", "trader joes",
        "costco", "aldi", "lidl", "kroger", "safeway", "publix", "wegmans",
        "tesco", "sainsburys", "asda", "carrefour", "woolworths", "coles",
        "indomaret", "alfamart", "hypermart", "giant", "walmart grocery",
        "instacart", "market",
    ],
    "Eating Out": [
        "restaurant", "cafe", "coffee", "starbucks", "mcdonalds", "burger king",
        "kfc", "subway", "chipotle", "dominos", "pizza", "pizza hut", "taco bell",
        "wendys", "chick fil a", "dunkin", "sweetgreen", "panera", "shake shack",
        "uber eats", "doordash", "grubhub", "deliveroo", "just eat", "grabfood",
        "gofood", "foodpanda", "bar", "pub", "bistro", "diner", "sushi", "bakery",
        "kitchen", "grill", "eatery",
    ],
    "Shopping": [
        "amazon", "amzn", "target", "walmart", "ebay", "etsy", "ikea", "best buy",
        "apple store", "uniqlo", "zara", "h m", "nike", "adidas", "shein",
        "tokopedia", "shopee", "lazada", "macys", "nordstrom", "tj maxx", "home depot",
        "lowes", "decathlon",
    ],
    "Transport": [
        "uber", "lyft", "grab", "gojek", "taxi", "metro", "transit", "subway fare",
        "train", "bus", "parking", "toll", "shell", "chevron", "exxon", "bp",
        "texaco", "pertamina", "fuel", "petrol", "gas station", "car wash",
        "mta", "tfl", "oyster", "clipper",
    ],
    "Health & Fitness": [
        "pharmacy", "cvs", "walgreens", "boots", "guardian", "watsons", "clinic",
        "hospital", "doctor", "dental", "dentist", "medical", "optician",
        "gym", "fitness", "planet fitness", "equinox", "yoga", "pilates",
    ],
    "Entertainment": [
        "cinema", "movie", "theatre", "theater", "amc", "regal", "concert",
        "ticketmaster", "eventbrite", "steam", "playstation", "xbox", "nintendo",
        "bowling", "museum",
    ],
    "Subscriptions": [
        "netflix", "spotify", "hulu", "disney plus", "disneyplus", "hbo",
        "youtube premium", "apple com bill", "icloud", "google storage",
        "google one", "prime video", "amazon prime", "audible", "dropbox",
        "adobe", "microsoft 365", "chatgpt", "openai", "claude ai", "patreon",
        "subscription",
    ],
    "Travel": [
        "airline", "airlines", "air lines", "airways", "delta air", "united air",
        "american air", "southwest", "jetblue", "ryanair", "easyjet", "emirates",
        "qatar airways", "garuda", "airasia", "lion air", "hotel", "hotels",
        "marriott", "hilton", "hyatt", "airbnb", "booking com", "expedia",
        "agoda", "traveloka", "hostel",
    ],
    "Education": [
        "tuition", "university", "college", "school", "coursera", "udemy",
        "edx", "skillshare", "bookstore", "textbook", "cfa institute", "exam fee",
    ],
    "Personal Care": [
        "salon", "barber", "haircut", "great clips", "spa", "nail", "sephora",
        "ulta", "cosmetics", "laundry", "dry clean", "dry cleaners",
    ],
    "Gifts & Donations": [
        "donation", "charity", "gofundme", "red cross", "unicef", "gift",
        "florist", "flowers",
    ],
    "Fees & Charges": [
        "fee", "fees", "service charge", "overdraft", "late fee", "atm fee",
        "annual fee", "monthly fee", "account fee", "interest charge", "biaya adm",
    ],
    INCOME: [
        "salary", "payroll", "wages", "paycheck", "direct dep", "direct deposit",
        "gaji", "dividend", "interest paid", "interest credit", "bonus",
        "freelance", "invoice payment", "tax refund",
    ],
    TRANSFERS: [
        "transfer to savings", "to savings", "savings transfer", "transfer to",
        "transfer from", "internal transfer", "own account", "credit card payment",
        "card payment thank you", "autopay", "brokerage", "vanguard", "fidelity",
        "robinhood", "investment", "tabungan",
    ],
}
