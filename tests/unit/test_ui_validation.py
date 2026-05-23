"""Unit tests for UI validation logic.

Tests that form validation calls service methods correctly (mock services),
error messages are displayed for invalid inputs, and month selector defaults
to current month.

Requirements: 7.1, 7.2, 7.3
"""

import tkinter as tk
from tkinter import ttk
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from src.models.category import Category
from src.models.result import Ok, Err
from src.models.transaction import Transaction
from src.services.category_service import CategoryService
from src.services.export_service import ExportService
from src.services.format_utils import FormatUtils
from src.services.summary_service import MonthlySummary, CategoryBreakdown, SummaryService
from src.services.transaction_service import TransactionInput, TransactionService
from src.ui.transaction_entry_frame import TransactionEntryFrame
from src.ui.monthly_summary_frame import MonthlySummaryFrame
from src.ui.category_management_frame import CategoryManagementFrame


@pytest.fixture(scope="module")
def root():
    """Create a single hidden Tk root for all tests in this module.

    Using module scope avoids intermittent tkinter initialization errors
    that occur when creating/destroying multiple Tk instances rapidly.
    """
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def mock_transaction_service():
    """Create a mock TransactionService."""
    service = MagicMock(spec=TransactionService)
    return service


@pytest.fixture
def mock_category_service():
    """Create a mock CategoryService with default categories."""
    service = MagicMock(spec=CategoryService)
    service.get_all_categories.return_value = [
        Category(id=1, name="Groceries", is_default=True),
        Category(id=2, name="Rent", is_default=True),
        Category(id=3, name="Salary", is_default=True),
        Category(id=4, name="Other", is_default=True),
    ]
    return service


@pytest.fixture
def mock_summary_service():
    """Create a mock SummaryService."""
    service = MagicMock(spec=SummaryService)
    service.get_monthly_summary.return_value = MonthlySummary(
        year=date.today().year,
        month=date.today().month,
        total_income=Decimal("0"),
        total_expenses=Decimal("0"),
        net_balance=Decimal("0"),
        transactions=[],
        category_breakdown=[],
    )
    # Mock the _category_repo attribute used by MonthlySummaryFrame._get_category_name
    service._category_repo = MagicMock()
    service._category_repo.find_all.return_value = []
    return service


@pytest.fixture
def mock_export_service():
    """Create a mock ExportService."""
    service = MagicMock(spec=ExportService)
    return service


@pytest.fixture
def transaction_entry_frame(root, mock_transaction_service, mock_category_service):
    """Create a TransactionEntryFrame with mocked services."""
    parent = ttk.Frame(root)
    parent.pack()
    frame = TransactionEntryFrame(parent, mock_transaction_service, mock_category_service)
    return frame


@pytest.fixture
def monthly_summary_frame(root, mock_summary_service, mock_export_service, mock_transaction_service):
    """Create a MonthlySummaryFrame with mocked services."""
    parent = ttk.Frame(root)
    parent.pack()
    frame = MonthlySummaryFrame(
        parent, mock_summary_service, mock_export_service, mock_transaction_service
    )
    return frame


@pytest.fixture
def category_management_frame(root, mock_category_service):
    """Create a CategoryManagementFrame with mocked services."""
    parent = ttk.Frame(root)
    parent.pack()
    frame = CategoryManagementFrame(parent, mock_category_service)
    return frame


class TestTransactionEntryFrameSubmit:
    """Tests for TransactionEntryFrame.submit_transaction validation logic."""

    def test_submit_calls_add_transaction_with_correct_input(
        self, transaction_entry_frame, mock_transaction_service
    ):
        """submit_transaction should call service.add_transaction with correct TransactionInput."""
        frame = transaction_entry_frame
        mock_transaction_service.add_transaction.return_value = Ok(
            Transaction(
                id=1,
                date=date.today(),
                amount=Decimal("50.00"),
                category_id=1,
                type="expense",
                description="Test",
            )
        )

        # Fill in form fields
        frame._date_var.set("15/01/2025")
        frame._amount_var.set("50,00")
        frame._category_var.set("Groceries")
        frame._type_var.set("expense")
        frame._description_var.set("Test purchase")

        frame.submit_transaction()

        # Verify service was called
        mock_transaction_service.add_transaction.assert_called_once()
        call_args = mock_transaction_service.add_transaction.call_args[0][0]
        assert isinstance(call_args, TransactionInput)
        assert call_args.date == "15/01/2025"
        assert call_args.amount == "50,00"
        assert call_args.category_id == 1
        assert call_args.type == "expense"
        assert call_args.description == "Test purchase"

    def test_submit_shows_error_on_validation_failure(
        self, transaction_entry_frame, mock_transaction_service
    ):
        """Error message should be displayed when service returns an error."""
        frame = transaction_entry_frame
        error_msg = "Invalid amount. Please enter a positive number up to 999.999.999,99."
        mock_transaction_service.add_transaction.return_value = Err(error_msg)

        # Fill in form with invalid amount
        frame._amount_var.set("abc")
        frame._category_var.set("Groceries")
        frame._type_var.set("expense")
        frame._description_var.set("")

        frame.submit_transaction()

        # Verify error message is displayed
        assert frame._message_var.get() == error_msg
        assert str(frame._message_label.cget("foreground")) == "red"

    def test_submit_shows_error_for_missing_category(
        self, transaction_entry_frame, mock_transaction_service
    ):
        """Error should be shown when no category is selected."""
        frame = transaction_entry_frame
        error_msg = "Please select a category."
        mock_transaction_service.add_transaction.return_value = Err(error_msg)

        # Leave category empty
        frame._amount_var.set("100")
        frame._category_var.set("")
        frame._type_var.set("income")

        frame.submit_transaction()

        # category_id should be None when no category is selected
        call_args = mock_transaction_service.add_transaction.call_args[0][0]
        assert call_args.category_id is None

        # Error message displayed
        assert frame._message_var.get() == error_msg

    def test_submit_clears_form_on_success(
        self, transaction_entry_frame, mock_transaction_service
    ):
        """On success, form should be cleared (fields reset to defaults)."""
        frame = transaction_entry_frame
        mock_transaction_service.add_transaction.return_value = Ok(
            Transaction(
                id=1,
                date=date.today(),
                amount=Decimal("100.00"),
                category_id=1,
                type="income",
                description="",
            )
        )

        frame._amount_var.set("100")
        frame._category_var.set("Groceries")
        frame._type_var.set("income")
        frame._description_var.set("Test")

        frame.submit_transaction()

        # On success, clear_form is called which resets fields
        assert frame._amount_var.get() == ""
        assert frame._category_var.get() == ""
        assert frame._type_var.get() == "expense"
        assert frame._description_var.get() == ""

    def test_submit_preserves_input_on_failure(
        self, transaction_entry_frame, mock_transaction_service
    ):
        """User input should be preserved when validation fails."""
        frame = transaction_entry_frame
        mock_transaction_service.add_transaction.return_value = Err("Some error")

        frame._date_var.set("15/01/2025")
        frame._amount_var.set("invalid")
        frame._category_var.set("Groceries")
        frame._type_var.set("expense")
        frame._description_var.set("My description")

        frame.submit_transaction()

        # Input should still be there
        assert frame._date_var.get() == "15/01/2025"
        assert frame._amount_var.get() == "invalid"
        assert frame._category_var.get() == "Groceries"
        assert frame._type_var.get() == "expense"
        assert frame._description_var.get() == "My description"

    def test_submit_calls_edit_when_editing(
        self, transaction_entry_frame, mock_transaction_service
    ):
        """When editing, submit should call edit_transaction instead of add_transaction."""
        frame = transaction_entry_frame
        mock_transaction_service.edit_transaction.return_value = Ok(
            Transaction(
                id=5,
                date=date(2025, 1, 15),
                amount=Decimal("200.00"),
                category_id=2,
                type="expense",
                description="Updated",
            )
        )

        # Simulate editing mode
        frame._editing_transaction_id = 5
        frame._amount_var.set("200")
        frame._category_var.set("Rent")
        frame._type_var.set("expense")
        frame._description_var.set("Updated")

        frame.submit_transaction()

        mock_transaction_service.edit_transaction.assert_called_once()
        call_args = mock_transaction_service.edit_transaction.call_args
        assert call_args[0][0] == 5  # transaction_id
        assert isinstance(call_args[0][1], TransactionInput)


class TestTransactionEntryFrameClearForm:
    """Tests for TransactionEntryFrame.clear_form."""

    def test_clear_form_resets_all_fields(
        self, transaction_entry_frame, mock_category_service
    ):
        """clear_form should reset all fields to defaults."""
        frame = transaction_entry_frame

        # Set some values
        frame._date_var.set("15/01/2025")
        frame._amount_var.set("100")
        frame._category_var.set("Groceries")
        frame._type_var.set("income")
        frame._description_var.set("Some description")
        frame._editing_transaction_id = 5
        frame._message_var.set("Some message")

        frame.clear_form()

        # Verify all fields are reset
        assert frame._date_var.get() == FormatUtils.format_date(date.today())
        assert frame._amount_var.get() == ""
        assert frame._category_var.get() == ""
        assert frame._type_var.get() == "expense"
        assert frame._description_var.get() == ""
        assert frame._editing_transaction_id is None
        assert frame._message_var.get() == ""

    def test_clear_form_resets_title_and_button(
        self, transaction_entry_frame
    ):
        """clear_form should reset title to 'Add Transaction' and button text."""
        frame = transaction_entry_frame

        # Simulate editing mode
        frame._title_label.config(text="Edit Transaction")
        frame._submit_button.config(text="Update Transaction")
        frame._editing_transaction_id = 3

        frame.clear_form()

        assert frame._title_label.cget("text") == "Add Transaction"
        assert frame._submit_button.cget("text") == "Add Transaction"


class TestMonthlySummaryFrameDefaults:
    """Tests for MonthlySummaryFrame month selector defaults."""

    def test_defaults_to_current_month(self, monthly_summary_frame):
        """Month selector should default to the current month on load."""
        frame = monthly_summary_frame
        today = date.today()

        assert frame._month_var.get() == str(today.month)
        assert frame._year_var.get() == str(today.year)

    def test_load_month_calls_summary_service(
        self, monthly_summary_frame, mock_summary_service
    ):
        """load_month should call summary_service.get_monthly_summary."""
        frame = monthly_summary_frame

        # Reset mock to clear the initial call from __init__
        mock_summary_service.get_monthly_summary.reset_mock()

        mock_summary_service.get_monthly_summary.return_value = MonthlySummary(
            year=2025,
            month=3,
            total_income=Decimal("1000"),
            total_expenses=Decimal("500"),
            net_balance=Decimal("500"),
            transactions=[],
            category_breakdown=[],
        )

        frame.load_month(2025, 3)

        mock_summary_service.get_monthly_summary.assert_called_once_with(2025, 3)

    def test_initial_load_calls_summary_service_with_current_month(
        self, root, mock_summary_service, mock_export_service, mock_transaction_service
    ):
        """On initialization, the frame should load the current month's summary."""
        today = date.today()
        mock_summary_service.get_monthly_summary.return_value = MonthlySummary(
            year=today.year,
            month=today.month,
            total_income=Decimal("0"),
            total_expenses=Decimal("0"),
            net_balance=Decimal("0"),
            transactions=[],
            category_breakdown=[],
        )

        parent = ttk.Frame(root)
        parent.pack()
        MonthlySummaryFrame(
            parent, mock_summary_service, mock_export_service, mock_transaction_service
        )

        mock_summary_service.get_monthly_summary.assert_called_with(
            today.year, today.month
        )


class TestCategoryManagementFrameAddCategory:
    """Tests for CategoryManagementFrame.add_category validation logic."""

    def test_add_category_calls_service_with_name(
        self, category_management_frame, mock_category_service
    ):
        """add_category should call service.create_category with the entered name."""
        frame = category_management_frame
        mock_category_service.create_category.return_value = Ok(
            Category(id=10, name="Food", is_default=False)
        )

        frame._name_entry.insert(0, "Food")
        frame.add_category()

        mock_category_service.create_category.assert_called_once_with("Food")

    def test_add_category_shows_error_for_empty_name(
        self, category_management_frame, mock_category_service
    ):
        """Error should be shown when category name is empty."""
        frame = category_management_frame

        # Leave entry empty
        frame._name_entry.delete(0, tk.END)
        frame.add_category()

        # Service should NOT be called for empty names
        mock_category_service.create_category.assert_not_called()

        # Error message should be displayed
        assert frame._error_label.cget("text") != ""

    def test_add_category_shows_error_for_duplicate(
        self, category_management_frame, mock_category_service
    ):
        """Error should be shown when service returns duplicate error."""
        frame = category_management_frame
        error_msg = "A category with this name already exists."
        mock_category_service.create_category.return_value = Err(error_msg)

        frame._name_entry.insert(0, "Groceries")
        frame.add_category()

        assert frame._error_label.cget("text") == error_msg

    def test_add_category_shows_error_for_invalid_name(
        self, category_management_frame, mock_category_service
    ):
        """Error should be shown when service returns invalid name error."""
        frame = category_management_frame
        error_msg = "Category name must be 1\u201330 characters using letters, numbers, spaces, or hyphens."
        mock_category_service.create_category.return_value = Err(error_msg)

        frame._name_entry.insert(0, "Invalid@Name!")
        frame.add_category()

        assert frame._error_label.cget("text") == error_msg

    def test_add_category_clears_input_on_success(
        self, category_management_frame, mock_category_service
    ):
        """Input field should be cleared after successful category creation."""
        frame = category_management_frame
        mock_category_service.create_category.return_value = Ok(
            Category(id=10, name="NewCat", is_default=False)
        )

        frame._name_entry.insert(0, "NewCat")
        frame.add_category()

        assert frame._name_entry.get() == ""

    def test_add_category_clears_previous_error_on_new_attempt(
        self, category_management_frame, mock_category_service
    ):
        """Previous error message should be cleared when attempting to add again."""
        frame = category_management_frame

        # First attempt: set an error
        frame._error_label.config(text="Previous error")

        # Second attempt: successful
        mock_category_service.create_category.return_value = Ok(
            Category(id=10, name="Valid", is_default=False)
        )
        frame._name_entry.insert(0, "Valid")
        frame.add_category()

        # Error should be cleared
        assert frame._error_label.cget("text") == ""


class TestCategoryManagementFrameDeleteCategory:
    """Tests for CategoryManagementFrame.delete_category logic."""

    @patch("src.ui.category_management_frame.messagebox")
    def test_delete_category_no_transactions_succeeds(
        self, mock_msgbox, category_management_frame, mock_category_service
    ):
        """Deleting a category with no transactions should succeed immediately."""
        frame = category_management_frame
        mock_category_service.delete_category.return_value = Ok(None)

        frame.delete_category(5)

        mock_category_service.delete_category.assert_called_once_with(5, confirmed=False)

    @patch("src.ui.category_management_frame.messagebox")
    def test_delete_other_category_shows_error(
        self, mock_msgbox, category_management_frame, mock_category_service
    ):
        """Attempting to delete 'Other' should show an error dialog."""
        frame = category_management_frame
        error_msg = "The 'Other' category cannot be deleted as it is the default fallback."
        mock_category_service.delete_category.return_value = Err(error_msg)

        frame.delete_category(4)

        mock_msgbox.showerror.assert_called_once_with("Cannot Delete", error_msg)

    @patch("src.ui.category_management_frame.messagebox")
    def test_delete_category_with_transactions_shows_confirmation(
        self, mock_msgbox, category_management_frame, mock_category_service
    ):
        """Deleting a category with transactions should show confirmation dialog."""
        frame = category_management_frame
        warning_msg = "This category has 3 transaction(s). Deleting it will reassign them to 'Other'. Please confirm."
        mock_category_service.delete_category.return_value = Err(warning_msg)
        mock_msgbox.askyesno.return_value = False  # User declines

        frame.delete_category(2)

        mock_msgbox.askyesno.assert_called_once()

    @patch("src.ui.category_management_frame.messagebox")
    def test_delete_category_confirmed_calls_service_again(
        self, mock_msgbox, category_management_frame, mock_category_service
    ):
        """When user confirms deletion, service should be called with confirmed=True."""
        frame = category_management_frame
        warning_msg = "This category has 3 transaction(s). Deleting it will reassign them to 'Other'. Please confirm."

        # First call returns warning, second call (confirmed) succeeds
        mock_category_service.delete_category.side_effect = [
            Err(warning_msg),
            Ok(None),
        ]
        mock_msgbox.askyesno.return_value = True  # User confirms

        frame.delete_category(2)

        # Should be called twice: once without confirmation, once with
        assert mock_category_service.delete_category.call_count == 2
        mock_category_service.delete_category.assert_any_call(2, confirmed=False)
        mock_category_service.delete_category.assert_any_call(2, confirmed=True)
