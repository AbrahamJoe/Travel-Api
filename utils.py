import re
import requests
from typing import Optional, Dict


def safe_float_from_str(s: str) -> Optional[float]:
    """Safely convert string to float."""
    try:
        return float(s)
    except Exception:
        return None


def parse_inr_amount(budget_str: str) -> float:
    """Extract numeric amount from budget string."""
    matches = re.findall(r"[0-9]+(?:\.[0-9]+)?", str(budget_str))
    try:
        return float(matches[0]) if matches else 0.0
    except Exception:
        return 0.0


def geocode_nominatim(place: str) -> Optional[Dict]:
    """
    Geocode a place name using Nominatim API.
    Returns dict with lat, lon, display_name, source — or None on failure.
    """
    try:
        url = (
            "https://nominatim.openstreetmap.org/search"
            f"?format=json&q={requests.utils.quote(place)}"
        )
        res = requests.get(url, headers={"User-Agent": "TravelAgentApp/1.0"}, timeout=8).json()
        if not res:
            return None
        return {
            "lat": float(res[0]["lat"]),
            "lon": float(res[0]["lon"]),
            "display_name": res[0].get("display_name"),
            "source": "nominatim",
        }
    except Exception as e:
        print(f"[Geocoding] Error for '{place}': {e}")
        return None