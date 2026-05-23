from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass
class Transaction:
    """A single financial record representing either income or an expense."""

    id: int | None
    date: date
    amount: Decimal  # Always stored as positive value
    category_id: int
    type: str  # "income" or "expense"
    description: str  # 0-200 characters
