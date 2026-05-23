"""Shared test fixtures and hypothesis configuration for the Monthly Finance Tracker."""

import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from hypothesis import settings, HealthCheck

# Configure hypothesis default profile with max_examples=100
settings.register_profile("default", max_examples=100)
settings.register_profile(
    "ci",
    max_examples=200,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("default")

# Default categories as defined in the requirements
DEFAULT_CATEGORIES = [
    "Salary",
    "Groceries",
    "Rent",
    "Utilities",
    "Transport",
    "Entertainment",
    "Healthcare",
    "Other",
]


@pytest.fixture
def in_memory_db():
    """Create an in-memory SQLite database with the application schema.

    Returns a sqlite3.Connection with tables created and ready for use.
    """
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

    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def seeded_db(in_memory_db):
    """In-memory database pre-seeded with default categories.

    Returns a sqlite3.Connection with all 8 default categories inserted.
    """
    for name in DEFAULT_CATEGORIES:
        in_memory_db.execute(
            "INSERT INTO categories (name, is_default) VALUES (?, 1)",
            (name,),
        )
    in_memory_db.commit()
    yield in_memory_db


@pytest.fixture
def sample_transactions(seeded_db):
    """Database with default categories and sample transactions.

    Inserts a variety of income and expense transactions across different
    categories for testing summaries, breakdowns, and exports.
    """
    transactions = [
        # (date, amount, category_name, type, description)
        ("2025-01-15", "2500.00", "Salary", "income", "Monthly salary"),
        ("2025-01-16", "85.50", "Groceries", "expense", "Weekly groceries"),
        ("2025-01-17", "750.00", "Rent", "expense", "January rent"),
        ("2025-01-18", "45.00", "Utilities", "expense", "Electric bill"),
        ("2025-01-20", "30.00", "Transport", "expense", "Bus pass"),
        ("2025-01-22", "25.00", "Entertainment", "expense", "Cinema tickets"),
        ("2025-01-25", "100.00", "Healthcare", "expense", "Doctor visit"),
        ("2025-01-28", "500.00", "Salary", "income", "Freelance payment"),
        ("2025-01-30", "42.99", "Groceries", "expense", "Midweek shopping"),
        ("2025-02-01", "2500.00", "Salary", "income", "February salary"),
        ("2025-02-05", "90.00", "Groceries", "expense", "Weekly groceries"),
    ]

    for txn_date, amount, category_name, txn_type, description in transactions:
        # Look up category_id by name
        row = seeded_db.execute(
            "SELECT id FROM categories WHERE name = ?", (category_name,)
        ).fetchone()
        category_id = row["id"]

        seeded_db.execute(
            """INSERT INTO transactions (date, amount, category_id, type, description)
               VALUES (?, ?, ?, ?, ?)""",
            (txn_date, amount, category_id, txn_type, description),
        )

    seeded_db.commit()
    yield seeded_db


@pytest.fixture
def category_ids(seeded_db):
    """Return a dict mapping category names to their IDs."""
    rows = seeded_db.execute("SELECT id, name FROM categories").fetchall()
    return {row["name"]: row["id"] for row in rows}
