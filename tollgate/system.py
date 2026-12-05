from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from tollgate.auth import rate_limited
from tollgate.config import get_settings
from httpx import HTTPError

router = APIRouter()

@router.get("/whoami")
def whoami(identity:str = Depends(rate_limited)):
    owner, rate_limit_per_min = identity
    return {"owner": owner, "rate_limit_per_min": rate_limit_per_min}

@router.get("/health")
async def health():
    return {"status": "ok"}

@router.get("/ready")
async def ready(request: Request):
    client = request.app.state.client
    url = f"{get_settings().vllm_url}/health"
    try:
        response = await client.get(url, timeout=3)
    except HTTPError:
        return JSONResponse({"status": "not ready"}, status_code=503)

    if response.status_code != 200:
        return JSONResponse({"status": "not ready"}, status_code=503)
    return {"status": "ready"}