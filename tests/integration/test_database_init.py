"""Integration tests for database initialization.

Tests the full DatabaseManager.initialize() flow with real file-based databases,
verifying table creation, default category seeding, and idempotency.

Validates: Requirements 5.4, 3.1
"""

import os
import sqlite3

import pytest

from src.repositories.database_manager import DatabaseManager, DEFAULT_CATEGORIES


@pytest.mark.integration
class TestDatabaseInitialization:
    """Integration tests for DatabaseManager.initialize() with file-based databases."""

    def test_initialize_creates_tables_and_seeds_categories(self, tmp_path):
        """Full initialization creates both tables and seeds all 8 default categories."""
        db_path = str(tmp_path / "finance.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()

        # Verify tables exist
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        table_names = [row[0] for row in tables]
        assert "categories" in table_names
        assert "transactions" in table_names

        # Verify all 8 default categories are seeded
        rows = conn.execute(
            "SELECT name, is_default FROM categories ORDER BY name"
        ).fetchall()
        categories = {row[0]: row[1] for row in rows}

        assert len(categories) == 8
        for name in DEFAULT_CATEGORIES:
            assert name in categories
            assert categories[name] == 1

        manager.close()

    def test_initialize_idempotent_on_existing_database(self, tmp_path):
        """Calling initialize() on an already-initialized database does not duplicate data."""
        db_path = str(tmp_path / "finance.db")

        # First initialization
        manager1 = DatabaseManager(db_path)
        manager1.initialize()
        manager1.close()

        # Second initialization on the same file
        manager2 = DatabaseManager(db_path)
        manager2.initialize()

        conn = manager2.get_connection()

        # Categories should still be exactly 8
        count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        assert count == 8

        # Table schemas should remain intact
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        table_names = [row[0] for row in tables]
        assert "categories" in table_names
        assert "transactions" in table_names

        # Indexes should still exist
        indexes = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        ).fetchall()
        index_names = [row[0] for row in indexes]
        assert "idx_transactions_date" in index_names
        assert "idx_transactions_category" in index_names

        manager2.close()

    def test_initialize_preserves_existing_data(self, tmp_path):
        """Re-initialization does not remove user-added data."""
        db_path = str(tmp_path / "finance.db")

        # First initialization and add some data
        manager1 = DatabaseManager(db_path)
        manager1.initialize()
        conn1 = manager1.get_connection()

        # Add a custom category
        conn1.execute(
            "INSERT INTO categories (name, is_default) VALUES (?, 0)",
            ("Custom Category",),
        )
        # Add a transaction
        salary_id = conn1.execute(
            "SELECT id FROM categories WHERE name = 'Salary'"
        ).fetchone()[0]
        conn1.execute(
            "INSERT INTO transactions (date, amount, category_id, type, description) "
            "VALUES (?, ?, ?, ?, ?)",
            ("2025-01-15", "1000.00", salary_id, "income", "Test transaction"),
        )
        conn1.commit()
        manager1.close()

        # Re-initialize
        manager2 = DatabaseManager(db_path)
        manager2.initialize()
        conn2 = manager2.get_connection()

        # Custom category should still exist
        custom = conn2.execute(
            "SELECT name FROM categories WHERE name = 'Custom Category'"
        ).fetchone()
        assert custom is not None

        # Transaction should still exist
        txn_count = conn2.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        assert txn_count == 1

        # Total categories: 8 defaults + 1 custom
        cat_count = conn2.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        assert cat_count == 9

        manager2.close()

    def test_initialize_multiple_times_sequentially(self, tmp_path):
        """Calling initialize() many times in sequence remains stable."""
        db_path = str(tmp_path / "finance.db")

        for _ in range(5):
            manager = DatabaseManager(db_path)
            manager.initialize()
            conn = manager.get_connection()
            count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
            assert count == 8
            manager.close()

    def test_database_file_persists_after_close(self, tmp_path):
        """Database file remains on disk after manager is closed."""
        db_path = str(tmp_path / "finance.db")
        manager = DatabaseManager(db_path)
        manager.initialize()
        manager.close()

        # File should still exist
        assert os.path.exists(db_path)

        # Data should be readable with a raw connection
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        assert count == 8
        conn.close()
