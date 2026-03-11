from typing import Dict
from datetime import date, timedelta

from utils import parse_inr_amount
from agents import CurrencyAgent, DistanceAgent, HotelAgent, PlannerAgent, PDFAgent


class TravelOrchestrator:
    def __init__(self, api_key: str):
        self.distance_agent = DistanceAgent(api_key)
        self.currency_agent = CurrencyAgent()
        self.hotel_agent    = HotelAgent(api_key)
        self.planner_agent  = PlannerAgent(api_key)
        self.pdf_agent      = PDFAgent()

    def run(self, payload: Dict) -> Dict:
        destination         = payload.get("destination", "").strip()
        start_date          = payload.get("startDate", "").strip()
        end_date            = payload.get("endDate", "").strip()
        budget_str          = payload.get("budget", "0")
        start_location_name = payload.get("startLocationName", "").strip()

        if not all([destination, start_date, end_date, start_location_name]):
            return {
                "error":   "missing_required_fields",
                "message": "destination, startDate, endDate, and startLocationName are required.",
            }

        # 1. Route estimation
        route_result = self.distance_agent.estimate_route(
            start_location=start_location_name,
            end_location=destination,
        )
        route_info = {
            "start_location": start_location_name,
            "end_location":   destination,
            "route_result":   route_result,
        }

        # 2. Currency + budget
        inr_amount  = parse_inr_amount(budget_str)
        budget_info = self.currency_agent.convert(inr_amount, destination)
        budget_info = self.currency_agent.compute_daily(budget_info, start_date, end_date)

        # 3. Hotels
        nights = max(1, budget_info.get("trip_days", 1))
        hotels = self.hotel_agent.get_hotels(
            destination,
            nights=nights,
            budget_local=budget_info.get("daily_budget_local"),
        )

        # 4. Itinerary
        plan_result = self.planner_agent.plan(
            destination, start_date, end_date, budget_info, hotels, route_info
        )

        if plan_result.get("ok"):
            itinerary_struct = plan_result["itinerary"]
            itinerary_text   = plan_result["raw_text"]
            print(f"[Orchestrator] ✅ Planner succeeded — "
                  f"{len(itinerary_struct.get('days', []))} days")
        else:
            # Fallback: build minimal structure from raw_text
            print(f"[Orchestrator] ⚠️  Planner failed ({plan_result.get('error')}) "
                  f"— building text fallback")
            raw = plan_result.get("raw_text", "")

            try:
                s = date.fromisoformat(start_date)
                e = date.fromisoformat(end_date)
                date_list = [(s + timedelta(days=i)).isoformat()
                             for i in range((e - s).days + 1)]
            except Exception:
                date_list = [start_date]

            lines = [l.strip() for l in raw.split("\n") if l.strip()]
            chunk = max(1, len(lines) // max(len(date_list), 1))

            days = []
            for i, d in enumerate(date_list):
                slice_ = lines[i * chunk: (i + 1) * chunk] or ["No details available."]
                days.append({
                    "date":      d,
                    "morning":   [{"time": "09:00", "activity": s,
                                   "estimated_cost_local": ""} for s in slice_[:2]],
                    "afternoon": [{"time": "13:00", "activity": s,
                                   "estimated_cost_local": ""} for s in slice_[2:4]],
                    "evening":   [{"time": "19:00", "activity": s,
                                   "estimated_cost_local": ""} for s in slice_[4:6]],
                    "notes":     "",
                })

            itinerary_struct = {
                "summary":                    f"Itinerary for {destination}",
                "days":                       days,
                "total_estimated_cost_local": budget_info.get("converted_value"),
                "currency":                   budget_info.get("converted_currency"),
                "budget_status":              "unknown",
            }
            itinerary_text = raw

        # 5. PDF
        pdf_bytes = self.pdf_agent.render_pdf(
            destination, start_date, end_date, itinerary_struct,
            budget_info=budget_info,
            hotels=hotels,
        )

        return {
            "destination":        destination,
            "start_location":     start_location_name,
            "trip_dates":         {"startDate": start_date, "endDate": end_date},
            "budget":             budget_info,
            "route_info":         route_info,
            "hotels":             hotels,
            "itinerary":          itinerary_struct,
            "itinerary_raw_text": itinerary_text,
            "pdf_bytes":          pdf_bytes,
        }