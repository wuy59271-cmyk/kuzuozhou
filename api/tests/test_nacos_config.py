"""Unit tests for Nacos snapshot, hot reload, and restart boundaries."""

from __future__ import annotations

import asyncio
import json
import unittest

from config import (
    BootstrapSettings,
    NacosSettingsError,
    NacosSettingsManager,
    Settings,
)


def payload(**overrides):
    values = Settings().to_nacos_dict()
    values.update(overrides)
    return json.dumps(values, ensure_ascii=False)


class NacosSettingsManagerTest(unittest.TestCase):
    def manager(self) -> NacosSettingsManager:
        return NacosSettingsManager(
            BootstrapSettings(
                settings_source="nacos",
                nacos_server_addr="127.0.0.1:8848",
                nacos_namespace="test",
                nacos_data_id="test-runtime",
            )
        )

    def test_parse_rejects_unknown_fields(self) -> None:
        raw = json.loads(payload())
        raw["unknown_field"] = "value"
        with self.assertRaises(NacosSettingsError):
            NacosSettingsManager.parse(json.dumps(raw))

    def test_hot_reload_updates_model_fields(self) -> None:
        manager = self.manager()
        initial = manager.parse(payload(deepseek_base_url="https://old.example"))
        manager._replace(initial, initial=True)

        changed = manager.parse(
            payload(
                deepseek_base_url="https://new.example",
                agent_chat_timeout_seconds=60,
            )
        )
        self.assertTrue(manager._replace(changed))
        self.assertEqual(
            manager.get().deepseek_base_url,
            "https://new.example",
        )
        self.assertEqual(manager.get().agent_chat_timeout_seconds, 60)
        self.assertFalse(manager._pending_restart)

    def test_restart_fields_are_kept_until_restart(self) -> None:
        manager = self.manager()
        initial = manager.parse(payload(mysql_host="initial-db"))
        manager._replace(initial, initial=True)

        changed = manager.parse(
            payload(
                mysql_host="new-db",
                deepseek_base_url="https://hot.example",
            )
        )
        self.assertTrue(manager._replace(changed))
        self.assertEqual(manager.get().mysql_host, "initial-db")
        self.assertEqual(
            manager.get().deepseek_base_url,
            "https://hot.example",
        )
        self.assertTrue(manager._pending_restart)

    def test_invalid_watcher_update_keeps_previous_snapshot(self) -> None:
        manager = self.manager()
        initial = manager.parse(payload())
        manager._replace(initial, initial=True)
        manager._handle_config_change({"content": "{bad-json"})
        self.assertIs(manager.get(), initial)

    def test_refresh_failure_keeps_previous_snapshot(self) -> None:
        class FailingClient:
            def get_config(self, **_):
                raise RuntimeError("offline")

        manager = NacosSettingsManager(
            BootstrapSettings(settings_source="nacos"),
            client=FailingClient(),
        )
        initial = manager.parse(payload())
        manager._replace(initial, initial=True)
        self.assertFalse(asyncio.run(manager.refresh()))
        self.assertIs(manager.get(), initial)


if __name__ == "__main__":
    unittest.main()
