"""Service for category validation and management."""

import re

from src.models.category import Category
from src.models.result import Err, Ok, Result
from src.repositories.category_repository import CategoryRepository
from src.repositories.transaction_repository import TransactionRepository

# Regex: only letters, numbers, spaces, and hyphens allowed
_VALID_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9 \-]+$")


class CategoryService:
    """Handles category validation and management."""

    def __init__(
        self,
        category_repo: CategoryRepository,
        transaction_repo: TransactionRepository,
    ):
        self._category_repo = category_repo
        self._transaction_repo = transaction_repo

    def create_category(self, name: str) -> Result[Category, str]:
        """Validate and create a new category.

        Returns error on duplicate or invalid name.
        """
        # Strip leading/trailing whitespace for validation
        stripped = name.strip()

        # Validate length: 1–30 characters
        if len(stripped) < 1 or len(stripped) > 30:
            return Err(
                "Category name must be 1\u201330 characters using letters, numbers, spaces, or hyphens."
            )

        # Validate allowed characters
        if not _VALID_NAME_PATTERN.match(stripped):
            return Err(
                "Category name must be 1\u201330 characters using letters, numbers, spaces, or hyphens."
            )

        # Case-insensitive duplicate check
        existing = self._category_repo.find_by_name(stripped)
        if existing is not None:
            return Err("A category with this name already exists.")

        # Insert and return the new category
        new_id = self._category_repo.insert(stripped)
        category = Category(id=new_id, name=stripped, is_default=False)
        return Ok(category)

    def delete_category(
        self, category_id: int, confirmed: bool = False
    ) -> Result[None, str]:
        """Delete category.

        If has transactions and not confirmed, returns warning message.
        If confirmed, reassigns transactions to "Other" before deleting.
        Rejects deletion of the "Other" category.
        """
        # Check if this is the "Other" category
        other_category = self._category_repo.find_other_category()
        if category_id == other_category.id:
            return Err(
                "The 'Other' category cannot be deleted as it is the default fallback."
            )

        # Check if category has associated transactions
        transaction_count = self._transaction_repo.count_by_category(category_id)

        if transaction_count > 0 and not confirmed:
            return Err(
                f"This category has {transaction_count} transaction(s). "
                f"Deleting it will reassign them to 'Other'. Please confirm."
            )

        if transaction_count > 0 and confirmed:
            # Reassign transactions to "Other" before deleting
            self._transaction_repo.reassign_category(category_id, other_category.id)

        # Delete the category
        self._category_repo.delete(category_id)
        return Ok(None)

    def get_all_categories(self) -> list[Category]:
        """Return all categories sorted alphabetically."""
        return self._category_repo.find_all()
