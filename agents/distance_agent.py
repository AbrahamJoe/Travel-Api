import json
import re
import requests
from typing import Dict


AZURE_ENDPOINT = "https://vhagar-rag.openai.azure.com/"
DEPLOYMENT     = "gpt-5.1-chat"
API_VERSION    = "2024-12-01-preview"


class DistanceAgent:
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
            json={"messages": [{"role": "user", "content": prompt}], "max_completion_tokens": 500},
            timeout=30,
        )
        if not response.ok:
            print(f"[DistanceAgent] ❌ HTTP {response.status_code} — {response.text}")
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    def estimate_route(self, start_location: str, end_location: str) -> Dict:
        prompt = f"""You are a travel routing expert.
Estimate realistic travel distance and time between the two locations.
Consider the most common transport (flight for international, driving for regional).

Start: {start_location}
End:   {end_location}

Return ONLY valid JSON, no markdown:
{{
  "distance_km": <number>,
  "travel_time_hours": <number>,
  "transport_mode": "<flight|drive|train>",
  "source": "LLM"
}}"""
        try:
            text = self._call(prompt)
            text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
            return json.loads(text)
        except Exception as e:
            print(f"[DistanceAgent] Error: {e}")
            return {
                "distance_km": None,
                "travel_time_hours": None,
                "transport_mode": "unknown",
                "source": "ERROR",
            }