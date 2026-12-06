from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from tollgate import metrics, proxy, system
from tollgate.config import get_settings
from tollgate.idempotency import purged_expired
from tollgate.keys import init_db
from tollgate.logs import setup_logging
from tollgate.middleware import add_request_id
from asyncio import Semaphore
from tollgate.backends import build_backend

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging()
    init_db()
    purged_expired()
    app.state.client = httpx.AsyncClient(
        timeout=httpx.Timeout(settings.request_timeout_s, connect=settings.connect_timeout_s)
    )
    app.state.backend = build_backend(settings)
    app.state.upstream_slots = Semaphore(settings.max_concurrent_upstream)
    yield
    await app.state.client.aclose()

app = FastAPI(title="Tollgate", lifespan=lifespan)

def error_response(request, status, message, headers=None):
    return JSONResponse(
        {"error": {
            "status": status,
            "message": message,
            "request_id": getattr(request.state, "request_id", None),
        }},
        status_code=status,
        headers=headers,
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return error_response(request, exc.status_code, str(exc.detail), exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return error_response(request, 400, "invalid request")

app.middleware("http")(add_request_id)
app.include_router(proxy.router)
app.include_router(metrics.router)
app.include_router(system.router)