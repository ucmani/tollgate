import time

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from tollgate.auth import rate_limited
from tollgate.config import get_settings
from tollgate.idempotency import abandon, begin, complete, fingerprint  # IDEMPOTENCY
from tollgate.keys import record_usage
from tollgate.logs import log_request
from tollgate.metrics import (
    CHAT_DURATION,
    CHAT_REQUESTS,
    UPSTREAM_IN_FLIGHT,
    UPSTREAM_REJECTED,
)
from tollgate.schemas import ChatRequest

router = APIRouter()


async def read_raw_body(request: Request) -> bytes:
    max_bytes = get_settings().max_body_bytes

    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > max_bytes:
        raise HTTPException(status_code=413, detail="request body too large")

    received = bytearray()
    async for chunk in request.stream():
        received.extend(chunk)
        if len(received) > max_bytes:
            raise HTTPException(status_code=413, detail="request body too large")
    return bytes(received)


async def chat_body(request: Request) -> ChatRequest:
    raw = await read_raw_body(request)
    try:
        return ChatRequest.model_validate_json(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(part) for part in first["loc"]) or "body"
        raise HTTPException(
            status_code=400, detail=f"invalid request: {field}: {first['msg']}"
        )


@router.post("/v1/chat/completions", dependencies=[Depends(rate_limited)])
async def chat_completions(request: Request, body: ChatRequest = Depends(chat_body)):
    settings = get_settings()
    client: httpx.AsyncClient = request.app.state.client
    backend = request.app.state.backend
    slots = request.app.state.upstream_slots

    start = time.perf_counter()
    request_id = request.state.request_id
    owner = getattr(request.state, "owner", None)

    max_tokens = body.effective_max_tokens(settings)
    is_stream = body.stream
    stream_label = str(is_stream).lower()

    # IDEMPOTENCY: decide before doing any work
    idem_key = request.headers.get("idempotency-key")
    claim = None
    if idem_key is not None:
        if not idem_key.strip() or len(idem_key) > 255:
            raise HTTPException(
                status_code=400, detail="Idempotency-Key must be 1 to 255 characters"
            )
        if is_stream:
            raise HTTPException(
                status_code=400,
                detail="Idempotency-Key is not supported for streaming requests",
            )
        claim = begin(owner, idem_key, fingerprint(body.model_dump(exclude_none=True)))
        if claim.kind == "mismatch":
            raise HTTPException(
                status_code=422,
                detail="Idempotency-Key was already used with a different request",
            )
        if claim.kind == "in_progress":
            raise HTTPException(
                status_code=409,
                detail="a request with this Idempotency-Key is still in progress",
                headers={"Retry-After": "1"},
            )
        if claim.kind == "replay":
            log_request(
                event="idempotent_replay",
                request_id=request_id,
                owner=owner,
                status=claim.status,
            )
            return Response(
                content=claim.body,
                status_code=claim.status,
                media_type=claim.content_type,
                headers={"Idempotent-Replayed": "true"},
            )

    payload = body.model_dump(exclude_none=True)
    payload["max_tokens"] = max_tokens
    payload = backend.prepare_payload(payload, is_stream)

    def finish(status: int, prompt_tokens: int = 0, completion_tokens: int = 0):
        seconds = time.perf_counter() - start
        CHAT_REQUESTS.labels(stream=stream_label, status=str(status)).inc()
        CHAT_DURATION.labels(stream=stream_label).observe(seconds)
        log_request(
            event="chat_completion",
            request_id=request_id,
            owner=owner,
            status=status,
            stream=is_stream,
            max_tokens=max_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=round(seconds * 1000, 1),
        )
        if owner is not None:
            try:
                record_usage(
                    request_id, owner, is_stream, status, prompt_tokens, completion_tokens
                )
            except Exception:
                pass  # metering must never break a response

    # IDEMPOTENCY: we hold a claim that must be completed or abandoned
    claim_open = claim is not None

    def abandon_claim():
        nonlocal claim_open
        if claim_open:
            claim_open = False
            abandon(owner, idem_key)

    if slots.locked():
        abandon_claim()  # IDEMPOTENCY
        UPSTREAM_REJECTED.inc()
        finish(503)
        raise HTTPException(
            status_code=503,
            detail="server busy, retry shortly",
            headers={"Retry-After": "1"},
        )
    await slots.acquire()
    UPSTREAM_IN_FLIGHT.inc()

    released = False

    def release():
        nonlocal released
        if not released:
            released = True
            slots.release()
            UPSTREAM_IN_FLIGHT.dec()

    headers = {**backend.auth_headers(), "X-Request-ID": request_id}

    try:
        try:
            if not is_stream:
                upstream = await client.post(
                    backend.chat_url, json=payload, headers=headers
                )
                usage = (0, 0)
                if upstream.status_code == 200:
                    try:
                        usage = backend.usage_from_json(upstream.json())
                    except ValueError:
                        pass
                    if claim_open:  # IDEMPOTENCY: store the reply for replays
                        complete(
                            owner,
                            idem_key,
                            upstream.status_code,
                            upstream.content,
                            upstream.headers.get("content-type"),
                        )
                        claim_open = False
                else:
                    abandon_claim()  # IDEMPOTENCY: errors are not stored
                finish(upstream.status_code, *usage)
                release()
                return Response(
                    content=upstream.content,
                    status_code=upstream.status_code,
                    media_type=upstream.headers.get("content-type", "application/json"),
                )

            upstream_request = client.build_request(
                "POST", backend.chat_url, json=payload, headers=headers
            )
            upstream = await client.send(upstream_request, stream=True)
        except httpx.TimeoutException:
            finish(504)
            raise HTTPException(status_code=504, detail="upstream timed out")
        except httpx.HTTPError:
            finish(502)
            raise HTTPException(status_code=502, detail="upstream unavailable")

        if upstream.status_code != 200:
            error_body = await upstream.aread()
            await upstream.aclose()
            finish(upstream.status_code)
            release()
            return Response(
                content=error_body,
                status_code=upstream.status_code,
                media_type=upstream.headers.get("content-type", "application/json"),
            )
    except BaseException:
        abandon_claim()  # IDEMPOTENCY: any failure frees the key for a retry
        release()
        raise

    async def relay():
        tail = b""
        try:
            async for chunk in upstream.aiter_raw():
                tail = (tail + chunk)[-4096:]
                yield chunk
        finally:
            await upstream.aclose()
            finish(upstream.status_code, *backend.usage_from_sse_tail(tail))
            release()

    return StreamingResponse(relay(), media_type="text/event-stream")