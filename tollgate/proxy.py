import json
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from tollgate.auth import rate_limited
from tollgate.config import get_settings
from tollgate.keys import record_usage
from tollgate.logs import log_request
from tollgate.metrics import (
    CHAT_DURATION,
    CHAT_REQUESTS,
    UPSTREAM_IN_FLIGHT,
    UPSTREAM_REJECTED,
)
from tollgate.usage import usage_from_json, usage_from_sse_tail
from tollgate.validation import validate_body

from pydantic import ValidationError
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
    except ValidationError as e:
        first = e.errors()[0]
        field = ".".join(str(part) for part in first.fields.keys())
        raise HTTPException(status_code=400, detail=f"invalid request:{field}: {first["msg"]}")

@router.post("/v1/chat/completions", dependencies=[Depends(rate_limited)])
async def chat_completions(request: Request, body: ChatRequest = Depends(chat_body)):
    settings = get_settings()
    client: httpx.AsyncClient = request.app.state.client
    slots = request.app.state.upstream_slots

    start = time.perf_counter()
    request_id = request.state.request_id
    owner = getattr(request.state, "owner", None)

    max_tokens = body.effective_max_tokens(settings)
    is_stream = body.stream
    stream_label = str(is_stream).lower()

    payload = body.model_dump(exclude_none=True)
    payload["max_tokens"] = max_tokens
    if is_stream:
        payload["stream_options"] = {"include_usage": True}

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
            max_tokens=body["max_tokens"],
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
                pass

    if slots.locked():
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

    url = f"{settings.vllm_url}/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.vllm_api_key.get_secret_value()}",
        "X-Request-ID": request_id,
    }

    try:
        try:
            if not is_stream:
                upstream = await client.post(url, json=body, headers=headers)
                prompt_tokens, completion_tokens = 0, 0
                if upstream.status_code == 200:
                    try:
                        prompt_tokens, completion_tokens = usage_from_json(
                            upstream.json()
                        )
                    except ValueError:
                        pass
                finish(upstream.status_code, prompt_tokens, completion_tokens)
                release()
                return Response(
                    content=upstream.content,
                    status_code=upstream.status_code,
                    media_type=upstream.headers.get("content-type", "application/json"),
                )

            body["stream_options"] = {"include_usage": True}
            upstream_request = client.build_request(
                "POST", url, json=body, headers=headers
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
            prompt_tokens, completion_tokens = usage_from_sse_tail(tail)
            finish(upstream.status_code, prompt_tokens, completion_tokens)
            release()

    return StreamingResponse(relay(), media_type="text/event-stream")