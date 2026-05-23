"""EU formatting utilities for monetary values and dates."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from src.models.result import Ok, Err, Result


class FormatUtils:
    """EU formatting utilities for monetary values and dates."""

    _MIN_AMOUNT = Decimal("0.01")
    _MAX_AMOUNT = Decimal("999999999.99")

    @staticmethod
    def format_amount(value: Decimal) -> str:
        """Format decimal to EU string: 1.234,56 €

        Handles negative values with minus prefix (e.g., -50,00 €).
        Always produces two decimal places, period thousands separator,
        comma decimal separator, and € suffix with space.
        """
        # Quantize to 2 decimal places
        quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Handle negative values
        negative = quantized < 0
        abs_value = abs(quantized)

        # Split into integer and decimal parts
        str_value = str(abs_value)
        if "." in str_value:
            integer_part, decimal_part = str_value.split(".")
        else:
            integer_part = str_value
            decimal_part = "00"

        # Pad decimal part to 2 digits
        decimal_part = decimal_part.ljust(2, "0")

        # Add thousands separators (periods)
        integer_with_separators = ""
        for i, digit in enumerate(reversed(integer_part)):
            if i > 0 and i % 3 == 0:
                integer_with_separators = "." + integer_with_separators
            integer_with_separators = digit + integer_with_separators

        # Compose final string
        formatted = f"{integer_with_separators},{decimal_part} €"
        if negative:
            formatted = f"-{formatted}"

        return formatted

    @staticmethod
    def parse_amount(raw: str) -> Result[Decimal, str]:
        """Parse user input accepting comma or period as decimal separator.

        Validates range: 0.01 to 999,999,999.99.
        Returns Ok(Decimal) on success, Err(str) with error message on failure.
        """
        if not raw or not raw.strip():
            return Err("Invalid amount. Please enter a positive number up to 999.999.999,99.")

        cleaned = raw.strip()

        # Remove € symbol and surrounding whitespace if present
        cleaned = cleaned.replace("€", "").strip()

        # Remove thousands separators (periods) if the string uses EU format
        # Determine which is the decimal separator:
        # If both comma and period exist, the last one is the decimal separator
        last_comma = cleaned.rfind(",")
        last_period = cleaned.rfind(".")

        if last_comma > last_period:
            # Comma is the decimal separator, periods are thousands separators
            cleaned = cleaned.replace(".", "")
            cleaned = cleaned.replace(",", ".")
        elif last_period > last_comma:
            # Period is the decimal separator, commas are thousands separators
            cleaned = cleaned.replace(",", "")
        else:
            # Neither or only one exists - if comma exists, treat as decimal
            if last_comma >= 0:
                cleaned = cleaned.replace(",", ".")

        # Validate the cleaned string is a valid number
        try:
            value = Decimal(cleaned)
        except (InvalidOperation, ValueError):
            return Err("Invalid amount. Please enter a positive number up to 999.999.999,99.")

        # Reject special values (NaN, Infinity)
        if not value.is_finite():
            return Err("Invalid amount. Please enter a positive number up to 999.999.999,99.")

        # Quantize to 2 decimal places
        try:
            value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            return Err("Invalid amount. Please enter a positive number up to 999.999.999,99.")

        # Validate range
        if value < FormatUtils._MIN_AMOUNT:
            return Err("Invalid amount. Please enter a positive number up to 999.999.999,99.")
        if value > FormatUtils._MAX_AMOUNT:
            return Err("Invalid amount. Please enter a positive number up to 999.999.999,99.")

        return Ok(value)

    @staticmethod
    def format_date(d: date) -> str:
        """Format date to DD/MM/YYYY."""
        return d.strftime("%d/%m/%Y")

    @staticmethod
    def parse_date(raw: str) -> Result[date, str]:
        """Parse DD/MM/YYYY string to date object. Rejects other formats."""
        if not raw or not raw.strip():
            return Err("Please enter a date in DD/MM/YYYY format.")

        cleaned = raw.strip()

        # Validate format with regex: exactly DD/MM/YYYY
        if not re.match(r"^\d{2}/\d{2}/\d{4}$", cleaned):
            return Err("Please enter a date in DD/MM/YYYY format.")

        parts = cleaned.split("/")
        day_str, month_str, year_str = parts[0], parts[1], parts[2]

        try:
            day = int(day_str)
            month = int(month_str)
            year = int(year_str)
            result = date(year, month, day)
        except (ValueError, OverflowError):
            return Err("Please enter a date in DD/MM/YYYY format.")

        return Ok(result)

    @staticmethod
    def format_amount_csv(value: Decimal) -> str:
        """Format decimal for CSV export: 1234,56 (no thousands separator, comma decimal).

        Handles negative values with minus prefix.
        """
        # Quantize to 2 decimal places
        quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Handle negative values
        negative = quantized < 0
        abs_value = abs(quantized)

        # Format without thousands separator, comma as decimal
        str_value = str(abs_value)
        if "." in str_value:
            integer_part, decimal_part = str_value.split(".")
        else:
            integer_part = str_value
            decimal_part = "00"

        # Pad decimal part to 2 digits
        decimal_part = decimal_part.ljust(2, "0")

        formatted = f"{integer_part},{decimal_part}"
        if negative:
            formatted = f"-{formatted}"

        return formatted
