from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from tollgate.config import Settings

class ChatMessage(BaseModel):
    role: str
    content: str | list
    model_config = ConfigDict(extra="allow")

class ChatRequest(BaseModel):
    model: str = Field(min_length=1)
    messages: list[ChatMessage] = Field(min_length=1)
    max_tokens: int | None = Field(default=None, gt=0, strict=True)
    stream: bool = False
    n: int | None = Field(default=None, ge=1, le=1)
    model_config = ConfigDict(extra="allow")

    def effective_max_tokens(self, settings: Settings) -> int:
        if self.max_tokens is None:
            return settings.default_max_tokens
        return min(self.max_tokens, settings.max_tokens_cap)

class HealthResponse(BaseModel):
    status: str

class ReadyResponse(BaseModel):
    status: Literal["ready", "not ready"]

class WhoAmIResponse(BaseModel):
    owner: str
    rate_limit_per_min: int
