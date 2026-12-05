from fastapi.exceptions import HTTPException
from tollgate.config import get_settings

settings  = get_settings()

def validate_body(body) -> dict:
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="body must be a JSON object")

    messages = body.get("messages")
    if not isinstance(messages, list) or len(messages) == 0:
        raise HTTPException(status_code=400, detail="messages must be a non-empty list")

    body = dict(body)

    max_tokens = body.get("max_tokens")
    if max_tokens is None:
        body["max_tokens"] = settings.default_max_tokens
    elif isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens < 1:
        raise HTTPException(status_code=400, detail="max_tokens must be a positive integer")
    else:
        body["max_tokens"] = min(max_tokens, settings.max_tokens_cap)

    return body
