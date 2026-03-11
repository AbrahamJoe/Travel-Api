import os
from datetime import datetime
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

# ── Azure OpenAI key (replaces GENAI_API_KEY) ──
_api_key = os.getenv("AZURE_OPENAI_KEY", "")

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from orchestrator import TravelOrchestrator

# ------------------------------------------------------------------ #
#  Configuration                                                       #
# ------------------------------------------------------------------ #

API_KEY      = _api_key
PDF_SAVE_DIR = os.getenv("PDF_SAVE_DIR", str(Path(__file__).parent / "outputs"))

os.makedirs(PDF_SAVE_DIR, exist_ok=True)

if not API_KEY:
    print("[WARNING] AZURE_OPENAI_KEY is not set — LLM calls will fail.")

# ------------------------------------------------------------------ #
#  App & Orchestrator                                                  #
# ------------------------------------------------------------------ #

app = FastAPI(
    title="AI Travel Agent API",
    description="Multi-agent travel planning system powered by Azure OpenAI GPT-5.1.",
    version="3.0.0",
)

orchestrator = TravelOrchestrator(api_key=API_KEY)


# ------------------------------------------------------------------ #
#  Request schema                                                      #
# ------------------------------------------------------------------ #

class TravelRequest(BaseModel):
    destination:       str = Field(..., description="Destination city / country")
    startDate:         str = Field(..., description="Trip start date (YYYY-MM-DD)")
    endDate:           str = Field(..., description="Trip end date (YYYY-MM-DD)")
    budget:            str = Field(..., description="Total budget in INR")
    startLocationName: str = Field(..., description="Departure location name")

    model_config = {
        "json_schema_extra": {
            "example": {
                "destination":       "Paris, France",
                "startDate":         "2024-06-15",
                "endDate":           "2024-06-20",
                "budget":            "150000",
                "startLocationName": "New Delhi, India",
            }
        }
    }


# ------------------------------------------------------------------ #
#  Helpers                                                             #
# ------------------------------------------------------------------ #

def _run_orchestrator(request: TravelRequest) -> dict:
    result = orchestrator.run(request.model_dump())
    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result.get("message", result["error"]),
        )
    return result


def _save_pdf(pdf_bytes: bytes, destination: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = destination.replace(" ", "_").replace(",", "").replace("/", "-")
    filename  = f"{safe_name}_{timestamp}.pdf"
    filepath  = os.path.join(PDF_SAVE_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(pdf_bytes)
    print(f"[PDF] Saved → {filepath}")
    return filename


# ------------------------------------------------------------------ #
#  Routes                                                              #
# ------------------------------------------------------------------ #

@app.get("/", tags=["Meta"])
async def root():
    return {
        "message": "AI Travel Agent API — Ready ✈️",
        "version": "3.0.0",
        "endpoints": {
            "pdf":      "POST /agent",
            "metadata": "POST /agent/metadata",
            "health":   "GET  /health",
            "docs":     "GET  /docs",
        },
    }


@app.get("/health", tags=["Meta"])
async def health():
    return {
        "status":         "healthy",
        "timestamp":      datetime.now().isoformat(),
        "api_configured": bool(API_KEY),
    }


@app.post("/agent", tags=["Travel"])
async def generate_itinerary_pdf(request: TravelRequest):
    """Generate a complete travel itinerary and return it as a downloadable PDF."""
    try:
        result    = _run_orchestrator(request)
        pdf_bytes = result["pdf_bytes"]
        filename  = _save_pdf(pdf_bytes, request.destination)

        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"[/agent] Unhandled error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/agent/metadata", tags=["Travel"])
async def generate_itinerary_metadata(request: TravelRequest):
    """Return structured JSON metadata (no PDF download). Useful for frontend apps."""
    try:
        result = _run_orchestrator(request)
        result.pop("pdf_bytes", None)
        return JSONResponse(content=result)
    except HTTPException:
        raise
    except Exception as e:
        print(f"[/agent/metadata] Unhandled error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ------------------------------------------------------------------ #
#  Entry point                                                         #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)