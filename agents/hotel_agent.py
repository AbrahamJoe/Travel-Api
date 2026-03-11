import json
import re
import requests
from typing import Dict, List, Optional


AZURE_ENDPOINT = "https://vhagar-rag.openai.azure.com/"
DEPLOYMENT     = "gpt-5.1-chat"
API_VERSION    = "2024-12-01-preview"


class HotelAgent:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.url = (
            f"{AZURE_ENDPOINT}openai/deployments/{DEPLOYMENT}"
            f"/chat/completions?api-version={API_VERSION}"
        )

    def _call(self, prompt: str) -> str:
        response = requests.post(
            self.url,
            headers={"api-key": self.api_key, "Content-Type": "application/json"},
            json={"messages": [{"role": "user", "content": prompt}], "max_completion_tokens": 1000},
            timeout=30,
        )
        if not response.ok:
            print(f"[HotelAgent] ❌ HTTP {response.status_code} — {response.text}")
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    def get_hotels(
        self,
        destination: str,
        nights: int = 1,
        budget_local: Optional[float] = None,
    ) -> List[Dict]:
        budget_info = (
            f"Budget per night (local currency): {budget_local:.0f}"
            if budget_local
            else "No specific budget constraint."
        )

        prompt = f"""You are a hotel recommendation expert.
Suggest 5 realistic hotels in {destination} for {nights} night(s).
{budget_info}

Return ONLY a valid JSON array, no markdown:
[
  {{
    "name": "Hotel Name",
    "price_per_night_local": "XXXX",
    "rating": "X.X",
    "address": "Short address",
    "description": "1-2 sentence description"
  }}
]"""
        try:
            text = self._call(prompt)
            text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
            result = json.loads(text)
            return result if isinstance(result, list) else []
        except Exception as e:
            print(f"[HotelAgent] Error: {e}")
            return [
                {
                    "name": "Budget Hotel",
                    "price_per_night_local": "2000",
                    "rating": "3.5",
                    "address": f"{destination} city centre",
                    "description": "Comfortable stay with basic amenities.",
                },
                {
                    "name": "Comfort Inn",
                    "price_per_night_local": "3500",
                    "rating": "4.0",
                    "address": f"{destination} downtown",
                    "description": "Modern hotel with good facilities.",
                },
            ]