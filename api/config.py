"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Runtime configuration for the FastAPI service."""

    app_name: str = "Kuzuozhou API"
    app_version: str = "0.8.0"

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_database: str = "kuzuozhou"
    mysql_user: str = "kuzuozhou"
    mysql_password: str = "kuzuozhou"
    mysql_charset: str = "utf8mb4"
    mysql_connect_timeout: int = 5

    redis_url: str = "redis://127.0.0.1:6379/0"
    redis_socket_timeout_seconds: float = 2.0
    health_check_timeout_seconds: float = 2.0

    deepseek_api_key: SecretStr | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    agent_chat_timeout_seconds: float = 120.0

    model_config = SettingsConfigDict(
        env_file=Path(__file__).with_name(".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def mysql_url(self) -> URL:
        """Build a URL object so credentials are escaped correctly."""
        return URL.create(
            drivername="mysql+aiomysql",
            username=self.mysql_user,
            password=self.mysql_password,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": self.mysql_charset},
        )

    @property
    def mysql_sync_url(self) -> URL:
        """Use PyMySQL for Alembic's synchronous migration environment."""
        return self.mysql_url.set(drivername="mysql+pymysql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
