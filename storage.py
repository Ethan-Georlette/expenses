import re
import sqlite3

from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo


DB_PATH = "/data/expenses.db"
TZ = ZoneInfo("Asia/Jerusalem")

CATEGORIES = {
    "housing",
    "groceries",
    "restaurants",
    "transport",
    "bills",
    "shopping",
    "health",
    "entertainment",
    "subscriptions",
    "travel",
    "other",
    "uncategorized",
}


def connect():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def normalize_amount(raw):
    raw = raw.replace("\u200f", "").replace("\u200e", "")

    if "₪" not in raw:
        return None, None

    value = raw.replace("₪", "").strip()

    pattern = r"-?(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3}){1,3})(?:\.[0-9]{1,2})?"

    if not re.fullmatch(pattern, value):
        return None, "ILS"

    amount = Decimal(value.replace(",", ""))

    return int(amount * 100), "ILS"


def classify(merchant):
    merchant = merchant.lower()

    rules = {
        "supersal": "groceries",
        "shufersal": "groceries",
        "שופרסל": "groceries",
        "רמי לוי": "groceries",
        "wolt": "restaurants",
        "ten bis": "restaurants",
        "netflix": "subscriptions",
        "spotify": "subscriptions",
    }

    for keyword, category in rules.items():
        if keyword in merchant:
            return category

    return "uncategorized"