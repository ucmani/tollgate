import json

def usage_from_json(data) -> tuple[int, int]:
    if not isinstance(data, dict):
        return 0, 0
    usage = data.get("usage") or {}
    return int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)

def usage_from_sse_tail(tail: bytes) -> tuple[int, int]:
    for line in reversed(tail.splitlines()):
        if not line.startswith(b"data: "):
            continue
        payload = line[6:].strip()
        if payload == b"[DONE]":
            continue
        try:
            data = json.loads(payload)
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("usage"):
            return usage_from_json(data)
    return 0, 0