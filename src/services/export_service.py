"""Service for exporting monthly transaction data to CSV."""

from __future__ import annotations

import os
import tempfile

from src.models.result import Ok, Err, Result
from src.repositories.transaction_repository import TransactionRepository
from src.repositories.category_repository import CategoryRepository
from src.services.format_utils import FormatUtils


class ExportService:
    """Generates CSV exports of monthly transaction data."""

    def __init__(
        self,
        transaction_repo: TransactionRepository,
        category_repo: CategoryRepository,
    ):
        self._transaction_repo = transaction_repo
        self._category_repo = category_repo

    def export_month_to_csv(
        self, year: int, month: int, file_path: str
    ) -> Result[None, str]:
        """Export transactions for a month to CSV with EU formatting.

        Uses semicolon delimiter, DD/MM/YYYY dates, comma decimal separator.
        Returns error if no transactions exist for the month.
        Writes to a temporary file first, then moves to target path to avoid corruption.
        """
        # Fetch transactions for the month
        transactions = self._transaction_repo.find_by_month(year, month)

        if not transactions:
            return Err("No data available to export for this month.")

        # Build category ID -> name mapping
        categories = self._category_repo.find_all()
        category_map = {cat.id: cat.name for cat in categories}

        # Sort transactions by date ascending for export
        sorted_transactions = sorted(transactions, key=lambda t: t.date)

        # Build CSV content
        lines: list[str] = []
        lines.append("Date;Type;Category;Amount;Description")

        for txn in sorted_transactions:
            date_str = FormatUtils.format_date(txn.date)
            type_str = txn.type
            category_name = category_map.get(txn.category_id, "Unknown")
            amount_str = FormatUtils.format_amount_csv(txn.amount)
            description = txn.description

            lines.append(
                f"{date_str};{type_str};{category_name};{amount_str};{description}"
            )

        csv_content = "\n".join(lines) + "\n"

        # Write to temporary file first, then move to target path
        try:
            target_dir = os.path.dirname(os.path.abspath(file_path))
            os.makedirs(target_dir, exist_ok=True)

            # Create temp file in the same directory as target for atomic move
            fd, tmp_path = tempfile.mkstemp(
                suffix=".csv.tmp", dir=target_dir
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                    tmp_file.write(csv_content)

                # Move temp file to target path (atomic on same filesystem)
                # Use replace for cross-platform atomic rename
                os.replace(tmp_path, os.path.abspath(file_path))
            except Exception:
                # Clean up temp file on failure
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                raise
        except OSError as e:
            return Err(f"Failed to write export file: {e}")

        return Ok(None)
