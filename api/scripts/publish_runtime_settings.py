"""Publish the current runtime settings as one plaintext Nacos JSON document."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from dotenv import dotenv_values

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

# The publisher reads the local env snapshot, not the Nacos snapshot it writes.
os.environ["SETTINGS_SOURCE"] = "env"

from config import (  # noqa: E402
    ENV_FILE,
    BootstrapSettings,
    NacosSettingsManager,
    Settings,
)

SENSITIVE_FIELDS = {
    "mysql_password",
    "supabase_service_role_key",
    "deepseek_api_key",
}


def build_settings(client: NacosClient, bootstrap: BootstrapSettings) -> Settings:
    raw = client.get_config(
        data_id=bootstrap.nacos_data_id,
        group=bootstrap.nacos_group,
        timeout=bootstrap.nacos_timeout,
        no_snapshot=True,
    )
    if raw:
        base = NacosSettingsManager.parse(raw).to_nacos_dict()
    else:
        base = Settings().to_nacos_dict()

    explicit = {
        key: value
        for key, value in dotenv_values(ENV_FILE).items()
        if value is not None
    }
    explicit.update(os.environ)
    for field_name in Settings.model_fields:
        env_name = field_name.upper()
        if env_name in explicit:
            base[field_name] = explicit[env_name]
    return Settings.model_validate(base)


def main() -> None:
    parser = argparse.ArgumentParser(description="发布苦作舟运行配置到 Nacos")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    bootstrap = BootstrapSettings()
    from nacos import NacosClient

    client = NacosClient(
        server_addresses=bootstrap.nacos_server_addr,
        namespace=bootstrap.nacos_namespace,
        username=bootstrap.nacos_username,
        password=bootstrap.nacos_password,
    )
    settings = build_settings(client, bootstrap)
    payload = settings.to_nacos_dict()
    content = json.dumps(payload, ensure_ascii=False, indent=2)

    if args.dry_run:
        print(f"data_id={bootstrap.nacos_data_id}")
        print(f"group={bootstrap.nacos_group}")
        print(f"namespace={bootstrap.nacos_namespace}")
        print(f"fields={len(payload)}")
        print(
            "sensitive_configured="
            + ",".join(
                sorted(
                    key
                    for key in SENSITIVE_FIELDS
                    if payload.get(key)
                )
            )
        )
        return

    published = client.publish_config(
        data_id=bootstrap.nacos_data_id,
        group=bootstrap.nacos_group,
        content=content,
        config_type="json",
        timeout=bootstrap.nacos_timeout,
    )
    if not published:
        raise RuntimeError("Nacos 配置发布失败")

    verified = None
    for attempt in range(5):
        raw = client.get_config(
            data_id=bootstrap.nacos_data_id,
            group=bootstrap.nacos_group,
            timeout=bootstrap.nacos_timeout,
            no_snapshot=True,
        )
        if raw:
            verified = NacosSettingsManager.parse(raw)
            break
        if attempt < 4:
            time.sleep(1)
    if verified is None:
        raise RuntimeError("Nacos 配置发布后不可读")
    if verified != settings:
        raise RuntimeError("Nacos 配置回读校验失败")
    print(
        "发布成功: "
        f"namespace={bootstrap.nacos_namespace} "
        f"group={bootstrap.nacos_group} "
        f"data_id={bootstrap.nacos_data_id} "
        f"fields={len(payload)}"
    )


if __name__ == "__main__":
    main()
