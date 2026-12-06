from abc import ABC, abstractmethod

import httpx

from tollgate import usage

class LLMBackend(ABC):
    name: str
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key

    @property
    def chat_url(self) -> str:
        return f"{self.base_url}/v1/chat/completions"

    def auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def prepare_payload(self, payload: dict, stream: bool) -> dict:
        prepared = dict(payload)
        if stream:
            prepared["stream_options"] = {"include_usage": True}
        return prepared

    @abstractmethod
    async def is_ready(self, client: httpx.AsyncClient) -> bool:
        ...

    def usage_from_json(self, data) -> tuple[int, int]:
        return usage.usage_from_json(data)

    def usage_from_sse_tail(self, tail: bytes) -> tuple[int, int]:
        return usage.usage_from_sse_tail(tail)