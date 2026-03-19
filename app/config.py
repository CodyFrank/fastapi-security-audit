import os
from functools import cached_property

from dotenv import load_dotenv
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    secret_key: str | None = None
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @cached_property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_secret_key(self):
        if self.secret_key is None or len(self.secret_key) < 32:
            raise ValueError("SECRET_KEY must be set and at least 32 characters long")
        return self


load_dotenv()
settings = Settings(secret_key=os.getenv("SECRET_KEY"))
