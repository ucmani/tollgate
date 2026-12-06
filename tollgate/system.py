import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from tollgate.auth import rate_limited
from tollgate.config import get_settings
import httpx

from tollgate.schemas import WhoAmIResponse, ReadyResponse, HealthResponse

router = APIRouter()

@router.get("/whoami", response_model=WhoAmIResponse)
def whoami(identity:str = Depends(rate_limited)):
    owner, rate_limit_per_min = identity
    return {"owner": owner, "rate_limit_per_min": rate_limit_per_min}

@router.get("/health", response_model=HealthResponse)
async def health():
    return {"status": "ok"}

@router.get("/ready", response_model=ReadyResponse)
async def ready(request: Request):
    client = request.app.state.client
    url = f"{get_settings().upstream_url}/health"
    try:
        response = await client.get(url, timeout=3)
        healthy = response.status_code == 200
    except httpx.HTTPError:
        healthy = False

    if not healthy:
        return JSONResponse(
            ReadyResponse(status="not ready").model_dump(), status_code=503
        )
    return ReadyResponse(status="ready")