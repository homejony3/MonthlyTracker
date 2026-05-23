"""Property-based tests for CategoryService."""

import sqlite3
from unittest.mock import MagicMock

from hypothesis import assume, given, settings
from hypothesis import strategies as st
from hypothesis.strategies import text, sampled_from

from src.models.result import Err, Ok
from src.repositories.category_repository import CategoryRepository
from src.repositories.database_manager import DatabaseManager
from src.repositories.transaction_repository import TransactionRepository
from src.services.category_service import CategoryService


# Valid character alphabet for category names
VALID_ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -"

# Characters that are NOT in the valid set
INVALID_CHARS = "!@#$%^&*()_+=[]{}|\\;:'\",.<>?/~`"


def _create_in_memory_service() -> CategoryService:
    """Create a CategoryService backed by an in-memory SQLite database."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row

    conn.execute("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            is_default INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            amount TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
            description TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)
    # Seed the "Other" default category
    conn.execute(
        "INSERT INTO categories (name, is_default) VALUES ('Other', 1)"
    )
    conn.commit()

    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = conn

    category_repo = CategoryRepository(db_manager)
    transaction_repo = TransactionRepository(db_manager)

    return CategoryService(category_repo, transaction_repo)


# Strategy: valid category names (1-30 chars from [a-zA-Z0-9 -])
valid_category_names = text(
    alphabet=VALID_ALPHABET,
    min_size=1,
    max_size=30,
).filter(lambda s: s.strip() == s and len(s.strip()) >= 1)

# Case variant transformations to apply
case_transforms = sampled_from(["upper", "lower", "swapcase", "title", "capitalize"])


# Feature: monthly-finance-tracker, Property 6: Category name validation
class TestCategoryNameValidation:
    """Property 6: Category name validation.

    Valid names (1-30 chars from [a-zA-Z0-9 -]) succeed;
    empty, >30 chars, or invalid chars are rejected.

    **Validates: Requirements 3.2**
    """

    @given(name=text(alphabet=VALID_ALPHABET, min_size=1, max_size=30))
    @settings(max_examples=100)
    def test_valid_names_succeed(self, name: str) -> None:
        """Valid names (1-30 chars from [a-zA-Z0-9 -]) should succeed."""
        service = _create_in_memory_service()

        # Skip names that are only whitespace (strip makes them empty)
        assume(name.strip() != "")
        # Skip names that collide with the pre-seeded "Other" category
        assume(name.strip().lower() != "other")

        result = service.create_category(name)
        assert isinstance(result, Ok), (
            f"Expected Ok for valid name '{name}', got Err: "
            f"{result.error if isinstance(result, Err) else result}"
        )

    @given(name=text(alphabet=VALID_ALPHABET, min_size=31, max_size=60))
    @settings(max_examples=100)
    def test_names_exceeding_30_chars_rejected(self, name: str) -> None:
        """Names longer than 30 characters (after stripping) should be rejected."""
        # The service strips whitespace before validation, so ensure
        # the stripped name is still > 30 chars
        assume(len(name.strip()) > 30)
        service = _create_in_memory_service()

        result = service.create_category(name)
        assert isinstance(result, Err), (
            f"Expected Err for name of length {len(name.strip())}, got Ok"
        )

    @given(
        valid_part=text(alphabet=VALID_ALPHABET, min_size=0, max_size=28),
        invalid_char=sampled_from(list(INVALID_CHARS)),
    )
    @settings(max_examples=100)
    def test_names_with_invalid_chars_rejected(
        self, valid_part: str, invalid_char: str
    ) -> None:
        """Names containing characters outside [a-zA-Z0-9 -] should be rejected."""
        service = _create_in_memory_service()

        # Build a name with at least one invalid character
        name = valid_part + invalid_char
        assume(1 <= len(name) <= 30)

        result = service.create_category(name)
        assert isinstance(result, Err), (
            f"Expected Err for name with invalid char '{invalid_char}' "
            f"in '{name}', got Ok"
        )

    @given(padding=text(alphabet=" ", min_size=0, max_size=5))
    @settings(max_examples=100)
    def test_empty_names_rejected(self, padding: str) -> None:
        """Empty strings (or whitespace-only strings) should be rejected."""
        service = _create_in_memory_service()

        # This generates 0-5 spaces, which after strip becomes empty
        assume(padding.strip() == "")

        result = service.create_category(padding)
        assert isinstance(result, Err), (
            f"Expected Err for empty/whitespace name '{repr(padding)}', got Ok"
        )


# Feature: monthly-finance-tracker, Property 7: Category duplicate detection (case-insensitive)
class TestCategoryDuplicateDetection:
    """Property 7: Category duplicate detection (case-insensitive).

    After creating a category, creating another with any case-variant
    of the same name is rejected.

    **Validates: Requirements 3.3**
    """

    @given(name=valid_category_names, transform=case_transforms)
    @settings(max_examples=100)
    def test_case_variant_duplicate_is_rejected(self, name: str, transform: str) -> None:
        """After creating a category, any case-variant of the same name is rejected."""
        service = _create_in_memory_service()

        # Skip names that collide with the pre-seeded "Other" category
        if name.lower() == "other":
            return

        # Create the original category
        result = service.create_category(name)
        assert isinstance(result, Ok), (
            f"Expected category creation to succeed for '{name}', got: {result}"
        )

        # Apply case transformation
        variant = getattr(name, transform)()

        # If the variant is empty after strip or same issue, skip
        if not variant.strip():
            return

        # Attempt to create the case-variant duplicate
        duplicate_result = service.create_category(variant)
        assert isinstance(duplicate_result, Err), (
            f"Expected duplicate rejection for variant '{variant}' "
            f"(original: '{name}', transform: {transform}), "
            f"but got: {duplicate_result}"
        )
        assert "already exists" in duplicate_result.error, (
            f"Expected 'already exists' error message, got: '{duplicate_result.error}'"
        )


# Feature: monthly-finance-tracker, Property 8: Category deletion reassigns to Other
class TestCategoryDeletionReassignment:
    """Property 8: Category deletion reassigns to Other.

    After confirmed deletion of a category with transactions, all its
    transactions have category_id updated to the 'Other' category's ID,
    and the deleted category no longer appears in the category list.

    **Validates: Requirements 3.4**
    """

    @given(
        num_transactions=st.integers(min_value=1, max_value=10),
        category_name=st.from_regex(r"[a-zA-Z][a-zA-Z0-9 \-]{0,19}", fullmatch=True),
        transaction_type=st.sampled_from(["income", "expense"]),
    )
    @settings(max_examples=100)
    def test_deletion_reassigns_transactions_to_other(
        self, num_transactions, category_name, transaction_type
    ):
        """For any category with transactions, confirmed deletion reassigns
        all transactions to the 'Other' category."""
        service, category_repo, transaction_repo = _create_service_with_repos()

        # Skip names that collide with the pre-seeded "Other" category
        if category_name.strip().lower() == "other":
            return

        # Ensure category_name doesn't collide with existing categories
        existing = category_repo.find_by_name(category_name)
        if existing is not None:
            return

        # Create a new category
        result = service.create_category(category_name)
        if isinstance(result, Err):
            # Name might be invalid after strip, skip
            return
        new_category = result.value
        assert new_category.id is not None

        # Get the "Other" category ID for later verification
        other_category = category_repo.find_other_category()
        other_id = other_category.id

        # Record how many transactions "Other" already has
        other_count_before = transaction_repo.count_by_category(other_id)

        # Add transactions to the new category
        from datetime import date
        from decimal import Decimal
        from src.models.transaction import Transaction

        for i in range(num_transactions):
            txn = Transaction(
                id=None,
                date=date(2025, 1, min(i + 1, 28)),
                amount=Decimal("10.00") + Decimal(str(i)),
                category_id=new_category.id,
                type=transaction_type,
                description=f"Test transaction {i}",
            )
            transaction_repo.insert(txn)

        # Verify transactions exist for the new category
        count_before = transaction_repo.count_by_category(new_category.id)
        assert count_before == num_transactions

        # Delete the category with confirmed=True
        delete_result = service.delete_category(new_category.id, confirmed=True)
        assert isinstance(delete_result, Ok), f"Deletion failed: {delete_result}"

        # Verify: no transactions remain under the deleted category
        count_after = transaction_repo.count_by_category(new_category.id)
        assert count_after == 0, (
            f"Expected 0 transactions for deleted category, found {count_after}"
        )

        # Verify the "Other" category gained exactly those transactions
        other_count_after = transaction_repo.count_by_category(other_id)
        assert other_count_after == other_count_before + num_transactions, (
            f"Expected 'Other' to have {other_count_before + num_transactions} "
            f"transactions, found {other_count_after}"
        )

        # Verify the deleted category no longer appears in the category list
        all_categories = category_repo.find_all()
        category_ids = [c.id for c in all_categories]
        assert new_category.id not in category_ids, (
            "Deleted category should not appear in the category list"
        )


def _create_service_with_repos():
    """Create a CategoryService with accessible repos backed by in-memory SQLite."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row

    conn.execute("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            is_default INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            amount TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
            description TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)
    # Seed the "Other" default category
    conn.execute(
        "INSERT INTO categories (name, is_default) VALUES ('Other', 1)"
    )
    conn.commit()

    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = conn

    category_repo = CategoryRepository(db_manager)
    transaction_repo = TransactionRepository(db_manager)
    service = CategoryService(category_repo, transaction_repo)

    return service, category_repo, transaction_repo
