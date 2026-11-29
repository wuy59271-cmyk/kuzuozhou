"""Admin-only runtime configuration status."""

from __future__ import annotations

from pydantic import SecretStr

from fastapi import APIRouter, Depends

from config import (
    BootstrapSettings,
    get_nacos_settings_manager,
    get_settings,
)
from permissions import CurrentUser, require_admin

router = APIRouter(prefix="/api/v1/system", tags=["system-config"])


@router.get("/config-status")
async def config_status(
    _: CurrentUser = Depends(require_admin),
) -> dict[str, object]:
    bootstrap = BootstrapSettings()
    settings = get_settings()
    manager = get_nacos_settings_manager()
    return {
        "settings_source": bootstrap.settings_source,
        "nacos_enabled": manager is not None,
        "nacos_namespace": (
            manager.bootstrap.nacos_namespace if manager is not None else None
        ),
        "nacos_data_id": (
            manager.bootstrap.nacos_data_id if manager is not None else None
        ),
        "pending_restart": (
            manager.pending_restart if manager is not None else False
        ),
        "app_version": settings.app_version,
        "agent_chat_timeout_seconds": settings.agent_chat_timeout_seconds,
        "agent_runtime_idle_ttl_seconds": (
            settings.agent_runtime_idle_ttl_seconds
        ),
        "agent_runtime_sweep_interval_seconds": (
            settings.agent_runtime_sweep_interval_seconds
        ),
        "deepseek_base_url": settings.deepseek_base_url,
        "deepseek_key_configured": isinstance(
            settings.deepseek_api_key,
            SecretStr,
        )
        and bool(settings.deepseek_api_key.get_secret_value()),
    }
