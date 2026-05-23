"""Unit tests for DatabaseManager."""

import os
import sqlite3
import tempfile

import pytest

from src.repositories.database_manager import DatabaseError, DatabaseManager, DEFAULT_CATEGORIES


class TestDatabaseManagerInitialize:
    """Tests for DatabaseManager.initialize()."""

    def test_creates_database_file(self, tmp_path):
        """initialize() creates the database file if it doesn't exist."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        assert os.path.exists(db_path)
        manager.close()

    def test_creates_categories_table(self, tmp_path):
        """initialize() creates the categories table with correct schema."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()
        cursor = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='categories'"
        )
        schema = cursor.fetchone()[0]

        assert "COLLATE NOCASE" in schema
        assert "UNIQUE" in schema
        assert "is_default" in schema
        manager.close()

    def test_creates_transactions_table(self, tmp_path):
        """initialize() creates the transactions table with CHECK constraint."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()
        cursor = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='transactions'"
        )
        schema = cursor.fetchone()[0]

        assert "CHECK(type IN ('income', 'expense'))" in schema
        assert "FOREIGN KEY (category_id) REFERENCES categories(id)" in schema
        manager.close()

    def test_creates_indexes(self, tmp_path):
        """initialize() creates indexes on date and category_id."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()
        indexes = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        ).fetchall()
        index_names = [row[0] for row in indexes]

        assert "idx_transactions_date" in index_names
        assert "idx_transactions_category" in index_names
        manager.close()

    def test_seeds_default_categories(self, tmp_path):
        """initialize() seeds all 8 default categories with is_default=1."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()
        rows = conn.execute("SELECT name, is_default FROM categories ORDER BY name").fetchall()
        categories = {row[0]: row[1] for row in rows}

        assert len(categories) == 8
        for name in DEFAULT_CATEGORIES:
            assert name in categories
            assert categories[name] == 1
        manager.close()

    def test_idempotent_initialization(self, tmp_path):
        """Calling initialize() twice does not duplicate categories."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()
        manager.close()

        manager2 = DatabaseManager(db_path)
        manager2.initialize()

        conn = manager2.get_connection()
        count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        assert count == 8
        manager2.close()

    def test_creates_parent_directories(self, tmp_path):
        """initialize() creates parent directories if they don't exist."""
        db_path = str(tmp_path / "subdir" / "nested" / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        assert os.path.exists(db_path)
        manager.close()

    def test_raises_database_error_on_inaccessible_path(self):
        """initialize() raises DatabaseError if the path is inaccessible."""
        # Use a path with invalid characters that cannot be created on Windows
        db_path = "Z:\\nonexistent_drive_xyz\\impossible\\path\\test.db"
        manager = DatabaseManager(db_path)

        with pytest.raises(DatabaseError) as exc_info:
            manager.initialize()

        assert exc_info.value.operation == "initialization"
        assert exc_info.value.reason != ""


class TestDatabaseManagerConnection:
    """Tests for get_connection() and close()."""

    def test_get_connection_returns_connection(self, tmp_path):
        """get_connection() returns a valid sqlite3.Connection."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()
        assert isinstance(conn, sqlite3.Connection)
        manager.close()

    def test_get_connection_before_initialize_raises(self):
        """get_connection() raises DatabaseError if not initialized."""
        manager = DatabaseManager("unused.db")

        with pytest.raises(DatabaseError) as exc_info:
            manager.get_connection()

        assert exc_info.value.operation == "get_connection"

    def test_close_sets_connection_to_none(self, tmp_path):
        """close() closes the connection and subsequent get_connection raises."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()
        manager.close()

        with pytest.raises(DatabaseError):
            manager.get_connection()

    def test_close_is_safe_when_not_initialized(self):
        """close() does not raise if called before initialize."""
        manager = DatabaseManager("unused.db")
        manager.close()  # Should not raise

    def test_foreign_keys_enabled(self, tmp_path):
        """The connection has foreign keys enforcement enabled."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()
        result = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        assert result == 1
        manager.close()

    def test_row_factory_set(self, tmp_path):
        """The connection uses sqlite3.Row as row_factory."""
        db_path = str(tmp_path / "test.db")
        manager = DatabaseManager(db_path)
        manager.initialize()

        conn = manager.get_connection()
        assert conn.row_factory == sqlite3.Row
        manager.close()
