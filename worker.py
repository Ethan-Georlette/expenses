import time
import logging

from contextlib import closing

from classifier import classify_expense
from storage import connect, normalize_merchant


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def process_transaction() -> bool:
    with closing(connect()) as db:
        transaction = db.execute("""
            SELECT id, merchant
            FROM transactions
            WHERE classification_status = 'pending'
            ORDER BY id
            LIMIT 1
        """).fetchone()

        if transaction is None:
            return False

        merchant = transaction["merchant"]
        key = normalize_merchant(merchant)

        cached = db.execute("""
            SELECT category, verified
            FROM merchants
            WHERE merchant_key = ?
        """, (key,)).fetchone()

    # No database lock during AI processing.
    prediction = None

    if cached is None:
        prediction = classify_expense(merchant).value

    with closing(connect()) as db, db:
        if prediction is not None:
            db.execute("""
                INSERT INTO merchants (
                    merchant_key,
                    merchant_name,
                    category
                )
                VALUES (?, ?, ?)
                ON CONFLICT(merchant_key) DO NOTHING
            """, (key, merchant, prediction))

        result = db.execute("""
            SELECT category, verified
            FROM merchants
            WHERE merchant_key = ?
        """, (key,)).fetchone()

        status = (
            "classified"
            if result["verified"]
            else "review"
        )

        db.execute("""
            UPDATE transactions
            SET category = ?,
                classification_status = ?,
                merchant_key = ?
            WHERE id = ?
              AND classification_status = 'pending'
        """, (
            result["category"],
            status,
            key,
            transaction["id"],
        ))

    logger.info(
        "Transaction %s classified as %s",
        transaction["id"],
        result["category"],
    )

    return True


if __name__ == "__main__":
    logger.info("Classification worker started")

    while True:
        try:
            if not process_transaction():
                time.sleep(10)

        except Exception:
            logger.exception("Classification failed")
            time.sleep(30)