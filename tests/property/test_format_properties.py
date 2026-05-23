"""Property-based tests for FormatUtils EU formatting conventions."""

from decimal import Decimal

from hypothesis import given, settings
from hypothesis.strategies import decimals

from src.models.result import Ok
from src.services.format_utils import FormatUtils


# Strategy: generate Decimal values in range [0.01, 999999999.99] with up to 2 decimal places
valid_amounts = decimals(
    min_value=Decimal("0.01"),
    max_value=Decimal("999999999.99"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


# Feature: monthly-finance-tracker, Property 13: Amount formatting EU convention
class TestAmountFormattingEUConvention:
    """Property 13: Amount formatting EU convention.

    For any valid Decimal value, format_amount produces a string that:
    - ends with " €"
    - uses a comma as the decimal separator with exactly two decimal places
    - uses periods as thousands separators for the integer part
    - parsing back returns the original value

    **Validates: Requirements 7.3, 10.1, 10.2**
    """

    @given(value=valid_amounts)
    @settings(max_examples=100)
    def test_format_amount_ends_with_euro_suffix(self, value: Decimal) -> None:
        """format_amount output always ends with ' €'."""
        result = FormatUtils.format_amount(value)
        assert result.endswith(" €"), f"Expected '{result}' to end with ' €'"

    @given(value=valid_amounts)
    @settings(max_examples=100)
    def test_format_amount_uses_comma_decimal_separator(self, value: Decimal) -> None:
        """format_amount uses comma as decimal separator with exactly two decimal places."""
        result = FormatUtils.format_amount(value)
        # Remove the " €" suffix
        numeric_part = result[:-2]
        # The last 3 characters should be comma + 2 digits (e.g., ",56")
        assert numeric_part[-3] == ",", (
            f"Expected comma as decimal separator in '{result}'"
        )
        assert numeric_part[-2:].isdigit(), (
            f"Expected two decimal digits after comma in '{result}'"
        )

    @given(value=valid_amounts)
    @settings(max_examples=100)
    def test_format_amount_uses_period_thousands_separators(self, value: Decimal) -> None:
        """format_amount uses periods as thousands separators for the integer part."""
        result = FormatUtils.format_amount(value)
        # Remove the " €" suffix
        numeric_part = result[:-2]
        # Split on comma to get integer part and decimal part
        integer_part, decimal_part = numeric_part.rsplit(",", 1)
        # If integer part has more than 3 digits, it must have period separators
        digits_only = integer_part.replace(".", "")
        if len(digits_only) > 3:
            # Verify periods are in correct positions (every 3 digits from right)
            parts = integer_part.split(".")
            # First group can be 1-3 digits
            assert 1 <= len(parts[0]) <= 3, (
                f"First group '{parts[0]}' should be 1-3 digits in '{result}'"
            )
            # Remaining groups must be exactly 3 digits
            for part in parts[1:]:
                assert len(part) == 3 and part.isdigit(), (
                    f"Group '{part}' should be exactly 3 digits in '{result}'"
                )
        else:
            # No periods expected for numbers < 1000
            assert "." not in integer_part, (
                f"No period expected for small number in '{result}'"
            )

    @given(value=valid_amounts)
    @settings(max_examples=100)
    def test_format_amount_round_trip(self, value: Decimal) -> None:
        """Formatting and then parsing back returns the original value."""
        formatted = FormatUtils.format_amount(value)
        parsed = FormatUtils.parse_amount(formatted)
        assert isinstance(parsed, Ok), (
            f"Expected Ok result when parsing '{formatted}', got error"
        )
        assert parsed.value == value, (
            f"Round-trip failed: {value} -> '{formatted}' -> {parsed.value}"
        )


from datetime import date

from hypothesis.strategies import dates


# Feature: monthly-finance-tracker, Property 14: Date formatting round-trip
class TestDateFormatRoundTrip:
    """Property 14: Date formatting round-trip.

    For any valid Python date object, format_date followed by parse_date
    returns the original date.

    **Validates: Requirements 10.3, 10.4**
    """

    @given(d=dates())
    @settings(max_examples=100)
    def test_date_format_round_trip(self, d: date) -> None:
        """format_date -> parse_date should return the original date."""
        formatted = FormatUtils.format_date(d)
        result = FormatUtils.parse_date(formatted)

        assert result.is_ok, (
            f"parse_date failed for formatted date '{formatted}': {result.error}"
        )
        assert result.value == d, (
            f"Round-trip failed: original={d}, formatted='{formatted}', parsed={result.value}"
        )


# Feature: monthly-finance-tracker, Property 15: Amount parsing accepts comma and period
class TestAmountParsingAcceptsCommaAndPeriod:
    """Property 15: Amount parsing accepts comma and period.

    For any valid Decimal in range [0.01, 999,999,999.99] with up to 2 decimal places,
    formatting with comma decimal and parsing returns original,
    and formatting with period decimal and parsing also returns original.

    **Validates: Requirements 10.6**
    """

    @given(value=valid_amounts)
    @settings(max_examples=100)
    def test_comma_decimal_format_parses_back_to_original(self, value: Decimal) -> None:
        """A value formatted with comma as decimal separator parses back to the original."""
        # Format with comma as decimal separator (e.g., "1234,56")
        str_value = str(value)
        if "." in str_value:
            integer_part, decimal_part = str_value.split(".")
        else:
            integer_part = str_value
            decimal_part = "00"
        decimal_part = decimal_part.ljust(2, "0")[:2]
        comma_formatted = f"{integer_part},{decimal_part}"

        result = FormatUtils.parse_amount(comma_formatted)
        assert isinstance(result, Ok), (
            f"Parsing comma-formatted '{comma_formatted}' failed: {result}"
        )
        assert result.value == value, (
            f"Comma parse mismatch: input={value}, formatted='{comma_formatted}', parsed={result.value}"
        )

    @given(value=valid_amounts)
    @settings(max_examples=100)
    def test_period_decimal_format_parses_back_to_original(self, value: Decimal) -> None:
        """A value formatted with period as decimal separator parses back to the original."""
        # Format with period as decimal separator (e.g., "1234.56")
        str_value = str(value)
        if "." in str_value:
            integer_part, decimal_part = str_value.split(".")
        else:
            integer_part = str_value
            decimal_part = "00"
        decimal_part = decimal_part.ljust(2, "0")[:2]
        period_formatted = f"{integer_part}.{decimal_part}"

        result = FormatUtils.parse_amount(period_formatted)
        assert isinstance(result, Ok), (
            f"Parsing period-formatted '{period_formatted}' failed: {result}"
        )
        assert result.value == value, (
            f"Period parse mismatch: input={value}, formatted='{period_formatted}', parsed={result.value}"
        )
