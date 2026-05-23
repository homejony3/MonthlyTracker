"""Unit tests for SummaryService."""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from src.models.transaction import Transaction
from src.repositories.database_manager import DatabaseManager
from src.repositories.category_repository import CategoryRepository
from src.repositories.transaction_repository import TransactionRepository
from src.services.summary_service import CategoryBreakdown, MonthlySummary, SummaryService


@pytest.fixture
def transaction_repo(seeded_db):
    """Create a TransactionRepository backed by the seeded in-memory database."""
    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = seeded_db
    return TransactionRepository(db_manager)


@pytest.fixture
def category_repo(seeded_db):
    """Create a CategoryRepository backed by the seeded in-memory database."""
    db_manager = MagicMock(spec=DatabaseManager)
    db_manager.get_connection.return_value = seeded_db
    return CategoryRepository(db_manager)


@pytest.fixture
def summary_service(transaction_repo, category_repo):
    """Create a SummaryService with real repositories."""
    return SummaryService(transaction_repo, category_repo)


class TestGetMonthlySummaryEmpty:
    """Test summary for months with no transactions."""

    def test_empty_month_returns_zero_totals(self, summary_service):
        summary = summary_service.get_monthly_summary(2025, 6)
        assert summary.total_income == Decimal("0")
        assert summary.total_expenses == Decimal("0")
        assert summary.net_balance == Decimal("0")

    def test_empty_month_returns_empty_transactions(self, summary_service):
        summary = summary_service.get_monthly_summary(2025, 6)
        assert summary.transactions == []

    def test_empty_month_returns_empty_breakdown(self, summary_service):
        summary = summary_service.get_monthly_summary(2025, 6)
        assert summary.category_breakdown == []

    def test_empty_month_has_correct_year_and_month(self, summary_service):
        summary = summary_service.get_monthly_summary(2025, 6)
        assert summary.year == 2025
        assert summary.month == 6


class TestGetMonthlySummaryTotals:
    """Test income, expense, and net balance calculations."""

    def test_single_income_transaction(self, summary_service, transaction_repo, category_ids):
        txn = Transaction(
            id=None,
            date=date(2025, 3, 15),
            amount=Decimal("2500.00"),
            category_id=category_ids["Salary"],
            type="income",
            description="March salary",
        )
        transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 3)
        assert summary.total_income == Decimal("2500.00")
        assert summary.total_expenses == Decimal("0")
        assert summary.net_balance == Decimal("2500.00")

    def test_single_expense_transaction(self, summary_service, transaction_repo, category_ids):
        txn = Transaction(
            id=None,
            date=date(2025, 3, 10),
            amount=Decimal("85.50"),
            category_id=category_ids["Groceries"],
            type="expense",
            description="Weekly groceries",
        )
        transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 3)
        assert summary.total_income == Decimal("0")
        assert summary.total_expenses == Decimal("85.50")
        assert summary.net_balance == Decimal("-85.50")

    def test_mixed_income_and_expenses(self, summary_service, transaction_repo, category_ids):
        transactions = [
            Transaction(None, date(2025, 3, 1), Decimal("3000.00"), category_ids["Salary"], "income", "Salary"),
            Transaction(None, date(2025, 3, 5), Decimal("750.00"), category_ids["Rent"], "expense", "Rent"),
            Transaction(None, date(2025, 3, 10), Decimal("100.00"), category_ids["Groceries"], "expense", "Food"),
            Transaction(None, date(2025, 3, 15), Decimal("500.00"), category_ids["Salary"], "income", "Freelance"),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 3)
        assert summary.total_income == Decimal("3500.00")
        assert summary.total_expenses == Decimal("850.00")
        assert summary.net_balance == Decimal("2650.00")


class TestGetMonthlySummaryTransactions:
    """Test that transactions are returned sorted by date descending."""

    def test_transactions_sorted_by_date_descending(self, summary_service, transaction_repo, category_ids):
        dates_to_insert = [date(2025, 4, 5), date(2025, 4, 20), date(2025, 4, 10)]
        for d in dates_to_insert:
            txn = Transaction(
                id=None,
                date=d,
                amount=Decimal("100.00"),
                category_id=category_ids["Salary"],
                type="income",
                description=f"Day {d.day}",
            )
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 4)
        assert len(summary.transactions) == 3
        assert summary.transactions[0].date == date(2025, 4, 20)
        assert summary.transactions[1].date == date(2025, 4, 10)
        assert summary.transactions[2].date == date(2025, 4, 5)


class TestCategoryBreakdown:
    """Test category breakdown computation."""

    def test_single_category_expense(self, summary_service, transaction_repo, category_ids):
        txn = Transaction(
            id=None,
            date=date(2025, 5, 10),
            amount=Decimal("200.00"),
            category_id=category_ids["Groceries"],
            type="expense",
            description="Food",
        )
        transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        assert len(summary.category_breakdown) == 1
        assert summary.category_breakdown[0].category_name == "Groceries"
        assert summary.category_breakdown[0].total_amount == Decimal("200.00")
        assert summary.category_breakdown[0].percentage == Decimal("100.0")

    def test_multiple_categories_sorted_by_amount_descending(
        self, summary_service, transaction_repo, category_ids
    ):
        transactions = [
            Transaction(None, date(2025, 5, 1), Decimal("100.00"), category_ids["Groceries"], "expense", ""),
            Transaction(None, date(2025, 5, 2), Decimal("500.00"), category_ids["Rent"], "expense", ""),
            Transaction(None, date(2025, 5, 3), Decimal("50.00"), category_ids["Transport"], "expense", ""),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        assert len(summary.category_breakdown) == 3
        # Sorted by amount descending
        assert summary.category_breakdown[0].category_name == "Rent"
        assert summary.category_breakdown[0].total_amount == Decimal("500.00")
        assert summary.category_breakdown[1].category_name == "Groceries"
        assert summary.category_breakdown[1].total_amount == Decimal("100.00")
        assert summary.category_breakdown[2].category_name == "Transport"
        assert summary.category_breakdown[2].total_amount == Decimal("50.00")

    def test_percentages_computed_correctly(self, summary_service, transaction_repo, category_ids):
        # Total expenses = 200. Groceries = 150 (75%), Rent = 50 (25%)
        transactions = [
            Transaction(None, date(2025, 5, 1), Decimal("150.00"), category_ids["Groceries"], "expense", ""),
            Transaction(None, date(2025, 5, 2), Decimal("50.00"), category_ids["Rent"], "expense", ""),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        assert summary.category_breakdown[0].percentage == Decimal("75.0")
        assert summary.category_breakdown[1].percentage == Decimal("25.0")

    def test_percentage_rounded_to_one_decimal(self, summary_service, transaction_repo, category_ids):
        # Total = 300. Groceries = 100 (33.3%), Rent = 200 (66.7%)
        transactions = [
            Transaction(None, date(2025, 5, 1), Decimal("100.00"), category_ids["Groceries"], "expense", ""),
            Transaction(None, date(2025, 5, 2), Decimal("200.00"), category_ids["Rent"], "expense", ""),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        # Rent: 200/300 * 100 = 66.666... -> 66.7
        assert summary.category_breakdown[0].percentage == Decimal("66.7")
        # Groceries: 100/300 * 100 = 33.333... -> 33.3
        assert summary.category_breakdown[1].percentage == Decimal("33.3")

    def test_income_transactions_excluded_from_breakdown(
        self, summary_service, transaction_repo, category_ids
    ):
        transactions = [
            Transaction(None, date(2025, 5, 1), Decimal("3000.00"), category_ids["Salary"], "income", ""),
            Transaction(None, date(2025, 5, 2), Decimal("100.00"), category_ids["Groceries"], "expense", ""),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        # Only expense categories in breakdown
        assert len(summary.category_breakdown) == 1
        assert summary.category_breakdown[0].category_name == "Groceries"

    def test_categories_with_zero_expenses_omitted(
        self, summary_service, transaction_repo, category_ids
    ):
        # Only Groceries has expenses; Rent has none
        txn = Transaction(
            id=None,
            date=date(2025, 5, 1),
            amount=Decimal("100.00"),
            category_id=category_ids["Groceries"],
            type="expense",
            description="",
        )
        transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        category_names = [cb.category_name for cb in summary.category_breakdown]
        assert "Groceries" in category_names
        assert "Rent" not in category_names
        assert "Salary" not in category_names

    def test_multiple_expenses_same_category_aggregated(
        self, summary_service, transaction_repo, category_ids
    ):
        transactions = [
            Transaction(None, date(2025, 5, 1), Decimal("50.00"), category_ids["Groceries"], "expense", ""),
            Transaction(None, date(2025, 5, 5), Decimal("75.00"), category_ids["Groceries"], "expense", ""),
            Transaction(None, date(2025, 5, 10), Decimal("25.00"), category_ids["Groceries"], "expense", ""),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        assert len(summary.category_breakdown) == 1
        assert summary.category_breakdown[0].total_amount == Decimal("150.00")
        assert summary.category_breakdown[0].percentage == Decimal("100.0")

    def test_three_categories_percentages_sum_close_to_100(
        self, summary_service, transaction_repo, category_ids
    ):
        """Three categories with amounts that produce non-trivial percentages."""
        # Total = 1000. Rent=500 (50.0%), Groceries=300 (30.0%), Transport=200 (20.0%)
        transactions = [
            Transaction(None, date(2025, 5, 1), Decimal("500.00"), category_ids["Rent"], "expense", ""),
            Transaction(None, date(2025, 5, 2), Decimal("300.00"), category_ids["Groceries"], "expense", ""),
            Transaction(None, date(2025, 5, 3), Decimal("200.00"), category_ids["Transport"], "expense", ""),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        assert len(summary.category_breakdown) == 3
        assert summary.category_breakdown[0].category_name == "Rent"
        assert summary.category_breakdown[0].percentage == Decimal("50.0")
        assert summary.category_breakdown[1].category_name == "Groceries"
        assert summary.category_breakdown[1].percentage == Decimal("30.0")
        assert summary.category_breakdown[2].category_name == "Transport"
        assert summary.category_breakdown[2].percentage == Decimal("20.0")

    def test_percentages_with_repeating_decimals(
        self, summary_service, transaction_repo, category_ids
    ):
        """Three equal expenses produce 33.3% each (rounding)."""
        # Total = 300. Each category = 100 -> 33.3%
        transactions = [
            Transaction(None, date(2025, 5, 1), Decimal("100.00"), category_ids["Rent"], "expense", ""),
            Transaction(None, date(2025, 5, 2), Decimal("100.00"), category_ids["Groceries"], "expense", ""),
            Transaction(None, date(2025, 5, 3), Decimal("100.00"), category_ids["Transport"], "expense", ""),
        ]
        for txn in transactions:
            transaction_repo.insert(txn)

        summary = summary_service.get_monthly_summary(2025, 5)
        assert len(summary.category_breakdown) == 3
        # Each should be 33.3% (100/300 * 100 = 33.333... rounded to 33.3)
        for cb in summary.category_breakdown:
            assert cb.percentage == Decimal("33.3")
