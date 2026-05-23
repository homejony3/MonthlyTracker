"""Integration tests for end-to-end persistence flows.

Tests the full stack: DatabaseManager → Repositories → Services → verify results.
Uses real in-memory SQLite databases (not mocks).

Validates: Requirements 5.2, 5.3
"""

import os
import tempfile
from decimal import Decimal

import pytest

from src.repositories.database_manager import DatabaseManager
from src.repositories.category_repository import CategoryRepository
from src.repositories.transaction_repository import TransactionRepository
from src.services.transaction_service import TransactionService, TransactionInput
from src.services.category_service import CategoryService
from src.services.summary_service import SummaryService
from src.services.export_service import ExportService


@pytest.fixture
def stack():
    """Set up the full application stack with an in-memory SQLite database.

    Returns a dict with all services and repositories wired together.
    """
    db_manager = DatabaseManager(":memory:")
    db_manager.initialize()

    category_repo = CategoryRepository(db_manager)
    transaction_repo = TransactionRepository(db_manager)

    transaction_service = TransactionService(transaction_repo, category_repo)
    category_service = CategoryService(category_repo, transaction_repo)
    summary_service = SummaryService(transaction_repo, category_repo)
    export_service = ExportService(transaction_repo, category_repo)

    yield {
        "db_manager": db_manager,
        "category_repo": category_repo,
        "transaction_repo": transaction_repo,
        "transaction_service": transaction_service,
        "category_service": category_service,
        "summary_service": summary_service,
        "export_service": export_service,
    }

    db_manager.close()


def _get_category_id(stack, name: str) -> int:
    """Helper to look up a category ID by name."""
    cat = stack["category_repo"].find_by_name(name)
    assert cat is not None, f"Category '{name}' not found"
    return cat.id


@pytest.mark.integration
class TestTransactionLifecycle:
    """Test full flow: add → verify in summary → edit → verify → delete → verify."""

    def test_add_verify_edit_delete_transaction(self, stack):
        """Full transaction lifecycle through services with real database."""
        transaction_service = stack["transaction_service"]
        summary_service = stack["summary_service"]
        groceries_id = _get_category_id(stack, "Groceries")

        # Step 1: Add a transaction
        add_result = transaction_service.add_transaction(
            TransactionInput(
                date="15/01/2025",
                amount="85,50",
                category_id=groceries_id,
                type="expense",
                description="Weekly groceries",
            )
        )
        assert add_result.is_ok
        txn = add_result.value
        assert txn.id is not None
        txn_id = txn.id

        # Step 2: Verify transaction appears in monthly summary
        summary = summary_service.get_monthly_summary(2025, 1)
        assert summary.total_expenses == Decimal("85.50")
        assert summary.total_income == Decimal("0")
        assert summary.net_balance == Decimal("-85.50")
        assert len(summary.transactions) == 1
        assert summary.transactions[0].id == txn_id
        assert summary.transactions[0].description == "Weekly groceries"

        # Step 3: Edit the transaction
        edit_result = transaction_service.edit_transaction(
            txn_id,
            TransactionInput(
                date="16/01/2025",
                amount="92,00",
                category_id=groceries_id,
                type="expense",
                description="Updated groceries",
            ),
        )
        assert edit_result.is_ok

        # Step 4: Verify changes in summary
        summary = summary_service.get_monthly_summary(2025, 1)
        assert summary.total_expenses == Decimal("92.00")
        assert len(summary.transactions) == 1
        assert summary.transactions[0].amount == Decimal("92.00")
        assert summary.transactions[0].description == "Updated groceries"

        # Step 5: Delete the transaction
        deleted = transaction_service.delete_transaction(txn_id)
        assert deleted is True

        # Step 6: Verify removal from summary
        summary = summary_service.get_monthly_summary(2025, 1)
        assert summary.total_expenses == Decimal("0")
        assert summary.total_income == Decimal("0")
        assert summary.net_balance == Decimal("0")
        assert len(summary.transactions) == 0

    def test_multiple_transactions_summary_accuracy(self, stack):
        """Adding multiple transactions produces correct summary totals."""
        transaction_service = stack["transaction_service"]
        summary_service = stack["summary_service"]
        salary_id = _get_category_id(stack, "Salary")
        rent_id = _get_category_id(stack, "Rent")
        groceries_id = _get_category_id(stack, "Groceries")

        # Add income
        result = transaction_service.add_transaction(
            TransactionInput(
                date="01/03/2025",
                amount="3000",
                category_id=salary_id,
                type="income",
                description="March salary",
            )
        )
        assert result.is_ok

        # Add expenses
        result = transaction_service.add_transaction(
            TransactionInput(
                date="05/03/2025",
                amount="800",
                category_id=rent_id,
                type="expense",
                description="March rent",
            )
        )
        assert result.is_ok

        result = transaction_service.add_transaction(
            TransactionInput(
                date="10/03/2025",
                amount="150,75",
                category_id=groceries_id,
                type="expense",
                description="Groceries",
            )
        )
        assert result.is_ok

        # Verify summary
        summary = summary_service.get_monthly_summary(2025, 3)
        assert summary.total_income == Decimal("3000.00")
        assert summary.total_expenses == Decimal("950.75")
        assert summary.net_balance == Decimal("2049.25")
        assert len(summary.transactions) == 3

    def test_edit_with_invalid_data_preserves_original(self, stack):
        """Editing with invalid data does not change the stored transaction."""
        transaction_service = stack["transaction_service"]
        salary_id = _get_category_id(stack, "Salary")

        # Add a valid transaction
        add_result = transaction_service.add_transaction(
            TransactionInput(
                date="20/02/2025",
                amount="500",
                category_id=salary_id,
                type="income",
                description="Freelance",
            )
        )
        assert add_result.is_ok
        txn_id = add_result.value.id

        # Attempt edit with invalid amount
        edit_result = transaction_service.edit_transaction(
            txn_id,
            TransactionInput(
                date="20/02/2025",
                amount="invalid",
                category_id=salary_id,
                type="income",
                description="Freelance updated",
            ),
        )
        assert edit_result.is_error

        # Verify original is preserved
        summary = stack["summary_service"].get_monthly_summary(2025, 2)
        assert len(summary.transactions) == 1
        assert summary.transactions[0].amount == Decimal("500.00")
        assert summary.transactions[0].description == "Freelance"


@pytest.mark.integration
class TestCategoryLifecycle:
    """Test category lifecycle: create → use in transaction → delete with reassignment → verify."""

    def test_create_use_delete_with_reassignment(self, stack):
        """Full category lifecycle with transaction reassignment to Other."""
        category_service = stack["category_service"]
        transaction_service = stack["transaction_service"]
        summary_service = stack["summary_service"]

        # Step 1: Create a new category
        create_result = category_service.create_category("Dining Out")
        assert create_result.is_ok
        dining_id = create_result.value.id

        # Step 2: Use the category in a transaction
        add_result = transaction_service.add_transaction(
            TransactionInput(
                date="10/04/2025",
                amount="45,00",
                category_id=dining_id,
                type="expense",
                description="Restaurant dinner",
            )
        )
        assert add_result.is_ok
        txn_id = add_result.value.id

        # Verify transaction is in summary with correct category
        summary = summary_service.get_monthly_summary(2025, 4)
        assert len(summary.transactions) == 1
        assert summary.transactions[0].category_id == dining_id

        # Step 3: Attempt delete without confirmation (should warn)
        delete_result = category_service.delete_category(dining_id, confirmed=False)
        assert delete_result.is_error
        assert "transaction" in delete_result.error.lower()

        # Step 4: Confirm deletion (reassigns to Other)
        delete_result = category_service.delete_category(dining_id, confirmed=True)
        assert delete_result.is_ok

        # Step 5: Verify category is gone
        all_categories = category_service.get_all_categories()
        category_names = [c.name for c in all_categories]
        assert "Dining Out" not in category_names

        # Step 6: Verify transaction was reassigned to "Other"
        other_id = _get_category_id(stack, "Other")
        summary = summary_service.get_monthly_summary(2025, 4)
        assert len(summary.transactions) == 1
        assert summary.transactions[0].category_id == other_id
        assert summary.transactions[0].description == "Restaurant dinner"

    def test_delete_category_without_transactions(self, stack):
        """Deleting a category with no transactions removes it immediately."""
        category_service = stack["category_service"]

        # Create a category
        create_result = category_service.create_category("Hobbies")
        assert create_result.is_ok
        hobbies_id = create_result.value.id

        # Delete without confirmation (no transactions, should succeed)
        delete_result = category_service.delete_category(hobbies_id, confirmed=False)
        assert delete_result.is_ok

        # Verify it's gone
        all_categories = category_service.get_all_categories()
        category_names = [c.name for c in all_categories]
        assert "Hobbies" not in category_names

    def test_cannot_delete_other_category(self, stack):
        """The 'Other' category cannot be deleted."""
        category_service = stack["category_service"]
        other_id = _get_category_id(stack, "Other")

        delete_result = category_service.delete_category(other_id, confirmed=True)
        assert delete_result.is_error
        assert "Other" in delete_result.error

    def test_duplicate_category_rejected(self, stack):
        """Creating a category with a duplicate name (case-insensitive) is rejected."""
        category_service = stack["category_service"]

        # Create a category
        result = category_service.create_category("Travel")
        assert result.is_ok

        # Try to create with same name, different case
        result = category_service.create_category("TRAVEL")
        assert result.is_error
        assert "already exists" in result.error.lower()


@pytest.mark.integration
class TestExportFlow:
    """Test export flow: add transactions → export → verify CSV content."""

    def test_export_transactions_to_csv(self, stack):
        """Full export flow produces correct CSV with EU formatting."""
        transaction_service = stack["transaction_service"]
        export_service = stack["export_service"]
        salary_id = _get_category_id(stack, "Salary")
        groceries_id = _get_category_id(stack, "Groceries")
        rent_id = _get_category_id(stack, "Rent")

        # Add transactions for May 2025
        transaction_service.add_transaction(
            TransactionInput(
                date="01/05/2025",
                amount="2500",
                category_id=salary_id,
                type="income",
                description="Monthly salary",
            )
        )
        transaction_service.add_transaction(
            TransactionInput(
                date="05/05/2025",
                amount="120,50",
                category_id=groceries_id,
                type="expense",
                description="Weekly groceries",
            )
        )
        transaction_service.add_transaction(
            TransactionInput(
                date="03/05/2025",
                amount="750",
                category_id=rent_id,
                type="expense",
                description="May rent",
            )
        )

        # Export to a temporary file
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False
        ) as tmp:
            tmp_path = tmp.name

        try:
            result = export_service.export_month_to_csv(2025, 5, tmp_path)
            assert result.is_ok

            # Read and verify CSV content
            with open(tmp_path, "r", encoding="utf-8") as f:
                content = f.read()

            lines = content.strip().split("\n")

            # Verify header
            assert lines[0] == "Date;Type;Category;Amount;Description"

            # Verify data rows (sorted by date ascending)
            assert len(lines) == 4  # header + 3 transactions

            # First row: 01/05/2025 salary
            parts = lines[1].split(";")
            assert parts[0] == "01/05/2025"
            assert parts[1] == "income"
            assert parts[2] == "Salary"
            assert parts[3] == "2500,00"
            assert parts[4] == "Monthly salary"

            # Second row: 03/05/2025 rent
            parts = lines[2].split(";")
            assert parts[0] == "03/05/2025"
            assert parts[1] == "expense"
            assert parts[2] == "Rent"
            assert parts[3] == "750,00"
            assert parts[4] == "May rent"

            # Third row: 05/05/2025 groceries
            parts = lines[3].split(";")
            assert parts[0] == "05/05/2025"
            assert parts[1] == "expense"
            assert parts[2] == "Groceries"
            assert parts[3] == "120,50"
            assert parts[4] == "Weekly groceries"
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_export_empty_month_returns_error(self, stack):
        """Exporting a month with no transactions returns an error."""
        export_service = stack["export_service"]

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False
        ) as tmp:
            tmp_path = tmp.name

        try:
            result = export_service.export_month_to_csv(2025, 12, tmp_path)
            assert result.is_error
            assert "no data" in result.error.lower()
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_export_after_edit_reflects_changes(self, stack):
        """Editing a transaction and re-exporting reflects the updated values."""
        transaction_service = stack["transaction_service"]
        export_service = stack["export_service"]
        salary_id = _get_category_id(stack, "Salary")

        # Add a transaction
        add_result = transaction_service.add_transaction(
            TransactionInput(
                date="15/06/2025",
                amount="1000",
                category_id=salary_id,
                type="income",
                description="Original",
            )
        )
        assert add_result.is_ok
        txn_id = add_result.value.id

        # Edit the transaction
        edit_result = transaction_service.edit_transaction(
            txn_id,
            TransactionInput(
                date="15/06/2025",
                amount="1500",
                category_id=salary_id,
                type="income",
                description="Updated",
            ),
        )
        assert edit_result.is_ok

        # Export and verify
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False
        ) as tmp:
            tmp_path = tmp.name

        try:
            result = export_service.export_month_to_csv(2025, 6, tmp_path)
            assert result.is_ok

            with open(tmp_path, "r", encoding="utf-8") as f:
                content = f.read()

            lines = content.strip().split("\n")
            assert len(lines) == 2  # header + 1 transaction

            parts = lines[1].split(";")
            assert parts[3] == "1500,00"
            assert parts[4] == "Updated"
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
