"""Repository for recurring transaction CRUD operations."""

from decimal import Decimal

from src.models.recurring import RecurringTransaction
from src.repositories.database_manager import DatabaseManager


class RecurringRepository:
    """CRUD operations for recurring transactions."""

    def __init__(self, db_manager: DatabaseManager):
        self._db_manager = db_manager

    def insert(self, recurring: RecurringTransaction) -> int:
        """Insert a recurring transaction, return its ID."""
        conn = self._db_manager.get_connection()
        cursor = conn.execute(
            """INSERT INTO recurring_transactions (name, amount, category_id, type, day_of_month, frequency_months, is_active)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                recurring.name,
                str(recurring.amount),
                recurring.category_id,
                recurring.type,
                recurring.day_of_month,
                recurring.frequency_months,
                1 if recurring.is_active else 0,
            ),
        )
        conn.commit()
        return cursor.lastrowid

    def update(self, recurring: RecurringTransaction) -> None:
        """Update an existing recurring transaction."""
        conn = self._db_manager.get_connection()
        conn.execute(
            """UPDATE recurring_transactions
               SET name = ?, amount = ?, category_id = ?, type = ?, day_of_month = ?, frequency_months = ?, is_active = ?
               WHERE id = ?""",
            (
                recurring.name,
                str(recurring.amount),
                recurring.category_id,
                recurring.type,
                recurring.day_of_month,
                recurring.frequency_months,
                1 if recurring.is_active else 0,
                recurring.id,
            ),
        )
        conn.commit()

    def delete(self, recurring_id: int) -> None:
        """Delete a recurring transaction by ID."""
        conn = self._db_manager.get_connection()
        conn.execute("DELETE FROM recurring_transactions WHERE id = ?", (recurring_id,))
        conn.commit()

    def find_all(self) -> list[RecurringTransaction]:
        """Return all recurring transactions sorted by name."""
        conn = self._db_manager.get_connection()
        rows = conn.execute(
            "SELECT id, name, amount, category_id, type, day_of_month, frequency_months, is_active "
            "FROM recurring_transactions ORDER BY name"
        ).fetchall()
        return [self._row_to_recurring(row) for row in rows]

    def find_active(self) -> list[RecurringTransaction]:
        """Return all active recurring transactions."""
        conn = self._db_manager.get_connection()
        rows = conn.execute(
            "SELECT id, name, amount, category_id, type, day_of_month, frequency_months, is_active "
            "FROM recurring_transactions WHERE is_active = 1 ORDER BY day_of_month"
        ).fetchall()
        return [self._row_to_recurring(row) for row in rows]

    def _row_to_recurring(self, row) -> RecurringTransaction:
        """Convert a database row to a RecurringTransaction."""
        return RecurringTransaction(
            id=row["id"],
            name=row["name"],
            amount=Decimal(row["amount"]),
            category_id=row["category_id"],
            type=row["type"],
            day_of_month=row["day_of_month"],
            frequency_months=row["frequency_months"],
            is_active=bool(row["is_active"]),
        )
