import json
import re
import requests
from datetime import date, timedelta
from typing import Dict, List


AZURE_ENDPOINT = "https://vhagar-rag.openai.azure.com/"
DEPLOYMENT     = "gpt-5.1-chat"
API_VERSION    = "2024-12-01-preview"


class PlannerAgent:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.url = (
            f"{AZURE_ENDPOINT}openai/deployments/{DEPLOYMENT}"
            f"/chat/completions?api-version={API_VERSION}"
        )

    def _call(self, prompt: str, max_tokens: int = 4000) -> str:
        response = requests.post(
            self.url,
            headers={"api-key": self.api_key, "Content-Type": "application/json"},
            json={"messages": [{"role": "user", "content": prompt}], "max_completion_tokens": max_tokens},
            timeout=60,
        )
        if not response.ok:
            print(f"[PlannerAgent] ❌ HTTP {response.status_code} — {response.text}")
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    def _clean(self, text: str) -> str:
        text = text.strip()
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        brace = text.find("{")
        if brace > 0:
            text = text[brace:]
        return text.strip()

    def plan(
        self,
        destination: str,
        start_date: str,
        end_date: str,
        budget_info: Dict,
        hotels: List[Dict],
        route_info: Dict,
    ) -> Dict:

        currency     = budget_info.get("converted_currency", "INR")
        daily_budget = budget_info.get("daily_budget_local", 0)
        trip_days    = budget_info.get("trip_days", 1)

        try:
            s = date.fromisoformat(start_date)
            e = date.fromisoformat(end_date)
            date_list = [
                (s + timedelta(days=i)).isoformat() for i in range((e - s).days + 1)
            ]
        except Exception:
            date_list = [start_date]

        days_template = ""
        for i, d in enumerate(date_list):
            days_template += f"""    {{
      "date": "{d}",
      "morning": [
        {{"time": "09:00", "activity": "REPLACE with real morning activity 1 in {destination}", "estimated_cost_local": "0"}},
        {{"time": "10:30", "activity": "REPLACE with real morning activity 2 in {destination}", "estimated_cost_local": "0"}}
      ],
      "afternoon": [
        {{"time": "13:00", "activity": "REPLACE with real afternoon activity 1 in {destination}", "estimated_cost_local": "0"}},
        {{"time": "15:00", "activity": "REPLACE with real afternoon activity 2 in {destination}", "estimated_cost_local": "0"}}
      ],
      "evening": [
        {{"time": "19:00", "activity": "REPLACE with real evening activity 1 in {destination}", "estimated_cost_local": "0"}},
        {{"time": "21:00", "activity": "REPLACE with real evening activity 2 in {destination}", "estimated_cost_local": "0"}}
      ],
      "notes": "REPLACE with practical tip for day {i+1}"
    }}{'' if i == len(date_list) - 1 else ','}
"""

        prompt = f"""You are a professional travel planner. Fill in the JSON template below with REAL activities for {destination}.

RULES:
- Replace every "REPLACE with..." placeholder with specific, real activities for {destination}
- Keep the exact JSON structure — do not add or remove any fields
- estimated_cost_local must be in {currency} as a number string
- Return ONLY the completed JSON — no markdown, no explanation, no extra text
- Every "activity" value must be a detailed 1-2 sentence description of a real place or experience

TRIP CONTEXT:
- Destination: {destination}
- Dates: {start_date} to {end_date}
- Daily budget: {currency} {daily_budget}
- Total days: {trip_days}

COMPLETE THIS JSON (fill every REPLACE placeholder with real content):
{{
  "summary": "A {trip_days}-day trip to {destination} exploring its best attractions and cuisine.",
  "days": [
{days_template}  ],
  "total_estimated_cost_local": "{int(daily_budget * trip_days) if daily_budget else 0}",
  "currency": "{currency}",
  "budget_status": "within_budget"
}}"""

        raw_text = ""
        try:
            raw_text  = self._call(prompt, max_tokens=4000)
            cleaned   = self._clean(raw_text)
            itinerary = json.loads(cleaned)

            if not isinstance(itinerary, dict) or "days" not in itinerary:
                print(f"[PlannerAgent] Invalid schema after parse.")
                return {"ok": False, "raw_text": raw_text, "error": "invalid_schema"}

            populated = sum(
                1 for d in itinerary["days"]
                if d.get("morning") or d.get("afternoon") or d.get("evening")
            )
            print(f"[PlannerAgent] ✅ {populated}/{len(itinerary['days'])} days populated")
            return {"ok": True, "itinerary": itinerary, "raw_text": raw_text}

        except json.JSONDecodeError as e:
            print(f"[PlannerAgent] JSON parse error: {e}")
            print(f"[PlannerAgent] Cleaned text (first 800):\n{self._clean(raw_text)[:800]}")
            return {"ok": False, "raw_text": raw_text, "error": "json_parse_failed"}
        except Exception as e:
            print(f"[PlannerAgent] Unexpected error: {e}")
            return {"ok": False, "raw_text": raw_text, "error": str(e)}