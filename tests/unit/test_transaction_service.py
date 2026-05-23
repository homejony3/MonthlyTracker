"""Unit tests for TransactionService."""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from src.models.category import Category
from src.models.result import Ok, Err
from src.models.transaction import Transaction
from src.repositories.category_repository import CategoryRepository
from src.repositories.transaction_repository import TransactionRepository
from src.services.transaction_service import TransactionInput, TransactionService


@pytest.fixture
def mock_transaction_repo():
    """Create a mock TransactionRepository."""
    repo = MagicMock(spec=TransactionRepository)
    repo.insert.return_value = 1
    return repo


@pytest.fixture
def mock_category_repo():
    """Create a mock CategoryRepository with default categories."""
    repo = MagicMock(spec=CategoryRepository)
    categories = [
        Category(id=1, name="Salary", is_default=True),
        Category(id=2, name="Groceries", is_default=True),
        Category(id=3, name="Rent", is_default=True),
        Category(id=8, name="Other", is_default=True),
    ]
    repo.find_all.return_value = categories
    return repo


@pytest.fixture
def service(mock_transaction_repo, mock_category_repo):
    """Create a TransactionService with mocked dependencies."""
    return TransactionService(mock_transaction_repo, mock_category_repo)


class TestAddTransaction:
    def test_add_valid_transaction(self, service, mock_transaction_repo):
        """A valid transaction input should be persisted and returned."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="1500,00",
            category_id=1,
            type="income",
            description="Monthly salary",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        txn = result.value
        assert txn.date == date(2025, 1, 15)
        assert txn.amount == Decimal("1500.00")
        assert txn.category_id == 1
        assert txn.type == "income"
        assert txn.description == "Monthly salary"
        assert txn.id == 1
        mock_transaction_repo.insert.assert_called_once()

    def test_add_transaction_defaults_date_to_today(self, service):
        """When date is None, it should default to today."""
        input_data = TransactionInput(
            date=None,
            amount="50,00",
            category_id=1,
            type="expense",
            description="Quick purchase",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.date == date.today()

    def test_add_transaction_empty_date_defaults_to_today(self, service):
        """When date is an empty string, it should default to today."""
        input_data = TransactionInput(
            date="",
            amount="50,00",
            category_id=1,
            type="expense",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.date == date.today()

    def test_add_transaction_invalid_date_format(self, service, mock_transaction_repo):
        """An invalid date format should return an error."""
        input_data = TransactionInput(
            date="2025-01-15",
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "DD/MM/YYYY" in result.error
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_invalid_amount(self, service, mock_transaction_repo):
        """An invalid amount should return an error."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="abc",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "Invalid amount" in result.error
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_zero_amount(self, service, mock_transaction_repo):
        """A zero amount should return an error."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="0",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "Invalid amount" in result.error
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_negative_amount(self, service, mock_transaction_repo):
        """A negative amount should return an error."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="-50",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "Invalid amount" in result.error
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_missing_category(self, service, mock_transaction_repo):
        """A None category_id should return an error."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="100,00",
            category_id=None,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "category" in result.error.lower()
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_nonexistent_category(self, service, mock_transaction_repo):
        """A category_id that doesn't exist should return an error."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="100,00",
            category_id=999,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "category" in result.error.lower()
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_invalid_type(self, service, mock_transaction_repo):
        """An invalid type should return an error."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="100,00",
            category_id=1,
            type="transfer",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_description_too_long(self, service, mock_transaction_repo):
        """A description exceeding 200 characters should return an error."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="100,00",
            category_id=1,
            type="income",
            description="x" * 201,
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "200 characters" in result.error
        mock_transaction_repo.insert.assert_not_called()

    def test_add_transaction_description_exactly_200_chars(self, service):
        """A description of exactly 200 characters should be accepted."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="100,00",
            category_id=1,
            type="income",
            description="x" * 200,
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert len(result.value.description) == 200

    def test_add_transaction_accepts_period_decimal(self, service):
        """Amount with period as decimal separator should be accepted."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="99.99",
            category_id=1,
            type="expense",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.amount == Decimal("99.99")

    def test_add_transaction_database_error(self, service, mock_transaction_repo):
        """A database error should return a user-friendly error message."""
        mock_transaction_repo.insert.side_effect = Exception("disk full")

        input_data = TransactionInput(
            date="15/01/2025",
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "Failed to save" in result.error


class TestEditTransaction:
    def test_edit_valid_transaction(self, service, mock_transaction_repo):
        """Editing with valid input should update and return the transaction."""
        input_data = TransactionInput(
            date="20/01/2025",
            amount="2000,00",
            category_id=2,
            type="expense",
            description="Updated description",
        )

        result = service.edit_transaction(1, input_data)

        assert result.is_ok
        txn = result.value
        assert txn.id == 1
        assert txn.date == date(2025, 1, 20)
        assert txn.amount == Decimal("2000.00")
        assert txn.category_id == 2
        assert txn.type == "expense"
        assert txn.description == "Updated description"
        mock_transaction_repo.update.assert_called_once()

    def test_edit_invalid_amount_preserves_original(
        self, service, mock_transaction_repo
    ):
        """Editing with invalid amount should not call update."""
        input_data = TransactionInput(
            date="20/01/2025",
            amount="not_a_number",
            category_id=1,
            type="income",
            description="",
        )

        result = service.edit_transaction(1, input_data)

        assert result.is_error
        assert "Invalid amount" in result.error
        mock_transaction_repo.update.assert_not_called()

    def test_edit_missing_category_preserves_original(
        self, service, mock_transaction_repo
    ):
        """Editing without a category should not call update."""
        input_data = TransactionInput(
            date="20/01/2025",
            amount="100,00",
            category_id=None,
            type="income",
            description="",
        )

        result = service.edit_transaction(1, input_data)

        assert result.is_error
        assert "category" in result.error.lower()
        mock_transaction_repo.update.assert_not_called()

    def test_edit_database_error(self, service, mock_transaction_repo):
        """A database error during update should return a user-friendly error."""
        mock_transaction_repo.update.side_effect = Exception("connection lost")

        input_data = TransactionInput(
            date="20/01/2025",
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.edit_transaction(1, input_data)

        assert result.is_error
        assert "Failed to update" in result.error


class TestAddTransactionBoundaryAmounts:
    """Test validation edge cases for boundary amounts (Req 1.3)."""

    def test_minimum_valid_amount_0_01(self, service):
        """The minimum valid amount 0.01 should be accepted."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="0,01",
            category_id=1,
            type="expense",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.amount == Decimal("0.01")

    def test_maximum_valid_amount_999999999_99(self, service):
        """The maximum valid amount 999999999.99 should be accepted."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="999999999,99",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.amount == Decimal("999999999.99")

    def test_amount_exceeding_max_rejected(self, service, mock_transaction_repo):
        """An amount of 1000000000.00 (just over max) should be rejected."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="1000000000,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "Invalid amount" in result.error
        mock_transaction_repo.insert.assert_not_called()

    def test_amount_just_below_minimum_rejected(self, service, mock_transaction_repo):
        """An amount of 0.001 (below minimum precision) should be rejected or rounded."""
        input_data = TransactionInput(
            date="15/01/2025",
            amount="0,001",
            category_id=1,
            type="expense",
            description="",
        )

        result = service.add_transaction(input_data)

        # Either rejected as invalid or accepted as 0.00 which is then rejected
        # The parse_amount should handle this
        if result.is_error:
            assert "Invalid amount" in result.error
        else:
            # If it rounds to 0.00, it should still be rejected
            assert result.value.amount >= Decimal("0.01")


class TestDefaultDateBehavior:
    """Test default date behavior (Req 1.2)."""

    def test_none_date_defaults_to_today(self, service):
        """When date is None, transaction date should be today."""
        input_data = TransactionInput(
            date=None,
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.date == date.today()

    def test_empty_string_date_defaults_to_today(self, service):
        """When date is empty string, transaction date should be today."""
        input_data = TransactionInput(
            date="",
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.date == date.today()

    def test_whitespace_only_date_defaults_to_today(self, service):
        """When date is whitespace only, transaction date should be today."""
        input_data = TransactionInput(
            date="   ",
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_ok
        assert result.value.date == date.today()


class TestDatabaseErrorHandling:
    """Test database error handling (Req 5.5)."""

    def test_add_transaction_database_error_preserves_friendly_message(
        self, service, mock_transaction_repo
    ):
        """Database errors during add should return user-friendly error."""
        mock_transaction_repo.insert.side_effect = Exception("SQLITE_FULL: database or disk is full")

        input_data = TransactionInput(
            date="15/01/2025",
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.add_transaction(input_data)

        assert result.is_error
        assert "Failed to save" in result.error

    def test_edit_transaction_database_error_preserves_friendly_message(
        self, service, mock_transaction_repo
    ):
        """Database errors during edit should return user-friendly error."""
        mock_transaction_repo.update.side_effect = Exception("database is locked")

        input_data = TransactionInput(
            date="20/01/2025",
            amount="100,00",
            category_id=1,
            type="income",
            description="",
        )

        result = service.edit_transaction(1, input_data)

        assert result.is_error
        assert "Failed to update" in result.error

    def test_delete_transaction_database_error_returns_false(
        self, service, mock_transaction_repo
    ):
        """Database errors during delete should return False."""
        mock_transaction_repo.delete.side_effect = Exception("connection lost")

        result = service.delete_transaction(1)

        assert result is False


class TestDeleteTransaction:
    def test_delete_success(self, service, mock_transaction_repo):
        """Successful deletion should return True."""
        result = service.delete_transaction(1)

        assert result is True
        mock_transaction_repo.delete.assert_called_once_with(1)

    def test_delete_database_error(self, service, mock_transaction_repo):
        """A database error during deletion should return False."""
        mock_transaction_repo.delete.side_effect = Exception("error")

        result = service.delete_transaction(1)

        assert result is False
