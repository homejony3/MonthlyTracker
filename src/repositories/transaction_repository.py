"""Repository for transaction CRUD operations."""

from datetime import date
from decimal import Decimal

from src.models.transaction import Transaction
from src.repositories.database_manager import DatabaseManager


class TransactionRepository:
    """CRUD operations for transactions."""

    def __init__(self, db_manager: DatabaseManager):
        self._db_manager = db_manager

    def insert(self, transaction: Transaction) -> int:
        """Insert a transaction, return its ID."""
        conn = self._db_manager.get_connection()
        cursor = conn.execute(
            """INSERT INTO transactions (date, amount, category_id, type, description)
               VALUES (?, ?, ?, ?, ?)""",
            (
                transaction.date.isoformat(),
                str(transaction.amount),
                transaction.category_id,
                transaction.type,
                transaction.description,
            ),
        )
        conn.commit()
        return cursor.lastrowid

    def update(self, transaction: Transaction) -> None:
        """Update an existing transaction."""
        conn = self._db_manager.get_connection()
        conn.execute(
            """UPDATE transactions
               SET date = ?, amount = ?, category_id = ?, type = ?, description = ?
               WHERE id = ?""",
            (
                transaction.date.isoformat(),
                str(transaction.amount),
                transaction.category_id,
                transaction.type,
                transaction.description,
                transaction.id,
            ),
        )
        conn.commit()

    def delete(self, transaction_id: int) -> None:
        """Delete a transaction by ID."""
        conn = self._db_manager.get_connection()
        conn.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        conn.commit()

    def find_by_month(self, year: int, month: int) -> list[Transaction]:
        """Return all transactions for a given month, sorted by date descending."""
        conn = self._db_manager.get_connection()
        # Build date range for the month: YYYY-MM-01 to YYYY-MM-31
        # Using string comparison with ISO dates works correctly
        start = f"{year:04d}-{month:02d}-01"
        end = f"{year:04d}-{month:02d}-31"

        rows = conn.execute(
            """SELECT id, date, amount, category_id, type, description
               FROM transactions
               WHERE date >= ? AND date <= ?
               ORDER BY date DESC""",
            (start, end),
        ).fetchall()

        return [self._row_to_transaction(row) for row in rows]

    def count_by_category(self, category_id: int) -> int:
        """Count transactions associated with a category."""
        conn = self._db_manager.get_connection()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM transactions WHERE category_id = ?",
            (category_id,),
        ).fetchone()
        return row["cnt"]

    def reassign_category(self, from_category_id: int, to_category_id: int) -> None:
        """Reassign all transactions from one category to another."""
        conn = self._db_manager.get_connection()
        conn.execute(
            "UPDATE transactions SET category_id = ? WHERE category_id = ?",
            (to_category_id, from_category_id),
        )
        conn.commit()

    def _row_to_transaction(self, row) -> Transaction:
        """Convert a database row to a Transaction domain object."""
        return Transaction(
            id=row["id"],
            date=date.fromisoformat(row["date"]),
            amount=Decimal(row["amount"]),
            category_id=row["category_id"],
            type=row["type"],
            description=row["description"],
        )
