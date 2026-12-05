from fastapi import APIRouter, Response
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from prometheus_client import Counter, Gauge, Histogram

REQUESTS = Counter("gateway_requests_total", "Requests handled", ["path", "status"])
LATENCY = Histogram("gateway_request_latency_seconds", "Request latency", ["path"])
IN_FLIGHT = Gauge("gateway_in_flight_requests", "Requests in progress")
CHAT_REQUESTS = Counter(
    "gateway_chat_requests_total", "Chat completion requests", ["stream", "status"]
)
CHAT_DURATION = Histogram(
    "gateway_chat_duration_seconds", "Full chat completion duration", ["stream"]
)
UPSTREAM_IN_FLIGHT = Gauge("tollgate_upstream_in_flight", "Requests currently using an upstream slot")
UPSTREAM_REJECTED = Counter("tollgate_upstream_rejected_total", "Requests rejected because all upstream slots were busy")
router = APIRouter()

@router.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)