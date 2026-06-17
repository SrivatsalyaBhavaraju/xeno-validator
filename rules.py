"""
rules.py — all validation configuration lives here, so rules are data, not hard-coded logic.
Everything in this file is overridable from the UI at runtime.
"""

# Country phone rules: ISO alpha-2 code -> list of acceptable NATIONAL digit lengths.
# This directly implements the brief's "configurable country codes" requirement.
DEFAULT_COUNTRY_PHONE_RULES = {
    "IN": [10],        # India
    "SG": [8],         # Singapore
    "US": [10],        # United States
    "GB": [10, 11],    # United Kingdom
    "AU": [9],         # Australia
    "AE": [9],         # United Arab Emirates
    "DE": [10, 11],    # Germany
    "JP": [10, 11],    # Japan
}

# Map common country names (and ISO codes) to ISO alpha-2, used both for the
# config lookup above and as the region hint for the phonenumbers library.
COUNTRY_NAME_TO_ISO = {
    "india": "IN", "in": "IN",
    "singapore": "SG", "sg": "SG",
    "united states": "US", "usa": "US", "us": "US", "u.s.": "US",
    "united kingdom": "GB", "uk": "GB", "gb": "GB", "england": "GB", "britain": "GB",
    "australia": "AU", "au": "AU",
    "united arab emirates": "AE", "uae": "AE", "ae": "AE",
    "germany": "DE", "de": "DE",
    "japan": "JP", "jp": "JP",
    "brazil": "BR", "br": "BR",
    "france": "FR", "fr": "FR",
    "canada": "CA", "ca": "CA",
}

# Date/time validation is strict: a value is valid only if it matches one of these.
ALLOWED_DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y",
    "%m/%d/%Y",
]

# Fields that must be present and non-empty for a row to be valid.
REQUIRED_COLUMNS = ["order_id", "order_datetime", "phone", "country", "amount", "payment_mode"]

# Allowed payment modes (compared case-insensitively).
ALLOWED_PAYMENT_MODES = {
    "credit_card", "debit_card", "upi", "netbanking",
    "cash", "paypal", "wallet", "cod",
}

# Default rows-per-file when splitting large outputs.
DEFAULT_CHUNK_SIZE = 100

# Logical roles the engine cares about -> default column name in the dataset.
# The AI/auto-detect step (Step 2) fills this in for arbitrary datasets.
DEFAULT_COLUMN_MAP = {
    "order_id": "order_id",
    "datetime": "order_datetime",
    "phone": "phone",
    "country": "country",
    "amount": "amount",
    "payment_mode": "payment_mode",
}


# Header synonyms used to auto-detect which column plays which role.
# Detection is case-insensitive and matches on normalized header text.
COLUMN_SYNONYMS = {
    "order_id":     ["order_id", "orderid", "order no", "order number", "transaction_id", "txn_id", "order"],
    "datetime":     ["order_datetime", "order_date", "datetime", "date", "timestamp", "created_at", "purchase_date", "order time"],
    "phone":        ["phone", "phone_number", "mobile", "mobile_number", "contact", "contact_number", "tel"],
    "country":      ["country", "country_code", "nation", "region"],
    "amount":       ["amount", "total", "total_amount", "order_amount", "price", "value", "grand_total"],
    "payment_mode": ["payment_mode", "payment", "payment_method", "pay_mode", "mode_of_payment", "payment type"],
}
