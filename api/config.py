"""Application settings loaded from environment variables."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

ENV_FILE = Path(__file__).with_name(".env")


class BootstrapSettings(BaseSettings):
    """Small local environment used to locate and authenticate Nacos."""

    settings_source: str = "env"
    nacos_server_addr: str = "127.0.0.1:8848"
    nacos_namespace: str = "kuzuozhou-dev"
    nacos_data_id: str = "kuzuozhou-api-runtime"
    nacos_group: str = "DEFAULT_GROUP"
    nacos_username: str = "nacos"
    nacos_password: str = "nacos"
    nacos_timeout: float = 10.0
    nacos_refresh_seconds: float = 300.0

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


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

    supabase_url: str = ""
    supabase_connect_ip: str | None = None
    supabase_service_role_key: SecretStr | None = None
    deepseek_api_key: SecretStr | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    agent_chat_timeout_seconds: float = 120.0
    agent_runtime_idle_ttl_seconds: int = 1800
    agent_runtime_sweep_interval_seconds: int = 300

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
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

    def to_nacos_dict(self) -> dict[str, Any]:
        """Serialize secret values for the trusted Nacos configuration."""
        values: dict[str, Any] = {}
        for name in type(self).model_fields:
            value = getattr(self, name)
            values[name] = (
                value.get_secret_value()
                if isinstance(value, SecretStr)
                else value
            )
        return values


RESTART_REQUIRED_FIELDS = frozenset(
    {
        "app_name",
        "app_version",
        "mysql_host",
        "mysql_port",
        "mysql_database",
        "mysql_user",
        "mysql_password",
        "mysql_charset",
        "mysql_connect_timeout",
        "supabase_url",
        "supabase_service_role_key",
        "redis_url",
        "redis_socket_timeout_seconds",
    }
)


class NacosSettingsError(RuntimeError):
    """Nacos configuration could not be loaded or validated."""


class NacosSettingsManager:
    """Load one JSON config from Nacos and atomically replace the snapshot."""

    def __init__(
        self,
        bootstrap: BootstrapSettings | None = None,
        client: Any = None,
    ) -> None:
        self.bootstrap = bootstrap or BootstrapSettings()
        self._client = client
        self._settings: Settings | None = None
        self._lock = threading.RLock()
        self._pending_restart = False
        self._watcher_registered = False
        self._refresh_task: Any = None
        self._watcher_callback = self._handle_config_change

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from nacos import NacosClient
            except ImportError as exc:
                raise NacosSettingsError(
                    "缺少依赖 nacos-sdk-python"
                ) from exc
            self._client = NacosClient(
                server_addresses=self.bootstrap.nacos_server_addr,
                namespace=self.bootstrap.nacos_namespace,
                username=self.bootstrap.nacos_username,
                password=self.bootstrap.nacos_password,
            )
        return self._client

    def _fetch_raw(self) -> str:
        try:
            content = self._get_client().get_config(
                data_id=self.bootstrap.nacos_data_id,
                group=self.bootstrap.nacos_group,
                timeout=self.bootstrap.nacos_timeout,
                no_snapshot=True,
            )
        except Exception as exc:
            raise NacosSettingsError(
                "拉取 Nacos 配置失败: "
                f"data_id={self.bootstrap.nacos_data_id}"
            ) from exc
        if not content or not str(content).strip():
            raise NacosSettingsError("Nacos 配置为空")
        return str(content)

    @staticmethod
    def parse(content: str) -> Settings:
        try:
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise NacosSettingsError("Nacos 配置不是合法 JSON") from exc
        if not isinstance(payload, dict):
            raise NacosSettingsError("Nacos 配置顶层必须是 JSON 对象")
        unknown = sorted(set(payload) - set(Settings.model_fields))
        if unknown:
            raise NacosSettingsError(
                "Nacos 配置包含未知字段: " + ", ".join(unknown)
            )
        try:
            return Settings.model_validate(payload)
        except Exception as exc:
            raise NacosSettingsError("Nacos 配置校验失败") from exc

    def get(self) -> Settings:
        with self._lock:
            if self._settings is None:
                raise NacosSettingsError("Nacos 配置尚未加载")
            return self._settings

    @property
    def pending_restart(self) -> bool:
        with self._lock:
            return self._pending_restart

    def load_initial_sync(self) -> Settings:
        config = self.parse(self._fetch_raw())
        self._replace(config, initial=True)
        logging.getLogger(__name__).info(
            "Nacos 配置加载成功: data_id=%s group=%s",
            self.bootstrap.nacos_data_id,
            self.bootstrap.nacos_group,
        )
        return config

    def _replace(self, incoming: Settings, *, initial: bool = False) -> bool:
        with self._lock:
            current = self._settings
            if current is not None and not initial:
                restart_values = {
                    name: getattr(current, name)
                    for name in RESTART_REQUIRED_FIELDS
                }
                if any(
                    getattr(incoming, name) != value
                    for name, value in restart_values.items()
                ):
                    self._pending_restart = True
                incoming = incoming.model_copy(update=restart_values)
            if incoming == current:
                return False
            self._settings = incoming
            return True

    async def refresh(self) -> bool:
        import asyncio

        try:
            config = await asyncio.to_thread(
                lambda: self.parse(self._fetch_raw())
            )
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Nacos 配置刷新失败，继续使用上一版: %s",
                type(exc).__name__,
            )
            return False
        return self._replace(config)

    def _handle_config_change(self, params: Mapping[str, Any]) -> None:
        content = params.get("content") or params.get("raw_content")
        if not isinstance(content, str):
            return
        try:
            incoming = self.parse(content)
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Nacos 推送配置无效，继续使用上一版: %s",
                type(exc).__name__,
            )
            return
        if self._replace(incoming):
            logging.getLogger(__name__).info(
                "Nacos 配置已热更新: pending_restart=%s",
                self._pending_restart,
            )

    async def start(self) -> None:
        import asyncio

        if self._settings is None:
            await asyncio.to_thread(self.load_initial_sync)
        try:
            await asyncio.to_thread(
                self._get_client().add_config_watcher,
                self.bootstrap.nacos_data_id,
                self.bootstrap.nacos_group,
                self._watcher_callback,
            )
            self._watcher_registered = True
        except Exception:
            logging.getLogger(__name__).exception(
                "Nacos 监听注册失败，降级为定时刷新"
            )
        self._refresh_task = asyncio.create_task(
            self._refresh_loop(),
            name="nacos-settings-refresh",
        )

    async def stop(self) -> None:
        import asyncio

        task = self._refresh_task
        self._refresh_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if self._watcher_registered:
            try:
                await asyncio.to_thread(
                    self._get_client().remove_config_watcher,
                    self.bootstrap.nacos_data_id,
                    self.bootstrap.nacos_group,
                    self._watcher_callback,
                    remove_all=True,
                )
            except Exception:
                logging.getLogger(__name__).exception(
                    "Nacos 监听注销失败"
                )
            finally:
                self._watcher_registered = False

    async def _refresh_loop(self) -> None:
        import asyncio

        while True:
            await asyncio.sleep(self.bootstrap.nacos_refresh_seconds)
            await self.refresh()


_nacos_manager: NacosSettingsManager | None = None


def get_settings() -> Settings:
    global _nacos_manager
    bootstrap = BootstrapSettings()
    if bootstrap.settings_source.strip().lower() != "nacos":
        return Settings()
    if _nacos_manager is None:
        _nacos_manager = NacosSettingsManager(bootstrap)
    with _nacos_manager._lock:
        if _nacos_manager._settings is None:
            return _nacos_manager.load_initial_sync()
    return _nacos_manager.get()


def get_nacos_settings_manager() -> NacosSettingsManager | None:
    bootstrap = BootstrapSettings()
    if bootstrap.settings_source.strip().lower() != "nacos":
        return None
    get_settings()
    return _nacos_manager
