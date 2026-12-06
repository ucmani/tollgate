import os
import sys
import time

import httpx
from tollgate.config import get_settings
settings = get_settings()
UPSTREAM_URL = (settings.upstream_url or "").rstrip("/")
UPSTREAM_API_KEY = settings.upstream_api_key


def require_config():
    if not UPSTREAM_URL:
        sys.exit("UPSTREAM_URL is not set. Add it to .env")
    if not UPSTREAM_API_KEY:
        sys.exit("UPSTREAM_API_KEY is not set. Add it to .env")


def request(method, path, timeout=10.0, **kwargs):
    headers = {"Authorization": f"Bearer {UPSTREAM_API_KEY}"}
    try:
        return httpx.request(method, f"{UPSTREAM_URL}{path}",
                             headers=headers, timeout=timeout, **kwargs)
    except httpx.TimeoutException:
        sys.exit(f"Timed out calling {path}. Is the pod running and the model loaded?")
    except httpx.ConnectError as e:
        sys.exit(f"Could not connect: {e}")


def check_health():
    return request("GET", "/health").status_code


def get_model_id():
    response = request("GET", "/v1/models")
    if response.status_code == 401:
        sys.exit("401: the API key was rejected. Check UPSTREAM_API_KEY")
    if response.status_code != 200:
        sys.exit(f"Listing models failed: {response.status_code} {response.text}")
    return response.json()["data"][0]["id"]


def chat(model, message, max_tokens=40):
    start = time.perf_counter()
    response = request(
        "POST", "/v1/chat/completions", timeout=60.0,
        json={"model": model,
              "messages": [{"role": "user", "content": message}],
              "max_tokens": max_tokens})
    elapsed = time.perf_counter() - start
    if response.status_code != 200:
        sys.exit(f"Chat failed: {response.status_code} {response.text}")
    reply = response.json()["choices"][0]["message"]["content"]
    return reply, elapsed


if __name__ == "__main__":
    require_config()
    print("health:", check_health())
    model = get_model_id()
    print("model:", model)
    reply, elapsed = chat(model, "Say hello in one sentence.")
    print(f"reply: {reply}  ({elapsed:.2f}s)")