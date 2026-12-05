from functools import lru_cache
from pydantic import SecretStr, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    #Required Values
    vllm_url: str
    vllm_api_key: SecretStr

    keys_db_path: str = "keys.db"
    max_tokens_cap: int = Field(1024, gt=0)
    default_max_tokens: int = Field(256, gt=0)
    default_rate_limit_per_min: int = Field(60, gt=0)
    connect_timeout_s: float = Field(5.0, gt=0)
    request_timeout_s: float = Field(120.0, gt=0)
    max_body_bytes: int = Field(1_000_000, gt=0)
    max_concurrent_upstream: int = Field(32, gt=0)
    log_level: str = "INFO"

    @field_validator("vllm_url")
    @classmethod
    def strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @model_validator(mode="after")
    def validate_max_tokens(self) -> "Settings":
        if self.default_max_tokens > self.max_tokens_cap:
            raise ValueError("max_tokens_cap must be greater than or equal to max_tokens_cap")
        return self

@lru_cache
def get_settings() -> Settings:
    return Settings()

