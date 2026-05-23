"""Recurring transaction model."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass
class RecurringTransaction:
    """A recurring monthly transaction (subscription, bill, salary, etc.)."""

    id: int | None
    name: str  # e.g., "Netflix", "Electricity", "Salary"
    amount: Decimal  # Always positive
    category_id: int
    type: str  # "income" or "expense"
    day_of_month: int  # 1-28 (day to generate the transaction)
    frequency_months: int  # How often: 1=monthly, 2=every 2 months, 6=half-yearly, 12=yearly
    is_active: bool  # Whether this recurring item is currently active
