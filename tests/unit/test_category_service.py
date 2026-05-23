"""Unit tests for CategoryService."""

import pytest

from src.models.result import Ok, Err
from src.repositories.category_repository import CategoryRepository
from src.repositories.database_manager import DatabaseManager
from src.repositories.transaction_repository import TransactionRepository
from src.services.category_service import CategoryService


@pytest.fixture
def db_manager(seeded_db):
    """Create a DatabaseManager-like object backed by the seeded in-memory db."""
    manager = DatabaseManager.__new__(DatabaseManager)
    manager._connection = seeded_db
    return manager


@pytest.fixture
def category_repo(db_manager):
    return CategoryRepository(db_manager)


@pytest.fixture
def transaction_repo(db_manager):
    return TransactionRepository(db_manager)


@pytest.fixture
def service(category_repo, transaction_repo):
    return CategoryService(category_repo, transaction_repo)


class TestCreateCategory:
    """Tests for CategoryService.create_category."""

    def test_create_valid_category(self, service):
        result = service.create_category("Shopping")
        assert isinstance(result, Ok)
        assert result.value.name == "Shopping"
        assert result.value.is_default is False
        assert result.value.id is not None

    def test_create_category_with_hyphens(self, service):
        result = service.create_category("Eating-Out")
        assert isinstance(result, Ok)
        assert result.value.name == "Eating-Out"

    def test_create_category_with_numbers(self, service):
        result = service.create_category("Category 123")
        assert isinstance(result, Ok)
        assert result.value.name == "Category 123"

    def test_reject_empty_name(self, service):
        result = service.create_category("")
        assert isinstance(result, Err)
        assert "1\u201330 characters" in result.error

    def test_reject_whitespace_only_name(self, service):
        result = service.create_category("   ")
        assert isinstance(result, Err)
        assert "1\u201330 characters" in result.error

    def test_reject_name_too_long(self, service):
        result = service.create_category("A" * 31)
        assert isinstance(result, Err)
        assert "1\u201330 characters" in result.error

    def test_reject_name_with_special_chars(self, service):
        result = service.create_category("Food & Drink")
        assert isinstance(result, Err)
        assert "letters, numbers, spaces, or hyphens" in result.error

    def test_reject_name_with_underscore(self, service):
        result = service.create_category("my_category")
        assert isinstance(result, Err)

    def test_reject_duplicate_case_insensitive(self, service):
        # "Salary" is a default category
        result = service.create_category("salary")
        assert isinstance(result, Err)
        assert "already exists" in result.error

    def test_reject_duplicate_after_creation(self, service):
        service.create_category("NewCat")
        result = service.create_category("newcat")
        assert isinstance(result, Err)
        assert "already exists" in result.error

    def test_name_boundary_1_char(self, service):
        result = service.create_category("X")
        assert isinstance(result, Ok)
        assert result.value.name == "X"

    def test_name_boundary_30_chars(self, service):
        name = "A" * 30
        result = service.create_category(name)
        assert isinstance(result, Ok)
        assert result.value.name == name

    def test_strips_whitespace(self, service):
        result = service.create_category("  Shopping  ")
        assert isinstance(result, Ok)
        assert result.value.name == "Shopping"


class TestDeleteCategory:
    """Tests for CategoryService.delete_category."""

    def test_cannot_delete_other(self, service, category_repo):
        other = category_repo.find_other_category()
        result = service.delete_category(other.id)
        assert isinstance(result, Err)
        assert "'Other' category cannot be deleted" in result.error

    def test_delete_category_no_transactions(self, service, category_repo):
        # Create a new category with no transactions
        service.create_category("ToDelete")
        cat = category_repo.find_by_name("ToDelete")
        result = service.delete_category(cat.id)
        assert isinstance(result, Ok)
        # Verify it's gone
        assert category_repo.find_by_name("ToDelete") is None

    def test_warn_if_has_transactions_not_confirmed(
        self, service, category_repo, transaction_repo, seeded_db
    ):
        # Create a category and add a transaction to it
        service.create_category("TestCat")
        cat = category_repo.find_by_name("TestCat")
        seeded_db.execute(
            "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
            ("2025-01-01", "100.00", cat.id, "expense", "test"),
        )
        seeded_db.commit()

        result = service.delete_category(cat.id, confirmed=False)
        assert isinstance(result, Err)
        assert "transaction(s)" in result.error
        assert "confirm" in result.error.lower()

    def test_confirmed_delete_reassigns_to_other(
        self, service, category_repo, transaction_repo, seeded_db
    ):
        # Create a category and add a transaction to it
        service.create_category("TestCat")
        cat = category_repo.find_by_name("TestCat")
        other = category_repo.find_other_category()

        seeded_db.execute(
            "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
            ("2025-01-01", "100.00", cat.id, "expense", "test"),
        )
        seeded_db.commit()

        result = service.delete_category(cat.id, confirmed=True)
        assert isinstance(result, Ok)

        # Verify category is deleted
        assert category_repo.find_by_name("TestCat") is None

        # Verify transaction was reassigned to Other
        count = transaction_repo.count_by_category(other.id)
        assert count >= 1


class TestDeleteCategoryOtherRejection:
    """Tests for 'Other' deletion rejection (Req 3.6)."""

    def test_cannot_delete_other_by_id(self, service, category_repo):
        """Attempting to delete 'Other' category returns error."""
        other = category_repo.find_other_category()
        result = service.delete_category(other.id)
        assert isinstance(result, Err)
        assert "'Other' category cannot be deleted" in result.error

    def test_cannot_delete_other_even_with_confirmed(self, service, category_repo):
        """Even with confirmed=True, 'Other' cannot be deleted."""
        other = category_repo.find_other_category()
        result = service.delete_category(other.id, confirmed=True)
        assert isinstance(result, Err)
        assert "'Other' category cannot be deleted" in result.error


class TestReassignmentFlow:
    """Tests for category deletion with reassignment (Req 3.4)."""

    def test_confirmed_delete_reassigns_multiple_transactions(
        self, service, category_repo, transaction_repo, seeded_db
    ):
        """Confirmed deletion reassigns all associated transactions to 'Other'."""
        service.create_category("TempCat")
        cat = category_repo.find_by_name("TempCat")
        other = category_repo.find_other_category()

        # Insert multiple transactions for this category
        for i in range(3):
            seeded_db.execute(
                "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
                (f"2025-01-0{i+1}", f"{(i+1)*100}.00", cat.id, "expense", f"txn {i}"),
            )
        seeded_db.commit()

        result = service.delete_category(cat.id, confirmed=True)
        assert isinstance(result, Ok)

        # Verify all transactions reassigned to Other
        count_other = transaction_repo.count_by_category(other.id)
        assert count_other >= 3

        # Verify original category is gone
        assert category_repo.find_by_name("TempCat") is None

    def test_unconfirmed_delete_with_transactions_returns_warning(
        self, service, category_repo, seeded_db
    ):
        """Unconfirmed deletion of category with transactions returns warning."""
        service.create_category("WarnCat")
        cat = category_repo.find_by_name("WarnCat")

        seeded_db.execute(
            "INSERT INTO transactions (date, amount, category_id, type, description) VALUES (?, ?, ?, ?, ?)",
            ("2025-01-01", "50.00", cat.id, "expense", "test"),
        )
        seeded_db.commit()

        result = service.delete_category(cat.id, confirmed=False)
        assert isinstance(result, Err)
        assert "transaction(s)" in result.error
        assert "confirm" in result.error.lower()

        # Category should still exist
        assert category_repo.find_by_name("WarnCat") is not None


class TestDuplicateDetectionCaseInsensitive:
    """Tests for case-insensitive duplicate detection (Req 3.3)."""

    def test_reject_exact_duplicate_of_default(self, service):
        """Exact match of default category name is rejected."""
        result = service.create_category("Salary")
        assert isinstance(result, Err)
        assert "already exists" in result.error

    def test_reject_lowercase_variant_of_default(self, service):
        """Lowercase variant of default category is rejected."""
        result = service.create_category("salary")
        assert isinstance(result, Err)
        assert "already exists" in result.error

    def test_reject_uppercase_variant_of_default(self, service):
        """Uppercase variant of default category is rejected."""
        result = service.create_category("SALARY")
        assert isinstance(result, Err)
        assert "already exists" in result.error

    def test_reject_mixed_case_variant_of_default(self, service):
        """Mixed case variant of default category is rejected."""
        result = service.create_category("sAlArY")
        assert isinstance(result, Err)
        assert "already exists" in result.error

    def test_reject_duplicate_of_user_created_category(self, service):
        """Case-insensitive duplicate of user-created category is rejected."""
        service.create_category("MyCategory")
        result = service.create_category("MYCATEGORY")
        assert isinstance(result, Err)
        assert "already exists" in result.error

    def test_reject_duplicate_with_different_casing_after_creation(self, service):
        """Creating 'Shopping' then 'shopping' should fail."""
        result1 = service.create_category("Shopping")
        assert isinstance(result1, Ok)

        result2 = service.create_category("shopping")
        assert isinstance(result2, Err)
        assert "already exists" in result2.error


class TestGetAllCategories:
    """Tests for CategoryService.get_all_categories."""

    def test_returns_default_categories(self, service):
        categories = service.get_all_categories()
        names = [c.name for c in categories]
        assert "Salary" in names
        assert "Other" in names
        assert len(categories) == 8

    def test_sorted_alphabetically(self, service):
        categories = service.get_all_categories()
        names = [c.name.lower() for c in categories]
        assert names == sorted(names)

    def test_includes_new_categories(self, service):
        service.create_category("Aardvark")
        categories = service.get_all_categories()
        names = [c.name for c in categories]
        assert "Aardvark" in names
        # Should be first alphabetically
        assert names[0] == "Aardvark"
