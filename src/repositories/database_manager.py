"""Database connection management and schema initialization."""

import os
import sqlite3


class DatabaseError(Exception):
    """Raised when a database operation fails."""

    def __init__(self, operation: str, reason: str):
        self.operation = operation
        self.reason = reason
        super().__init__(f"Database {operation} failed: {reason}")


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


class DatabaseManager:
    """Manages SQLite connection lifecycle and schema initialization."""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._connection: sqlite3.Connection | None = None

    def initialize(self) -> None:
        """Create tables if they don't exist. Populate default categories.

        Creates the database file if it doesn't exist. Raises DatabaseError
        if the file location is inaccessible.
        """
        try:
            db_dir = os.path.dirname(self._db_path)
            if db_dir and not os.path.exists(db_dir):
                os.makedirs(db_dir, exist_ok=True)

            self._connection = sqlite3.connect(self._db_path)
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._connection.row_factory = sqlite3.Row

            self._create_tables()
            self._seed_default_categories()
        except sqlite3.OperationalError as e:
            raise DatabaseError("initialization", str(e)) from e
        except OSError as e:
            raise DatabaseError("initialization", str(e)) from e

    def _create_tables(self) -> None:
        """Create the categories and transactions tables with indexes."""
        conn = self._connection
        assert conn is not None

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

        conn.execute("""
            CREATE TABLE IF NOT EXISTS recurring_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                amount TEXT NOT NULL,
                category_id INTEGER NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
                day_of_month INTEGER NOT NULL DEFAULT 1,
                frequency_months INTEGER NOT NULL DEFAULT 1,
                is_active INTEGER NOT NULL DEFAULT 1,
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

    def _seed_default_categories(self) -> None:
        """Insert default categories if they don't already exist."""
        conn = self._connection
        assert conn is not None

        for name in DEFAULT_CATEGORIES:
            conn.execute(
                "INSERT OR IGNORE INTO categories (name, is_default) VALUES (?, 1)",
                (name,),
            )

        conn.commit()

    def get_connection(self) -> sqlite3.Connection:
        """Return the active database connection.

        Raises DatabaseError if the connection has not been initialized.
        """
        if self._connection is None:
            raise DatabaseError("get_connection", "Database not initialized")
        return self._connection

    def close(self) -> None:
        """Close the database connection."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None
