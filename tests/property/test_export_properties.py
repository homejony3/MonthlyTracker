"""Property-based tests for CSV export correctness."""

import os
import re
import tempfile
from datetime import date
from decimal import Decimal

from hypothesis import given, settings, assume
from hypothesis.strategies import (
    composite,
    dates,
    decimals,
    integers,
    lists,
    sampled_from,
    text,
)

from src.models.transaction import Transaction
from src.repositories.category_repository import CategoryRepository
from src.repositories.database_manager import DatabaseManager
from src.repositories.transaction_repository import TransactionRepository
from src.services.export_service import ExportService


# Strategies for generating valid transactions
valid_amounts = decimals(
    min_value=Decimal("0.01"),
    max_value=Decimal("999999999.99"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

valid_types = sampled_from(["income", "expense"])

# Descriptions that don't contain semicolons or newlines (to avoid CSV parsing issues)
valid_descriptions = text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ",
    min_size=0,
    max_size=50,
)


@composite
def transaction_for_month(draw, year: int = 2025, month: int = 3):
    """Generate a valid transaction within a specific month."""
    # Generate a day within the month
    day = draw(integers(min_value=1, max_value=28))
    txn_date = date(year, month, day)
    amount = draw(valid_amounts)
    txn_type = draw(valid_types)
    description = draw(valid_descriptions)
    # Category ID will be assigned from seeded categories (1-8)
    category_id = draw(integers(min_value=1, max_value=8))

    return Transaction(
        id=None,
        date=txn_date,
        amount=amount,
        category_id=category_id,
        type=txn_type,
        description=description,
    )


@composite
def non_empty_transaction_list(draw):
    """Generate a non-empty list of transactions within the same month."""
    txns = draw(lists(transaction_for_month(), min_size=1, max_size=20))
    return txns


def _setup_db_and_export(transactions: list[Transaction]):
    """Set up an in-memory database with categories and transactions, then export to CSV.

    Returns the CSV content as a string.
    """
    # Create a temporary database
    db_path = ":memory:"
    db_manager = DatabaseManager(db_path)
    # Manually initialize with in-memory connection
    import sqlite3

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
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category_id)"
    )

    # Seed default categories
    default_categories = [
        "Salary", "Groceries", "Rent", "Utilities",
        "Transport", "Entertainment", "Healthcare", "Other",
    ]
    for name in default_categories:
        conn.execute(
            "INSERT OR IGNORE INTO categories (name, is_default) VALUES (?, 1)",
            (name,),
        )
    conn.commit()

    # Insert transactions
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

    # Patch the DatabaseManager to use our in-memory connection
    db_manager._connection = conn

    # Create repositories and service
    transaction_repo = TransactionRepository(db_manager)
    category_repo = CategoryRepository(db_manager)
    export_service = ExportService(transaction_repo, category_repo)

    # Export to a temporary file
    tmp_dir = tempfile.mkdtemp()
    file_path = os.path.join(tmp_dir, "export.csv")

    result = export_service.export_month_to_csv(2025, 3, file_path)

    assert result.is_ok, f"Export failed: {result.error}"

    # Read the CSV content
    with open(file_path, "r", encoding="utf-8") as f:
        csv_content = f.read()

    # Cleanup
    os.unlink(file_path)
    os.rmdir(tmp_dir)
    conn.close()

    return csv_content


# Feature: monthly-finance-tracker, Property 16: CSV export correctness
class TestCSVExportCorrectness:
    """Property 16: CSV export correctness.

    For any non-empty set of transactions, exported CSV has correct header,
    one row per transaction sorted by date ascending, DD/MM/YYYY dates,
    comma decimal amounts, semicolon delimiters.

    **Validates: Requirements 9.1, 9.3, 10.5**
    """

    @given(transactions=non_empty_transaction_list())
    @settings(max_examples=100)
    def test_csv_header_is_correct(self, transactions: list[Transaction]) -> None:
        """Exported CSV has header 'Date;Type;Category;Amount;Description'."""
        csv_content = _setup_db_and_export(transactions)
        lines = csv_content.strip().split("\n")
        assert lines[0] == "Date;Type;Category;Amount;Description"

    @given(transactions=non_empty_transaction_list())
    @settings(max_examples=100)
    def test_csv_has_one_row_per_transaction(self, transactions: list[Transaction]) -> None:
        """Exported CSV has exactly one data row per transaction."""
        csv_content = _setup_db_and_export(transactions)
        lines = csv_content.strip().split("\n")
        # First line is header, rest are data rows
        data_rows = lines[1:]
        assert len(data_rows) == len(transactions)

    @given(transactions=non_empty_transaction_list())
    @settings(max_examples=100)
    def test_csv_rows_sorted_by_date_ascending(self, transactions: list[Transaction]) -> None:
        """Data rows are sorted by date in ascending order."""
        csv_content = _setup_db_and_export(transactions)
        lines = csv_content.strip().split("\n")
        data_rows = lines[1:]

        # Extract dates from rows (first field, DD/MM/YYYY format)
        row_dates = []
        for row in data_rows:
            fields = row.split(";")
            date_str = fields[0]
            # Parse DD/MM/YYYY to date for comparison
            day, month, year = date_str.split("/")
            row_dates.append(date(int(year), int(month), int(day)))

        # Verify ascending order
        for i in range(len(row_dates) - 1):
            assert row_dates[i] <= row_dates[i + 1], (
                f"Dates not in ascending order: {row_dates[i]} > {row_dates[i + 1]}"
            )

    @given(transactions=non_empty_transaction_list())
    @settings(max_examples=100)
    def test_csv_dates_in_dd_mm_yyyy_format(self, transactions: list[Transaction]) -> None:
        """All dates in the CSV are in DD/MM/YYYY format."""
        csv_content = _setup_db_and_export(transactions)
        lines = csv_content.strip().split("\n")
        data_rows = lines[1:]

        date_pattern = re.compile(r"^\d{2}/\d{2}/\d{4}$")
        for row in data_rows:
            fields = row.split(";")
            date_str = fields[0]
            assert date_pattern.match(date_str), (
                f"Date '{date_str}' is not in DD/MM/YYYY format"
            )

    @given(transactions=non_empty_transaction_list())
    @settings(max_examples=100)
    def test_csv_amounts_with_comma_decimal_separator(self, transactions: list[Transaction]) -> None:
        """All amounts use comma as decimal separator with two decimal places."""
        csv_content = _setup_db_and_export(transactions)
        lines = csv_content.strip().split("\n")
        data_rows = lines[1:]

        # Amount is the 4th field (index 3), format: digits,digits (e.g., "1234,56")
        amount_pattern = re.compile(r"^-?\d+,\d{2}$")
        for row in data_rows:
            fields = row.split(";")
            amount_str = fields[3]
            assert amount_pattern.match(amount_str), (
                f"Amount '{amount_str}' does not match expected format (digits,dd)"
            )

    @given(transactions=non_empty_transaction_list())
    @settings(max_examples=100)
    def test_csv_uses_semicolon_delimiters(self, transactions: list[Transaction]) -> None:
        """All rows use semicolons as field delimiters with exactly 5 fields."""
        csv_content = _setup_db_and_export(transactions)
        lines = csv_content.strip().split("\n")

        for line in lines:
            fields = line.split(";")
            assert len(fields) == 5, (
                f"Expected 5 fields per row, got {len(fields)} in: '{line}'"
            )
