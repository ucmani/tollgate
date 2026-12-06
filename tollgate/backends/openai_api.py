import httpx
from tollgate.backends.base import LLMBackend


class OpenAIBackend(LLMBackend):
    name = "openai"

    async def is_ready(self, client: httpx.AsyncClient) -> bool:
        try:
            response = await client.get(
                f"{self.base_url}/v1/models", headers=self.auth_headers(), timeout=3
            )
        except httpx.HTTPError:
            return False
        return response.status_code == 200