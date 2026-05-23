"""Transaction business logic service."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from src.models.result import Ok, Err, Result
from src.models.transaction import Transaction
from src.repositories.category_repository import CategoryRepository
from src.repositories.transaction_repository import TransactionRepository
from src.services.format_utils import FormatUtils


@dataclass
class TransactionInput:
    """Raw user input for creating or editing a transaction."""

    date: str | None  # DD/MM/YYYY or None for today
    amount: str  # Raw user input (accepts comma or period decimal)
    category_id: int | None
    type: str  # "income" or "expense"
    description: str  # Max 200 chars


class TransactionService:
    """Handles transaction validation and persistence orchestration."""

    def __init__(
        self,
        transaction_repo: TransactionRepository,
        category_repo: CategoryRepository,
    ):
        self._transaction_repo = transaction_repo
        self._category_repo = category_repo

    def add_transaction(self, input: TransactionInput) -> Result[Transaction, str]:
        """Validate input and persist a new transaction. Returns error message on failure."""
        # Validate all fields
        validation = self._validate_input(input)
        if validation.is_error:
            return validation  # type: ignore[return-value]

        # Extract validated values
        validated_date, validated_amount = validation.value  # type: ignore[union-attr]

        # Build the transaction
        transaction = Transaction(
            id=None,
            date=validated_date,
            amount=validated_amount,
            category_id=input.category_id,  # type: ignore[arg-type]
            type=input.type,
            description=input.description,
        )

        # Persist
        try:
            txn_id = self._transaction_repo.insert(transaction)
            transaction.id = txn_id
            return Ok(transaction)
        except Exception as e:
            return Err(f"Failed to save transaction: {e}")

    def edit_transaction(
        self, transaction_id: int, input: TransactionInput
    ) -> Result[Transaction, str]:
        """Validate and update an existing transaction. Preserves original on failure."""
        # Validate all fields
        validation = self._validate_input(input)
        if validation.is_error:
            return validation  # type: ignore[return-value]

        # Extract validated values
        validated_date, validated_amount = validation.value  # type: ignore[union-attr]

        # Build the updated transaction
        transaction = Transaction(
            id=transaction_id,
            date=validated_date,
            amount=validated_amount,
            category_id=input.category_id,  # type: ignore[arg-type]
            type=input.type,
            description=input.description,
        )

        # Persist
        try:
            self._transaction_repo.update(transaction)
            return Ok(transaction)
        except Exception as e:
            return Err(f"Failed to update transaction: {e}")

    def delete_transaction(self, transaction_id: int) -> bool:
        """Delete a transaction by ID. Returns success status."""
        try:
            self._transaction_repo.delete(transaction_id)
            return True
        except Exception:
            return False

    def _validate_input(
        self, input: TransactionInput
    ) -> Result[tuple[date, Decimal], str]:
        """Validate all transaction input fields.

        Returns Ok((date, amount)) on success, Err(message) on failure.
        """
        # Validate date
        if input.date is None or input.date.strip() == "":
            validated_date = date.today()
        else:
            date_result = FormatUtils.parse_date(input.date)
            if date_result.is_error:
                return Err("Please enter a date in DD/MM/YYYY format.")
            validated_date = date_result.value  # type: ignore[union-attr]

        # Validate amount
        amount_result = FormatUtils.parse_amount(input.amount)
        if amount_result.is_error:
            return Err(
                "Invalid amount. Please enter a positive number up to 999.999.999,99."
            )
        validated_amount = amount_result.value  # type: ignore[union-attr]

        # Validate category
        if input.category_id is None:
            return Err("Please select a category.")

        # Verify category exists in the database
        categories = self._category_repo.find_all()
        category_ids = {cat.id for cat in categories}
        if input.category_id not in category_ids:
            return Err("Please select a category.")

        # Validate type
        if input.type not in ("income", "expense"):
            return Err("Please select a valid transaction type.")

        # Validate description length
        if len(input.description) > 200:
            return Err("Description must be 200 characters or fewer.")

        return Ok((validated_date, validated_amount))
