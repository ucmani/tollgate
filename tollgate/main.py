from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from tollgate import metrics, proxy, system
from tollgate.config import get_settings
from tollgate.keys import init_db
from tollgate.logs import setup_logging
from tollgate.middleware import add_request_id
from asyncio import Semaphore


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging()
    init_db()
    app.state.client = httpx.AsyncClient(
        timeout=httpx.Timeout(settings.request_timeout_s, connect=settings.connect_timeout_s)
    )
    app.state.upstream_slots = Semaphore(settings.max_concurrent_upstream)
    yield
    await app.state.client.aclose()


app = FastAPI(title="Tollgate", lifespan=lifespan)
app.middleware("http")(add_request_id)
app.include_router(proxy.router)
app.include_router(metrics.router)
app.include_router(system.router)