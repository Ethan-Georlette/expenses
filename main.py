import os
import hashlib
import secrets
import sqlite3

from contextlib import closing
from datetime import datetime, timezone
from typing import Annotated
from storage import migrate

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
    card: str = Field(default="unknown", min_length=1, max_length=80)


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
    received_at = datetime.now(timezone.utc).isoformat()

    with closing(sqlite3.connect(DB_PATH)) as db:
        cursor = db.execute(
            """
            INSERT INTO transactions (
                owner,
                amount_raw,
                merchant,
                card,
                received_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                owner,
                transaction.amount_raw,
                transaction.merchant,
                transaction.card,
                received_at,
            ),
        )

        db.commit()
        transaction_id = cursor.lastrowid

    return {
        "status": "success",
        "transaction_id": transaction_id,
    }