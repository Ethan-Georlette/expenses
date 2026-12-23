import os
import hashlib
import secrets
import sqlite3

from contextlib import closing
from datetime import datetime, timezone, date
from typing import Annotated, Literal
from storage import (
    migrate,
    connect,
    normalize_amount,
    TZ,
)
from categories import Category

from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel, Field, ConfigDict


app = FastAPI(
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

DB_PATH = "/data/expenses.db"


API_KEY_HASHES = {
    "ethan": os.environ["ETHAN_KEY_HASH"],
    "orr": os.environ["ORR_KEY_HASH"],
}


class Transaction(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    amount_raw: str = Field(min_length=1, max_length=80)
    merchant: str = Field(min_length=1, max_length=255)
    card: str = Field(default="unknown", max_length=80)

    source: Literal["apple_pay", "manual"] = "apple_pay"
    category: Category | None = None
    expense_date: date | None = None


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL,
                amount_raw TEXT NOT NULL,
                merchant TEXT NOT NULL,
                card TEXT NOT NULL,
                received_at TEXT NOT NULL
            )
        """)

        db.commit()


init_db()
migrate()


def authenticate(
    api_key: Annotated[
        str | None,
        Header(alias="X-API-Key")
    ] = None,
):
    if not api_key or len(api_key) != 64:
        raise HTTPException(
            status_code=401,
            detail="Invalid API key",
        )

    key_hash = hashlib.sha256(
        api_key.encode()
    ).hexdigest()

    for user, stored_hash in API_KEY_HASHES.items():
        if secrets.compare_digest(key_hash, stored_hash):
            return user

    raise HTTPException(
        status_code=401,
        detail="Invalid API key",
    )


@app.post("/transactions", status_code=201)
def create_transaction(
    transaction: Transaction,
    owner: Annotated[str, Depends(authenticate)],
):
    amount, currency = normalize_amount(
        transaction.amount_raw
    )

    if transaction.source == "manual":
        if transaction.category is None:
            raise HTTPException(
                status_code=422,
                detail="Manual expenses require a category",
            )

        if amount is None:
            raise HTTPException(
                status_code=422,
                detail="Invalid ILS amount",
            )

        category = transaction.category.value
        status = "classified"

    else:
        category = "uncategorized"
        status = "pending"

    received_at = datetime.now(timezone.utc).isoformat()

    expense_date = (
        transaction.expense_date
        or datetime.now(TZ).date()
    ).isoformat()

    with closing(connect()) as db, db:
        cursor = db.execute("""
            INSERT INTO transactions (
                owner,
                amount_raw,
                merchant,
                card,
                received_at,
                amount_minor,
                currency,
                expense_date,
                source,
                category,
                classification_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            owner,
            transaction.amount_raw,
            transaction.merchant,
            transaction.card,
            received_at,
            amount,
            currency,
            expense_date,
            transaction.source,
            category,
            status,
        ))

        transaction_id = cursor.lastrowid

    return {
        "status": "success",
        "transaction_id": transaction_id,
    }