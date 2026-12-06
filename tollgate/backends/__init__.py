from tollgate.backends.base import LLMBackend
from tollgate.backends.openai_api import OpenAIBackend
from tollgate.backends.sglang import SGLangBackend
from tollgate.backends.vllm import VLLMBackend
from tollgate.config import Settings

BACKENDS: dict[str, type[LLMBackend]] = {
    "vllm": VLLMBackend,
    "openai": OpenAIBackend,
    "sglang": SGLangBackend,
}


def build_backend(settings: Settings) -> LLMBackend:
    backend_class = BACKENDS[settings.backend]
    return backend_class(settings.upstream_url, settings.upstream_api_key.get_secret_value())