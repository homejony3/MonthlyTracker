"""Currency conversion service using the Frankfurter API (ECB rates).

Provides live PLN → EUR conversion with no API key required.
"""

from __future__ import annotations

import urllib.request
import json
from decimal import Decimal, ROUND_HALF_UP


# Frankfurter API — free, no key, ECB rates
_API_URL = "https://api.frankfurter.dev/v1/latest?base=PLN&symbols=EUR"


class CurrencyService:
    """Fetches live exchange rates and converts PLN to EUR."""

    def __init__(self):
        self._cached_rate: Decimal | None = None

    def get_pln_to_eur_rate(self) -> Decimal | None:
        """Fetch the current PLN → EUR exchange rate.

        Returns the rate as a Decimal (e.g., 0.2336 means 1 PLN = 0.2336 EUR),
        or None if the API is unreachable.
        """
        try:
            req = urllib.request.Request(_API_URL, headers={"User-Agent": "FinanceTracker/1.0"})
            with urllib.request.urlopen(req, timeout=3) as response:
                data = json.loads(response.read().decode("utf-8"))
                rate = Decimal(str(data["rates"]["EUR"]))
                self._cached_rate = rate
                return rate
        except Exception:
            # Return cached rate if available, otherwise None
            return self._cached_rate

    def convert_pln_to_eur(self, amount_pln: Decimal) -> Decimal | None:
        """Convert a PLN amount to EUR using the current exchange rate.

        Args:
            amount_pln: The amount in Polish Zloty.

        Returns:
            The equivalent amount in EUR (rounded to 2 decimal places),
            or None if the rate cannot be fetched.
        """
        rate = self.get_pln_to_eur_rate()
        if rate is None:
            return None

        eur_amount = (amount_pln * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return eur_amount
