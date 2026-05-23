"""Service for managing recurring transactions and generating monthly entries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from src.models.recurring import RecurringTransaction
from src.models.result import Ok, Err, Result
from src.models.transaction import Transaction
from src.repositories.category_repository import CategoryRepository
from src.repositories.recurring_repository import RecurringRepository
from src.repositories.transaction_repository import TransactionRepository


class RecurringService:
    """Manages recurring transactions and generates monthly entries from them."""

    def __init__(
        self,
        recurring_repo: RecurringRepository,
        transaction_repo: TransactionRepository,
        category_repo: CategoryRepository,
    ):
        self._recurring_repo = recurring_repo
        self._transaction_repo = transaction_repo
        self._category_repo = category_repo

    def add_recurring(
        self,
        name: str,
        amount: Decimal,
        category_id: int,
        txn_type: str,
        day_of_month: int,
        frequency_months: int = 1,
    ) -> Result[RecurringTransaction, str]:
        """Add a new recurring transaction.

        Args:
            name: Description (e.g., "Netflix", "Electricity").
            amount: Monthly amount (positive).
            category_id: Category ID.
            txn_type: "income" or "expense".
            day_of_month: Day of month to generate (1-28).
            frequency_months: How often in months (1=monthly, 2=bimonthly, 3=quarterly, 6=half-yearly, 12=yearly).

        Returns:
            Ok(RecurringTransaction) on success, Err(message) on failure.
        """
        # Validate name
        if not name or not name.strip():
            return Err("Please enter a name for the recurring transaction.")
        name = name.strip()
        if len(name) > 100:
            return Err("Name must be 100 characters or fewer.")

        # Validate amount
        if amount <= 0:
            return Err("Amount must be positive.")
        if amount > Decimal("999999999.99"):
            return Err("Amount exceeds maximum allowed value.")

        # Validate type
        if txn_type not in ("income", "expense"):
            return Err("Type must be 'income' or 'expense'.")

        # Validate day
        if day_of_month < 1 or day_of_month > 28:
            return Err("Day of month must be between 1 and 28.")

        # Validate frequency
        if frequency_months < 1 or frequency_months > 12:
            return Err("Frequency must be between 1 and 12 months.")

        # Validate category exists
        categories = self._category_repo.find_all()
        if not any(c.id == category_id for c in categories):
            return Err("Please select a valid category.")

        recurring = RecurringTransaction(
            id=None,
            name=name,
            amount=amount,
            category_id=category_id,
            type=txn_type,
            day_of_month=day_of_month,
            frequency_months=frequency_months,
            is_active=True,
        )

        new_id = self._recurring_repo.insert(recurring)
        recurring.id = new_id
        return Ok(recurring)

    def delete_recurring(self, recurring_id: int) -> None:
        """Delete a recurring transaction."""
        self._recurring_repo.delete(recurring_id)

    def toggle_active(self, recurring_id: int) -> None:
        """Toggle a recurring transaction's active state."""
        all_recurring = self._recurring_repo.find_all()
        for r in all_recurring:
            if r.id == recurring_id:
                r.is_active = not r.is_active
                self._recurring_repo.update(r)
                break

    def get_all(self) -> list[RecurringTransaction]:
        """Return all recurring transactions."""
        return self._recurring_repo.find_all()

    def generate_for_month(self, year: int, month: int) -> int:
        """Generate transactions from active recurring items for a given month.

        Only generates if:
        1. A matching transaction doesn't already exist for that month
        2. The month aligns with the item's frequency (e.g., quarterly items
           only generate every 3 months starting from January)

        Args:
            year: The year to generate for.
            month: The month to generate for (1-12).

        Returns:
            The number of transactions generated.
        """
        active = self._recurring_repo.find_active()
        existing = self._transaction_repo.find_by_month(year, month)

        generated = 0
        for recurring in active:
            # Check frequency: item generates if (month - 1) % frequency == 0
            # This means: freq=1 → every month, freq=2 → Jan,Mar,May..., freq=3 → Jan,Apr,Jul,Oct
            # freq=6 → Jan,Jul, freq=12 → Jan only
            if (month - 1) % recurring.frequency_months != 0:
                continue

            # Check if already generated (look for "[recurring]" marker in description)
            marker = f"[recurring: {recurring.name}]"
            already_exists = any(marker in t.description for t in existing)

            if already_exists:
                continue

            # Determine the date (use day_of_month, clamped to valid range)
            try:
                txn_date = date(year, month, recurring.day_of_month)
            except ValueError:
                # Day doesn't exist in this month (e.g., 29, 30, 31 in Feb)
                # Use last day of month
                import calendar
                last_day = calendar.monthrange(year, month)[1]
                txn_date = date(year, month, min(recurring.day_of_month, last_day))

            # Create the transaction
            transaction = Transaction(
                id=None,
                date=txn_date,
                amount=recurring.amount,
                category_id=recurring.category_id,
                type=recurring.type,
                description=f"{recurring.name} {marker}",
            )
            self._transaction_repo.insert(transaction)
            generated += 1

        return generated
