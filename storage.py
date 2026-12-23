import re
import sqlite3
import unicodedata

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


def normalize_merchant(merchant: str) -> str:
    merchant = unicodedata.normalize("NFKC", merchant)
    return " ".join(merchant.casefold().split())


def migrate():
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")

        columns = {
            row["name"]
            for row in db.execute(
                "PRAGMA table_info(transactions)"
            )
        }

        new_columns = {
            "category": "TEXT NOT NULL DEFAULT 'uncategorized'",
            "classification_status": "TEXT NOT NULL DEFAULT 'pending'",
            "merchant_key": "TEXT",
            "amount_minor": "INTEGER",
            "currency": "TEXT",
            "expense_date": "TEXT",
            "source": "TEXT NOT NULL DEFAULT 'apple_pay'",
            "recurring_id": "INTEGER",
            "recurring_period": "TEXT",
        }

        for name, definition in new_columns.items():
            if name not in columns:
                db.execute(
                    f"ALTER TABLE transactions "
                    f"ADD COLUMN {name} {definition}"
                )

        db.execute("""
            CREATE TABLE IF NOT EXISTS merchants (
                merchant_key TEXT PRIMARY KEY,
                merchant_name TEXT NOT NULL,
                category TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 0
            )
        """)
        rows = db.execute("""
            SELECT id, amount_raw, received_at
            FROM transactions
            WHERE expense_date IS NULL
        """).fetchall()

        for row in rows:
            amount, currency = normalize_amount(
                row["amount_raw"]
            )

            expense_date = datetime.fromisoformat(
                row["received_at"]
            ).astimezone(TZ).date().isoformat()

            db.execute("""
                UPDATE transactions
                SET amount_minor = ?,
                    currency = ?,
                    expense_date = ?
                WHERE id = ?
            """, (
                amount,
                currency,
                expense_date,
                row["id"],
            ))
            db.execute("""
                CREATE TABLE IF NOT EXISTS recurring_expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner TEXT NOT NULL,
                    merchant TEXT NOT NULL,
                    amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                    category TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1
                )
            """)

            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS recurring_unique
                ON transactions(recurring_id, recurring_period)
            """)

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