"""Unit tests for TransactionRepository."""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from src.models.transaction import Transaction
from src.repositories.database_manager import DatabaseManager
from src.repositories.transaction_repository import TransactionRepository


@pytest.fixture
def transaction_repo(seeded_db):
    """Create a TransactionRepository backed by the seeded in-memory database."""
    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = seeded_db
    return TransactionRepository(db_manager)


@pytest.fixture
def salary_category_id(seeded_db):
    """Get the ID of the Salary category."""
    row = seeded_db.execute(
        "SELECT id FROM categories WHERE name = 'Salary'"
    ).fetchone()
    return row["id"]


@pytest.fixture
def groceries_category_id(seeded_db):
    """Get the ID of the Groceries category."""
    row = seeded_db.execute(
        "SELECT id FROM categories WHERE name = 'Groceries'"
    ).fetchone()
    return row["id"]


@pytest.fixture
def other_category_id(seeded_db):
    """Get the ID of the Other category."""
    row = seeded_db.execute(
        "SELECT id FROM categories WHERE name = 'Other'"
    ).fetchone()
    return row["id"]


class TestInsert:
    def test_insert_returns_id(self, transaction_repo, salary_category_id):
        txn = Transaction(
            id=None,
            date=date(2025, 3, 15),
            amount=Decimal("1500.00"),
            category_id=salary_category_id,
            type="income",
            description="March salary",
        )
        txn_id = transaction_repo.insert(txn)
        assert txn_id is not None
        assert txn_id > 0

    def test_insert_persists_transaction(self, transaction_repo, seeded_db, salary_category_id):
        txn = Transaction(
            id=None,
            date=date(2025, 3, 15),
            amount=Decimal("1500.00"),
            category_id=salary_category_id,
            type="income",
            description="March salary",
        )
        txn_id = transaction_repo.insert(txn)

        row = seeded_db.execute(
            "SELECT * FROM transactions WHERE id = ?", (txn_id,)
        ).fetchone()
        assert row["date"] == "2025-03-15"
        assert row["amount"] == "1500.00"
        assert row["category_id"] == salary_category_id
        assert row["type"] == "income"
        assert row["description"] == "March salary"

    def test_insert_stores_amount_as_text(self, transaction_repo, seeded_db, salary_category_id):
        txn = Transaction(
            id=None,
            date=date(2025, 1, 1),
            amount=Decimal("0.01"),
            category_id=salary_category_id,
            type="income",
            description="",
        )
        txn_id = transaction_repo.insert(txn)

        row = seeded_db.execute(
            "SELECT amount FROM transactions WHERE id = ?", (txn_id,)
        ).fetchone()
        # Amount stored as text to preserve Decimal precision
        assert row["amount"] == "0.01"
        assert isinstance(row["amount"], str)


class TestUpdate:
    def test_update_modifies_fields(self, transaction_repo, seeded_db, salary_category_id, groceries_category_id):
        # Insert first
        txn = Transaction(
            id=None,
            date=date(2025, 3, 15),
            amount=Decimal("1500.00"),
            category_id=salary_category_id,
            type="income",
            description="Original",
        )
        txn_id = transaction_repo.insert(txn)

        # Update
        updated_txn = Transaction(
            id=txn_id,
            date=date(2025, 3, 20),
            amount=Decimal("2000.00"),
            category_id=groceries_category_id,
            type="expense",
            description="Updated",
        )
        transaction_repo.update(updated_txn)

        row = seeded_db.execute(
            "SELECT * FROM transactions WHERE id = ?", (txn_id,)
        ).fetchone()
        assert row["date"] == "2025-03-20"
        assert row["amount"] == "2000.00"
        assert row["category_id"] == groceries_category_id
        assert row["type"] == "expense"
        assert row["description"] == "Updated"


class TestDelete:
    def test_delete_removes_transaction(self, transaction_repo, seeded_db, salary_category_id):
        txn = Transaction(
            id=None,
            date=date(2025, 3, 15),
            amount=Decimal("1500.00"),
            category_id=salary_category_id,
            type="income",
            description="To delete",
        )
        txn_id = transaction_repo.insert(txn)

        transaction_repo.delete(txn_id)

        row = seeded_db.execute(
            "SELECT * FROM transactions WHERE id = ?", (txn_id,)
        ).fetchone()
        assert row is None


class TestFindByMonth:
    def test_find_by_month_returns_correct_transactions(self, transaction_repo, salary_category_id):
        # Insert transactions in different months
        jan_txn = Transaction(
            id=None,
            date=date(2025, 1, 15),
            amount=Decimal("100.00"),
            category_id=salary_category_id,
            type="income",
            description="January",
        )
        feb_txn = Transaction(
            id=None,
            date=date(2025, 2, 10),
            amount=Decimal("200.00"),
            category_id=salary_category_id,
            type="income",
            description="February",
        )
        transaction_repo.insert(jan_txn)
        transaction_repo.insert(feb_txn)

        results = transaction_repo.find_by_month(2025, 1)
        assert len(results) == 1
        assert results[0].description == "January"

    def test_find_by_month_sorted_by_date_descending(self, transaction_repo, salary_category_id):
        dates_to_insert = [date(2025, 3, 5), date(2025, 3, 20), date(2025, 3, 10)]
        for d in dates_to_insert:
            txn = Transaction(
                id=None,
                date=d,
                amount=Decimal("100.00"),
                category_id=salary_category_id,
                type="income",
                description=f"Day {d.day}",
            )
            transaction_repo.insert(txn)

        results = transaction_repo.find_by_month(2025, 3)
        assert len(results) == 3
        assert results[0].date == date(2025, 3, 20)
        assert results[1].date == date(2025, 3, 10)
        assert results[2].date == date(2025, 3, 5)

    def test_find_by_month_empty_month(self, transaction_repo):
        results = transaction_repo.find_by_month(2025, 6)
        assert results == []

    def test_find_by_month_converts_amount_to_decimal(self, transaction_repo, salary_category_id):
        txn = Transaction(
            id=None,
            date=date(2025, 4, 1),
            amount=Decimal("1234.56"),
            category_id=salary_category_id,
            type="income",
            description="",
        )
        transaction_repo.insert(txn)

        results = transaction_repo.find_by_month(2025, 4)
        assert len(results) == 1
        assert results[0].amount == Decimal("1234.56")
        assert isinstance(results[0].amount, Decimal)


class TestCountByCategory:
    def test_count_by_category_returns_correct_count(self, transaction_repo, salary_category_id):
        for i in range(3):
            txn = Transaction(
                id=None,
                date=date(2025, 1, i + 1),
                amount=Decimal("100.00"),
                category_id=salary_category_id,
                type="income",
                description=f"Txn {i}",
            )
            transaction_repo.insert(txn)

        count = transaction_repo.count_by_category(salary_category_id)
        assert count == 3

    def test_count_by_category_zero_when_none(self, transaction_repo, groceries_category_id):
        count = transaction_repo.count_by_category(groceries_category_id)
        assert count == 0


class TestReassignCategory:
    def test_reassign_category_moves_transactions(
        self, transaction_repo, seeded_db, salary_category_id, other_category_id
    ):
        # Insert transactions under Salary
        for i in range(2):
            txn = Transaction(
                id=None,
                date=date(2025, 1, i + 1),
                amount=Decimal("100.00"),
                category_id=salary_category_id,
                type="income",
                description=f"Txn {i}",
            )
            transaction_repo.insert(txn)

        # Reassign from Salary to Other
        transaction_repo.reassign_category(salary_category_id, other_category_id)

        # Verify no transactions remain under Salary
        count_salary = transaction_repo.count_by_category(salary_category_id)
        assert count_salary == 0

        # Verify transactions moved to Other
        count_other = transaction_repo.count_by_category(other_category_id)
        assert count_other == 2
