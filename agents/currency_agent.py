import requests
from datetime import datetime
from typing import Dict


class CurrencyAgent:
    """
    Converts INR budget to local currency and computes daily budget split.
    """

    # Extend this map for more destinations as needed
    CURRENCY_MAP: Dict[str, str] = {
        "japan": "JPY",
        "tokyo": "JPY",
        "osaka": "JPY",
        "uk": "GBP",
        "england": "GBP",
        "london": "GBP",
        "europe": "EUR",
        "france": "EUR",
        "paris": "EUR",
        "germany": "EUR",
        "italy": "EUR",
        "spain": "EUR",
        "usa": "USD",
        "united states": "USD",
        "america": "USD",
        "new york": "USD",
        "dubai": "AED",
        "uae": "AED",
        "singapore": "SGD",
        "thailand": "THB",
        "bangkok": "THB",
        "australia": "AUD",
        "sydney": "AUD",
        "canada": "CAD",
        "toronto": "CAD",
        "india": "INR",
        "delhi": "INR",
        "mumbai": "INR",
    }

    EXCHANGE_API = "https://api.exchangerate-api.com/v4/latest/INR"

    def detect_currency(self, destination: str) -> str:
        """Detect target currency code from a destination string."""
        dest_lower = (destination or "").lower()
        for keyword, currency in self.CURRENCY_MAP.items():
            if keyword in dest_lower:
                return currency
        return "INR"  # default fallback

    def convert(self, inr_amount: float, destination: str) -> Dict:
        """Convert an INR amount to the detected local currency."""
        currency = self.detect_currency(destination)

        if currency == "INR":
            return {
                "input_in_inr": float(inr_amount),
                "converted_currency": "INR",
                "converted_value": float(inr_amount),
                "daily_budget_local": None,
            }

        try:
            res = requests.get(self.EXCHANGE_API, timeout=6).json()
            rate = res.get("rates", {}).get(currency)
            converted = float(inr_amount) * float(rate) if rate else float(inr_amount)

            return {
                "input_in_inr": float(inr_amount),
                "converted_currency": currency,
                "converted_value": round(converted, 2),
                "daily_budget_local": None,
            }
        except Exception as e:
            print(f"[CurrencyAgent] Conversion error: {e}")
            return {
                "input_in_inr": float(inr_amount),
                "converted_currency": currency,
                "converted_value": float(inr_amount),
                "daily_budget_local": None,
            }

    def compute_daily(self, conversion_result: Dict, start_date: str, end_date: str) -> Dict:
        """Append trip_days and daily_budget_local to the conversion result."""
        try:
            s = datetime.fromisoformat(start_date)
            e = datetime.fromisoformat(end_date)
            days = max(1, (e - s).days + 1)
        except Exception as e:
            print(f"[CurrencyAgent] Date parsing error: {e}")
            days = 1

        total = conversion_result["converted_value"]
        conversion_result["daily_budget_local"] = round(total / days, 2)
        conversion_result["trip_days"] = days
        return conversion_result