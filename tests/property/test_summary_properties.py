"""Property-based tests for SummaryService monthly summary computations."""

import sqlite3
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from unittest.mock import MagicMock

from hypothesis import given, settings
from hypothesis.strategies import (
    composite,
    decimals,
    integers,
    lists,
    sampled_from,
)

from src.models.transaction import Transaction
from src.repositories.category_repository import CategoryRepository
from src.repositories.database_manager import DatabaseManager
from src.repositories.transaction_repository import TransactionRepository
from src.services.summary_service import SummaryService


# --- Strategies ---

# Valid expense amounts: 0.01 to 999999999.99 with 2 decimal places
valid_amounts = decimals(
    min_value=Decimal("0.01"),
    max_value=Decimal("999999999.99"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Categories to use in tests (subset of defaults)
EXPENSE_CATEGORIES = ["Groceries", "Rent", "Utilities", "Transport", "Entertainment", "Healthcare", "Other"]


@composite
def expense_transactions(draw, min_size=1, max_size=20):
    """Generate a list of expense transactions across multiple categories.

    Each transaction has a valid amount and a category drawn from the default set.
    All transactions are in January 2025 for simplicity.
    """
    num_transactions = draw(integers(min_value=min_size, max_value=max_size))
    transactions = []
    for i in range(num_transactions):
        amount = draw(valid_amounts)
        category = draw(sampled_from(EXPENSE_CATEGORIES))
        day = draw(integers(min_value=1, max_value=28))
        transactions.append({
            "amount": amount,
            "category": category,
            "day": day,
        })
    return transactions


# --- Helpers ---

def _setup_db():
    """Create an in-memory database with schema and default categories."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row

    conn.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            is_default INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            amount TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
            description TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category_id)")

    default_categories = [
        "Salary", "Groceries", "Rent", "Utilities",
        "Transport", "Entertainment", "Healthcare", "Other",
    ]
    for name in default_categories:
        conn.execute(
            "INSERT INTO categories (name, is_default) VALUES (?, 1)", (name,)
        )
    conn.commit()
    return conn


def _get_category_ids(conn):
    """Return a dict mapping category name -> id."""
    rows = conn.execute("SELECT id, name FROM categories").fetchall()
    return {row["name"]: row["id"] for row in rows}


def _create_services(conn):
    """Create SummaryService backed by the given connection."""
    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = conn

    transaction_repo = TransactionRepository(db_manager)
    category_repo = CategoryRepository(db_manager)
    summary_service = SummaryService(transaction_repo, category_repo)

    return summary_service


# Feature: monthly-finance-tracker, Property 12: Category breakdown correctness
class TestCategoryBreakdownCorrectness:
    """Property 12: Category breakdown correctness.

    For any set of expense transactions in a month across multiple categories,
    the category breakdown should:
    (a) include only categories that have at least one expense in that month,
    (b) show each category's total equal to the sum of its expense amounts,
    (c) show each category's percentage equal to (category_total / total_expenses) * 100
        rounded to 1 decimal place,
    (d) be sorted by total amount in descending order.

    **Validates: Requirements 6.1, 6.2**
    """

    @given(txn_data=expense_transactions(min_size=1, max_size=20))
    @settings(max_examples=100)
    def test_breakdown_includes_only_categories_with_expenses(self, txn_data):
        """Breakdown includes only categories that have at least one expense."""
        conn = _setup_db()
        try:
            category_ids = _get_category_ids(conn)
            summary_service = _create_services(conn)

            # Insert expense transactions
            for txn in txn_data:
                cat_id = category_ids[txn["category"]]
                txn_date = date(2025, 1, txn["day"]).isoformat()
                conn.execute(
                    "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
                    (txn_date, str(txn["amount"]), cat_id, "expense", "test"),
                )
            conn.commit()

            summary = summary_service.get_monthly_summary(2025, 1)

            # Determine which categories actually have expenses
            categories_with_expenses = set(txn["category"] for txn in txn_data)
            breakdown_categories = set(cb.category_name for cb in summary.category_breakdown)

            assert breakdown_categories == categories_with_expenses, (
                f"Expected categories {categories_with_expenses}, got {breakdown_categories}"
            )
        finally:
            conn.close()

    @given(txn_data=expense_transactions(min_size=1, max_size=20))
    @settings(max_examples=100)
    def test_breakdown_totals_match_sum_of_expenses_per_category(self, txn_data):
        """Each category's total equals the sum of its expense amounts."""
        conn = _setup_db()
        try:
            category_ids = _get_category_ids(conn)
            summary_service = _create_services(conn)

            # Insert expense transactions
            for txn in txn_data:
                cat_id = category_ids[txn["category"]]
                txn_date = date(2025, 1, txn["day"]).isoformat()
                conn.execute(
                    "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
                    (txn_date, str(txn["amount"]), cat_id, "expense", "test"),
                )
            conn.commit()

            summary = summary_service.get_monthly_summary(2025, 1)

            # Compute expected totals per category
            expected_totals: dict[str, Decimal] = {}
            for txn in txn_data:
                cat_name = txn["category"]
                expected_totals[cat_name] = expected_totals.get(cat_name, Decimal("0")) + txn["amount"]

            # Verify each breakdown entry matches expected total
            for cb in summary.category_breakdown:
                assert cb.category_name in expected_totals, (
                    f"Unexpected category '{cb.category_name}' in breakdown"
                )
                assert cb.total_amount == expected_totals[cb.category_name], (
                    f"Category '{cb.category_name}': expected total {expected_totals[cb.category_name]}, "
                    f"got {cb.total_amount}"
                )
        finally:
            conn.close()

    @given(txn_data=expense_transactions(min_size=1, max_size=20))
    @settings(max_examples=100)
    def test_breakdown_percentages_are_correct(self, txn_data):
        """Each category's percentage = (category_total / total_expenses) * 100 rounded to 1 decimal."""
        conn = _setup_db()
        try:
            category_ids = _get_category_ids(conn)
            summary_service = _create_services(conn)

            # Insert expense transactions
            for txn in txn_data:
                cat_id = category_ids[txn["category"]]
                txn_date = date(2025, 1, txn["day"]).isoformat()
                conn.execute(
                    "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
                    (txn_date, str(txn["amount"]), cat_id, "expense", "test"),
                )
            conn.commit()

            summary = summary_service.get_monthly_summary(2025, 1)

            # Compute expected totals per category
            expected_totals: dict[str, Decimal] = {}
            for txn in txn_data:
                cat_name = txn["category"]
                expected_totals[cat_name] = expected_totals.get(cat_name, Decimal("0")) + txn["amount"]

            total_expenses = sum(expected_totals.values())

            # Verify percentages
            for cb in summary.category_breakdown:
                expected_percentage = (
                    expected_totals[cb.category_name] / total_expenses * Decimal("100")
                ).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                assert cb.percentage == expected_percentage, (
                    f"Category '{cb.category_name}': expected percentage {expected_percentage}, "
                    f"got {cb.percentage}"
                )
        finally:
            conn.close()

    @given(txn_data=expense_transactions(min_size=2, max_size=20))
    @settings(max_examples=100)
    def test_breakdown_sorted_by_amount_descending(self, txn_data):
        """Breakdown is sorted by total amount in descending order."""
        conn = _setup_db()
        try:
            category_ids = _get_category_ids(conn)
            summary_service = _create_services(conn)

            # Insert expense transactions
            for txn in txn_data:
                cat_id = category_ids[txn["category"]]
                txn_date = date(2025, 1, txn["day"]).isoformat()
                conn.execute(
                    "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
                    (txn_date, str(txn["amount"]), cat_id, "expense", "test"),
                )
            conn.commit()

            summary = summary_service.get_monthly_summary(2025, 1)

            # Verify descending order by total_amount
            amounts = [cb.total_amount for cb in summary.category_breakdown]
            for i in range(len(amounts) - 1):
                assert amounts[i] >= amounts[i + 1], (
                    f"Breakdown not sorted descending: {amounts[i]} < {amounts[i + 1]} "
                    f"at positions {i} and {i + 1}"
                )
        finally:
            conn.close()


# --- Strategies for Property 4 ---

transaction_types = sampled_from(["income", "expense"])


@composite
def mixed_transaction_list(draw):
    """Generate a list of mixed income/expense transactions in January 2025."""
    category_ids = list(range(1, 9))

    txns = draw(lists(
        integers(min_value=1, max_value=28).flatmap(
            lambda day: valid_amounts.flatmap(
                lambda amount: transaction_types.flatmap(
                    lambda txn_type: sampled_from(category_ids).map(
                        lambda cat_id: Transaction(
                            id=None,
                            date=date(2025, 1, day),
                            amount=amount,
                            category_id=cat_id,
                            type=txn_type,
                            description="test",
                        )
                    )
                )
            )
        ),
        min_size=0,
        max_size=20,
    ))
    return txns


# Feature: monthly-finance-tracker, Property 4: Monthly summary totals correctness
class TestMonthlySummaryTotalsCorrectness:
    """Property 4: Monthly summary totals correctness.

    For any list of transactions in a given month, the computed monthly summary
    should satisfy:
    - total_income equals the sum of all amounts where type is "income"
    - total_expenses equals the sum of all amounts where type is "expense"
    - net_balance equals total_income - total_expenses

    **Validates: Requirements 2.1**
    """

    @given(transactions=mixed_transaction_list())
    @settings(max_examples=100)
    def test_monthly_summary_totals_match_manual_computation(
        self, transactions: list[Transaction]
    ) -> None:
        """For any set of transactions, summary totals match manual sums."""
        conn = _setup_db()

        try:
            summary_service = _create_services(conn)

            # Insert all transactions into the database for January 2025
            for txn in transactions:
                conn.execute(
                    """INSERT INTO transactions (date, amount, category_id, type, description)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        txn.date.isoformat(),
                        str(txn.amount),
                        txn.category_id,
                        txn.type,
                        txn.description,
                    ),
                )
            conn.commit()

            # Get the monthly summary via the service
            summary = summary_service.get_monthly_summary(2025, 1)

            # Manually compute expected totals
            expected_income = sum(
                (txn.amount for txn in transactions if txn.type == "income"),
                Decimal("0"),
            )
            expected_expenses = sum(
                (txn.amount for txn in transactions if txn.type == "expense"),
                Decimal("0"),
            )
            expected_net = expected_income - expected_expenses

            # Verify totals
            assert summary.total_income == expected_income, (
                f"Income mismatch: got {summary.total_income}, expected {expected_income}"
            )
            assert summary.total_expenses == expected_expenses, (
                f"Expenses mismatch: got {summary.total_expenses}, expected {expected_expenses}"
            )
            assert summary.net_balance == expected_net, (
                f"Net balance mismatch: got {summary.net_balance}, expected {expected_net}"
            )
        finally:
            conn.close()
