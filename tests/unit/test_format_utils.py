"""Unit tests for FormatUtils class."""

from datetime import date
from decimal import Decimal

import pytest

from src.services.format_utils import FormatUtils


class TestFormatAmount:
    """Tests for FormatUtils.format_amount."""

    def test_simple_amount(self):
        assert FormatUtils.format_amount(Decimal("1234.56")) == "1.234,56 €"

    def test_minimum_amount(self):
        assert FormatUtils.format_amount(Decimal("0.01")) == "0,01 €"

    def test_maximum_amount(self):
        assert FormatUtils.format_amount(Decimal("999999999.99")) == "999.999.999,99 €"

    def test_whole_number(self):
        assert FormatUtils.format_amount(Decimal("100")) == "100,00 €"

    def test_negative_value(self):
        assert FormatUtils.format_amount(Decimal("-50")) == "-50,00 €"

    def test_negative_with_thousands(self):
        assert FormatUtils.format_amount(Decimal("-1234.56")) == "-1.234,56 €"

    def test_zero(self):
        assert FormatUtils.format_amount(Decimal("0")) == "0,00 €"

    def test_large_number(self):
        assert FormatUtils.format_amount(Decimal("1000000")) == "1.000.000,00 €"

    def test_single_digit(self):
        assert FormatUtils.format_amount(Decimal("5.50")) == "5,50 €"


class TestParseAmount:
    """Tests for FormatUtils.parse_amount."""

    def test_comma_decimal(self):
        result = FormatUtils.parse_amount("1234,56")
        assert result.is_ok
        assert result.value == Decimal("1234.56")

    def test_period_decimal(self):
        result = FormatUtils.parse_amount("1234.56")
        assert result.is_ok
        assert result.value == Decimal("1234.56")

    def test_eu_format_with_thousands(self):
        result = FormatUtils.parse_amount("1.234,56")
        assert result.is_ok
        assert result.value == Decimal("1234.56")

    def test_minimum_valid(self):
        result = FormatUtils.parse_amount("0,01")
        assert result.is_ok
        assert result.value == Decimal("0.01")

    def test_maximum_valid(self):
        result = FormatUtils.parse_amount("999999999,99")
        assert result.is_ok
        assert result.value == Decimal("999999999.99")

    def test_empty_string(self):
        result = FormatUtils.parse_amount("")
        assert result.is_error

    def test_letters(self):
        result = FormatUtils.parse_amount("abc")
        assert result.is_error

    def test_zero(self):
        result = FormatUtils.parse_amount("0")
        assert result.is_error

    def test_negative(self):
        result = FormatUtils.parse_amount("-10")
        assert result.is_error

    def test_exceeds_max(self):
        result = FormatUtils.parse_amount("1000000000")
        assert result.is_error

    def test_with_euro_symbol(self):
        result = FormatUtils.parse_amount("1.234,56 €")
        assert result.is_ok
        assert result.value == Decimal("1234.56")

    def test_us_format_with_thousands(self):
        """Period as decimal, comma as thousands separator (e.g., 1,234.56)."""
        result = FormatUtils.parse_amount("1,234.56")
        assert result.is_ok
        assert result.value == Decimal("1234.56")

    def test_whitespace_only(self):
        result = FormatUtils.parse_amount("   ")
        assert result.is_error

    def test_special_characters(self):
        result = FormatUtils.parse_amount("!@#$")
        assert result.is_error

    def test_just_below_minimum(self):
        result = FormatUtils.parse_amount("0,001")
        assert result.is_error

    def test_just_above_maximum(self):
        result = FormatUtils.parse_amount("999999999,999")
        assert result.is_error


class TestFormatDate:
    """Tests for FormatUtils.format_date."""

    def test_standard_date(self):
        assert FormatUtils.format_date(date(2025, 3, 25)) == "25/03/2025"

    def test_single_digit_day_month(self):
        assert FormatUtils.format_date(date(2025, 1, 5)) == "05/01/2025"

    def test_leap_year(self):
        assert FormatUtils.format_date(date(2024, 2, 29)) == "29/02/2024"

    def test_end_of_year(self):
        assert FormatUtils.format_date(date(2025, 12, 31)) == "31/12/2025"

    def test_end_of_month_april(self):
        assert FormatUtils.format_date(date(2025, 4, 30)) == "30/04/2025"

    def test_end_of_month_january(self):
        assert FormatUtils.format_date(date(2025, 1, 31)) == "31/01/2025"


class TestParseDate:
    """Tests for FormatUtils.parse_date."""

    def test_valid_date(self):
        result = FormatUtils.parse_date("25/03/2025")
        assert result.is_ok
        assert result.value == date(2025, 3, 25)

    def test_leap_year(self):
        result = FormatUtils.parse_date("29/02/2024")
        assert result.is_ok
        assert result.value == date(2024, 2, 29)

    def test_invalid_leap_year(self):
        result = FormatUtils.parse_date("29/02/2023")
        assert result.is_error

    def test_invalid_format_us(self):
        result = FormatUtils.parse_date("03/25/2025")
        assert result.is_error

    def test_invalid_format_iso(self):
        result = FormatUtils.parse_date("2025-03-25")
        assert result.is_error

    def test_empty_string(self):
        result = FormatUtils.parse_date("")
        assert result.is_error

    def test_invalid_day(self):
        result = FormatUtils.parse_date("32/01/2025")
        assert result.is_error

    def test_end_of_month(self):
        result = FormatUtils.parse_date("30/04/2025")
        assert result.is_ok
        assert result.value == date(2025, 4, 30)

    def test_invalid_month(self):
        result = FormatUtils.parse_date("15/13/2025")
        assert result.is_error

    def test_invalid_end_of_month_april(self):
        """April has only 30 days."""
        result = FormatUtils.parse_date("31/04/2025")
        assert result.is_error

    def test_invalid_end_of_month_february(self):
        """February has at most 29 days."""
        result = FormatUtils.parse_date("30/02/2024")
        assert result.is_error

    def test_day_zero(self):
        result = FormatUtils.parse_date("00/01/2025")
        assert result.is_error

    def test_month_zero(self):
        result = FormatUtils.parse_date("15/00/2025")
        assert result.is_error

    def test_letters_in_date(self):
        result = FormatUtils.parse_date("ab/cd/efgh")
        assert result.is_error


class TestFormatAmountCsv:
    """Tests for FormatUtils.format_amount_csv."""

    def test_simple_amount(self):
        assert FormatUtils.format_amount_csv(Decimal("1234.56")) == "1234,56"

    def test_no_thousands_separator(self):
        assert FormatUtils.format_amount_csv(Decimal("1000000")) == "1000000,00"

    def test_small_amount(self):
        assert FormatUtils.format_amount_csv(Decimal("0.01")) == "0,01"

    def test_negative_amount(self):
        assert FormatUtils.format_amount_csv(Decimal("-50")) == "-50,00"

    def test_whole_number(self):
        assert FormatUtils.format_amount_csv(Decimal("100")) == "100,00"

    def test_max_amount(self):
        assert FormatUtils.format_amount_csv(Decimal("999999999.99")) == "999999999,99"
