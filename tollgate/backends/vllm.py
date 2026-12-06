import httpx
from tollgate.backends.base import LLMBackend

class VLLMBackend(LLMBackend):
    name = "vllm"

    async def is_ready(self, client: httpx.AsyncClient) -> bool:
        try:
            response = await client.get(f"{self.base_url}/health", timeout=3)
        except httpx.HTTPError:
            return False
        return response.status_code == 200