"""Unit tests for CategoryRepository."""

import sqlite3
from unittest.mock import MagicMock

import pytest

from src.models.category import Category
from src.repositories.category_repository import CategoryRepository
from src.repositories.database_manager import DatabaseManager


@pytest.fixture
def category_repo(seeded_db):
    """Create a CategoryRepository backed by the seeded in-memory database."""
    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = seeded_db
    return CategoryRepository(db_manager)


@pytest.fixture
def empty_repo(in_memory_db):
    """Create a CategoryRepository backed by an empty in-memory database (no categories)."""
    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = in_memory_db
    return CategoryRepository(db_manager)


class TestInsert:
    def test_insert_returns_id(self, category_repo):
        new_id = category_repo.insert("Custom Category")
        assert isinstance(new_id, int)
        assert new_id > 0

    def test_insert_stores_category(self, category_repo):
        category_repo.insert("My Budget")
        found = category_repo.find_by_name("My Budget")
        assert found is not None
        assert found.name == "My Budget"
        assert found.is_default is False

    def test_insert_duplicate_raises(self, category_repo):
        """Inserting a duplicate name (case-insensitive) raises IntegrityError."""
        with pytest.raises(sqlite3.IntegrityError):
            category_repo.insert("Salary")

    def test_insert_duplicate_case_insensitive(self, category_repo):
        """Inserting a case-variant of existing name raises IntegrityError."""
        with pytest.raises(sqlite3.IntegrityError):
            category_repo.insert("salary")


class TestDelete:
    def test_delete_removes_category(self, category_repo):
        new_id = category_repo.insert("Temporary")
        category_repo.delete(new_id)
        assert category_repo.find_by_name("Temporary") is None

    def test_delete_nonexistent_does_not_raise(self, category_repo):
        """Deleting a non-existent ID should not raise."""
        category_repo.delete(99999)


class TestFindAll:
    def test_find_all_returns_default_categories(self, category_repo):
        categories = category_repo.find_all()
        names = [c.name for c in categories]
        assert "Salary" in names
        assert "Other" in names
        assert len(categories) == 8

    def test_find_all_sorted_alphabetically(self, category_repo):
        categories = category_repo.find_all()
        names = [c.name for c in categories]
        assert names == sorted(names, key=str.casefold)

    def test_find_all_includes_custom_categories(self, category_repo):
        category_repo.insert("Aardvark")
        categories = category_repo.find_all()
        names = [c.name for c in categories]
        assert "Aardvark" in names
        # Should be first alphabetically
        assert names[0] == "Aardvark"

    def test_find_all_empty_database(self, empty_repo):
        categories = empty_repo.find_all()
        assert categories == []


class TestFindByName:
    def test_find_existing_category(self, category_repo):
        result = category_repo.find_by_name("Salary")
        assert result is not None
        assert result.name == "Salary"
        assert result.is_default is True

    def test_find_case_insensitive(self, category_repo):
        result = category_repo.find_by_name("salary")
        assert result is not None
        assert result.name == "Salary"

    def test_find_nonexistent_returns_none(self, category_repo):
        result = category_repo.find_by_name("Nonexistent")
        assert result is None

    def test_find_by_name_returns_category_dataclass(self, category_repo):
        result = category_repo.find_by_name("Other")
        assert isinstance(result, Category)
        assert result.id is not None


class TestFindOtherCategory:
    def test_find_other_category(self, category_repo):
        other = category_repo.find_other_category()
        assert other.name == "Other"
        assert other.is_default is True
        assert other.id is not None

    def test_find_other_category_missing_raises(self, empty_repo):
        """If 'Other' doesn't exist, should raise AssertionError."""
        with pytest.raises(AssertionError):
            empty_repo.find_other_category()
