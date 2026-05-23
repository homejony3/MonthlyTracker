"""Unit tests for ExportService."""

import os
import tempfile
from datetime import date
from decimal import Decimal

import pytest

from src.models.transaction import Transaction
from src.models.category import Category
from src.models.result import Ok, Err
from src.repositories.database_manager import DatabaseManager
from src.repositories.transaction_repository import TransactionRepository
from src.repositories.category_repository import CategoryRepository
from src.services.export_service import ExportService


@pytest.fixture
def db_manager():
    """Create an in-memory database for testing."""
    manager = DatabaseManager(":memory:")
    manager.initialize()
    return manager


@pytest.fixture
def transaction_repo(db_manager):
    return TransactionRepository(db_manager)


@pytest.fixture
def category_repo(db_manager):
    return CategoryRepository(db_manager)


@pytest.fixture
def export_service(transaction_repo, category_repo):
    return ExportService(transaction_repo, category_repo)


@pytest.fixture
def sample_transactions(transaction_repo, category_repo):
    """Insert sample transactions and return them."""
    categories = category_repo.find_all()
    salary_cat = next(c for c in categories if c.name == "Salary")
    groceries_cat = next(c for c in categories if c.name == "Groceries")

    txn1 = Transaction(
        id=None,
        date=date(2025, 3, 5),
        amount=Decimal("2500.00"),
        category_id=salary_cat.id,
        type="income",
        description="Monthly salary",
    )
    txn2 = Transaction(
        id=None,
        date=date(2025, 3, 10),
        amount=Decimal("45.50"),
        category_id=groceries_cat.id,
        type="expense",
        description="Weekly groceries",
    )
    txn3 = Transaction(
        id=None,
        date=date(2025, 3, 1),
        amount=Decimal("1200.00"),
        category_id=next(c for c in categories if c.name == "Rent").id,
        type="expense",
        description="March rent",
    )

    transaction_repo.insert(txn1)
    transaction_repo.insert(txn2)
    transaction_repo.insert(txn3)

    return [txn1, txn2, txn3]


class TestExportService:
    """Tests for ExportService.export_month_to_csv."""

    def test_export_empty_month_returns_error(self, export_service):
        """Exporting a month with no transactions returns an error."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            result = export_service.export_month_to_csv(2025, 1, file_path)

            assert isinstance(result, Err)
            assert "No data available" in result.error
            assert not os.path.exists(file_path)

    def test_export_creates_csv_file(self, export_service, sample_transactions):
        """Exporting a month with transactions creates a CSV file."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            result = export_service.export_month_to_csv(2025, 3, file_path)

            assert isinstance(result, Ok)
            assert os.path.exists(file_path)

    def test_export_csv_header(self, export_service, sample_transactions):
        """CSV file starts with the correct header row."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            assert lines[0].strip() == "Date;Type;Category;Amount;Description"

    def test_export_csv_semicolon_delimiter(self, export_service, sample_transactions):
        """CSV uses semicolon as field delimiter."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # Each data row should have exactly 4 semicolons (5 fields)
            for line in lines:
                assert line.strip().count(";") == 4

    def test_export_sorted_by_date_ascending(self, export_service, sample_transactions):
        """Transactions in CSV are sorted by date ascending."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # Skip header, extract dates
            data_lines = [l.strip() for l in lines[1:] if l.strip()]
            dates = [l.split(";")[0] for l in data_lines]

            # Should be: 01/03/2025, 05/03/2025, 10/03/2025
            assert dates == ["01/03/2025", "05/03/2025", "10/03/2025"]

    def test_export_date_format_dd_mm_yyyy(self, export_service, sample_transactions):
        """Dates are formatted as DD/MM/YYYY."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            data_lines = [l.strip() for l in lines[1:] if l.strip()]
            for line in data_lines:
                date_field = line.split(";")[0]
                # Verify DD/MM/YYYY format
                parts = date_field.split("/")
                assert len(parts) == 3
                assert len(parts[0]) == 2
                assert len(parts[1]) == 2
                assert len(parts[2]) == 4

    def test_export_amount_comma_decimal(self, export_service, sample_transactions):
        """Amounts use comma as decimal separator without thousands separator."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            data_lines = [l.strip() for l in lines[1:] if l.strip()]
            amounts = [l.split(";")[3] for l in data_lines]

            # Sorted by date: Rent (1200,00), Salary (2500,00), Groceries (45,50)
            assert "1200,00" in amounts
            assert "2500,00" in amounts
            assert "45,50" in amounts

    def test_export_includes_category_names(self, export_service, sample_transactions):
        """CSV includes category names (not IDs)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            assert "Salary" in content
            assert "Groceries" in content
            assert "Rent" in content

    def test_export_includes_transaction_types(self, export_service, sample_transactions):
        """CSV includes transaction types."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            assert "income" in content
            assert "expense" in content

    def test_export_correct_row_count(self, export_service, sample_transactions):
        """CSV has header + one row per transaction."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                lines = [l for l in f.readlines() if l.strip()]

            # 1 header + 3 data rows
            assert len(lines) == 4

    def test_export_no_temp_file_left_on_success(self, export_service, sample_transactions):
        """No temporary file remains after successful export."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            # Only the target file should exist
            files = os.listdir(tmp_dir)
            assert files == ["export.csv"]

    def test_export_empty_month_does_not_create_file(self, export_service):
        """Exporting a month with no transactions should NOT create any file (Req 9.4)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            result = export_service.export_month_to_csv(2025, 12, file_path)

            assert isinstance(result, Err)
            # No file should exist at all
            assert not os.path.exists(file_path)
            assert os.listdir(tmp_dir) == []

    def test_export_file_write_to_nonexistent_directory(self, export_service, sample_transactions):
        """Exporting to a path with non-existent parent directory should create it."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            nested_path = os.path.join(tmp_dir, "subdir", "deep", "export.csv")
            result = export_service.export_month_to_csv(2025, 3, nested_path)

            assert isinstance(result, Ok)
            assert os.path.exists(nested_path)

    def test_export_correct_row_formatting(self, export_service, sample_transactions):
        """Verify exact formatting of a specific row in the CSV."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            export_service.export_month_to_csv(2025, 3, file_path)

            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # First data row should be the rent transaction (01/03/2025)
            first_data = lines[1].strip()
            assert first_data == "01/03/2025;expense;Rent;1200,00;March rent"

    def test_export_handles_empty_description(self, export_service, db_manager, transaction_repo, category_repo):
        """Transactions with empty descriptions export correctly."""
        categories = category_repo.find_all()
        salary_cat = next(c for c in categories if c.name == "Salary")

        txn = Transaction(
            id=None,
            date=date(2025, 4, 15),
            amount=Decimal("500.00"),
            category_id=salary_cat.id,
            type="income",
            description="",
        )
        transaction_repo.insert(txn)

        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            result = export_service.export_month_to_csv(2025, 4, file_path)

            assert isinstance(result, Ok)
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # Row should end with semicolon followed by empty description
            data_line = lines[1].strip()
            assert data_line == "15/04/2025;income;Salary;500,00;"

    def test_export_large_amount_no_thousands_separator(self, export_service, db_manager, transaction_repo, category_repo):
        """Large amounts in CSV should NOT have thousands separators."""
        categories = category_repo.find_all()
        salary_cat = next(c for c in categories if c.name == "Salary")

        txn = Transaction(
            id=None,
            date=date(2025, 4, 1),
            amount=Decimal("1234567.89"),
            category_id=salary_cat.id,
            type="income",
            description="Big payment",
        )
        transaction_repo.insert(txn)

        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "export.csv")
            result = export_service.export_month_to_csv(2025, 4, file_path)

            assert isinstance(result, Ok)
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Amount should be 1234567,89 (no dots for thousands)
            assert "1234567,89" in content
