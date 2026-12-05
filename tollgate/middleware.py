from fastapi import Request
import time
import uuid
from tollgate.logs import log_request
from tollgate.metrics import IN_FLIGHT, REQUESTS, LATENCY

async def add_request_id(request: Request, call_next):
    start = time.perf_counter()

    request_id = request.headers.get("x-request-id")
    if not request_id or len(request_id) > 64:
        request_id = uuid.uuid4().hex
    request.state.request_id = request_id
    IN_FLIGHT.inc()
    try:
        response = await call_next(request)
    finally:
        IN_FLIGHT.dec()

    seconds = time.perf_counter() - start
    latency_ms = round(seconds * 1000, 1)

    REQUESTS.labels(path=request.url.path, status=str(response.status_code)).inc()
    LATENCY.labels(path=request.url.path).observe(seconds)

    response.headers["X-Request-ID"] = request_id
    log_request(
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        latency_ms=latency_ms,
        owner=getattr(request.state, "owner", None),
    )
    return response