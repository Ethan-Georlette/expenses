from calendar import monthrange
from contextlib import closing
from datetime import date, datetime, timezone
from decimal import Decimal

from storage import connect, TZ


def generate_recurring_expenses():
    today = datetime.now(TZ).date()
    inserted = 0

    with closing(connect()) as db, db:
        rules = db.execute("""
            SELECT *
            FROM recurring_expenses
            WHERE active = 1
        """).fetchall()

        for rule in rules:
            start = date.fromisoformat(rule["start_date"])
            month = start.replace(day=1)

            while month <= today:

                last_day = monthrange(
                    month.year,
                    month.month,
                )[1]

                due = month.replace(
                    day=min(start.day, last_day)
                )

                if start <= due <= today:

                    amount = Decimal(rule["amount_minor"]) / 100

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
                            classification_status,
                            recurring_id,
                            recurring_period
                        )
                        VALUES (
                            ?, ?, ?, 'unknown', ?, ?,
                            'ILS', ?, 'recurring', ?,
                            'classified', ?, ?
                        )
                        ON CONFLICT(recurring_id, recurring_period)
                        DO NOTHING
                    """, (
                        rule["owner"],
                        f"₪{amount:.2f}",
                        rule["merchant"],
                        datetime.now(timezone.utc).isoformat(),
                        rule["amount_minor"],
                        due.isoformat(),
                        rule["category"],
                        rule["id"],
                        due.strftime("%Y-%m"),
                    ))

                    inserted += cursor.rowcount

                month = date(
                    month.year + (month.month == 12),
                    month.month % 12 + 1,
                    1,
                )

    print(f"Created {inserted} recurring expenses")


if __name__ == "__main__":
    generate_recurring_expenses()