"""Service for computing monthly summaries and category breakdowns."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from src.models.transaction import Transaction
from src.repositories.category_repository import CategoryRepository
from src.repositories.transaction_repository import TransactionRepository


@dataclass
class CategoryBreakdown:
    """Breakdown of expenses for a single category."""

    category_name: str
    total_amount: Decimal
    percentage: Decimal  # Rounded to 1 decimal place


@dataclass
class MonthlySummary:
    """Aggregated view of income, expenses, and balance for a given month."""

    year: int
    month: int
    total_income: Decimal
    total_expenses: Decimal
    net_balance: Decimal
    transactions: list[Transaction]
    category_breakdown: list[CategoryBreakdown]


class SummaryService:
    """Computes monthly summaries and category breakdowns."""

    def __init__(
        self,
        transaction_repo: TransactionRepository,
        category_repo: CategoryRepository,
    ):
        self._transaction_repo = transaction_repo
        self._category_repo = category_repo

    def get_monthly_summary(self, year: int, month: int) -> MonthlySummary:
        """Compute full summary for a given month.

        Returns a MonthlySummary with total income, total expenses, net balance,
        transactions sorted by date descending, and category breakdown of expenses.
        Returns zeros and empty lists for months with no transactions.
        """
        transactions = self._transaction_repo.find_by_month(year, month)

        total_income = Decimal("0")
        total_expenses = Decimal("0")

        for txn in transactions:
            if txn.type == "income":
                total_income += txn.amount
            elif txn.type == "expense":
                total_expenses += txn.amount

        net_balance = total_income - total_expenses

        category_breakdown = self._compute_category_breakdown(transactions)

        return MonthlySummary(
            year=year,
            month=month,
            total_income=total_income,
            total_expenses=total_expenses,
            net_balance=net_balance,
            transactions=transactions,
            category_breakdown=category_breakdown,
        )

    def _compute_category_breakdown(
        self, transactions: list[Transaction]
    ) -> list[CategoryBreakdown]:
        """Group expenses by category, compute totals and percentages.

        - Only includes categories with at least one expense
        - Percentages are rounded to 1 decimal place
        - Sorted by total amount descending (highest spending first)
        """
        # Build a map of category_id -> total expense amount
        category_totals: dict[int, Decimal] = {}
        for txn in transactions:
            if txn.type == "expense":
                category_totals[txn.category_id] = (
                    category_totals.get(txn.category_id, Decimal("0")) + txn.amount
                )

        # No expenses means empty breakdown
        if not category_totals:
            return []

        total_expenses = sum(category_totals.values())

        # Build a lookup of category_id -> category_name
        all_categories = self._category_repo.find_all()
        category_names: dict[int, str] = {
            cat.id: cat.name for cat in all_categories if cat.id is not None
        }

        # Build breakdown entries
        breakdown: list[CategoryBreakdown] = []
        for category_id, amount in category_totals.items():
            percentage = (amount / total_expenses * Decimal("100")).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            )
            category_name = category_names.get(category_id, "Unknown")
            breakdown.append(
                CategoryBreakdown(
                    category_name=category_name,
                    total_amount=amount,
                    percentage=percentage,
                )
            )

        # Sort by amount descending
        breakdown.sort(key=lambda cb: cb.total_amount, reverse=True)

        return breakdown
