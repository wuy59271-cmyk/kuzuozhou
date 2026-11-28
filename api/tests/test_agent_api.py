"""Integration tests for agent CRUD and platform roles."""

from __future__ import annotations

import os
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

import main
from auth import get_current_user_id
from config import get_settings
from models import Agent, PlatformUser

ADMIN_ID = "11111111-1111-1111-1111-111111111111"
MEMBER_ID = "22222222-2222-2222-2222-222222222222"
UNKNOWN_ID = "33333333-3333-3333-3333-333333333333"


class AgentApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        database_name = get_settings().mysql_database
        if (
            os.environ.get("KUZUOZHOU_TEST_DATABASE") != "1"
            or not database_name.endswith("_test")
        ):
            raise RuntimeError(
                "集成测试拒绝运行：必须设置 KUZUOZHOU_TEST_DATABASE=1，"
                "并使用名称以 _test 结尾的隔离数据库"
            )
        cls.engine = create_engine(get_settings().mysql_sync_url)
        with Session(cls.engine) as session:
            session.query(PlatformUser).delete()
            session.query(Agent).delete()
            session.add_all(
                [
                    PlatformUser(user_id=ADMIN_ID, role="admin", is_enabled=True),
                    PlatformUser(user_id=MEMBER_ID, role="member", is_enabled=True),
                ]
            )
            session.commit()
        cls.client = TestClient(main.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        main.app.dependency_overrides.clear()
        with Session(cls.engine) as session:
            session.execute(delete(Agent))
            session.execute(delete(PlatformUser))
            session.commit()
        cls.engine.dispose()

    def as_user(self, user_id: str) -> None:
        main.app.dependency_overrides[get_current_user_id] = lambda: user_id

    def test_agent_crud_and_permissions(self) -> None:
        self.as_user(ADMIN_ID)
        providers = self.client.get("/api/v1/agents/providers")
        self.assertEqual(providers.status_code, 200, providers.text)
        self.assertEqual(
            [item["provider_type"] for item in providers.json()],
            ["a2a", "agentscope", "http"],
        )

        local_payload = {
            "agent_key": "test-tutor",
            "display_name": "测试导师",
            "description": "本地 AgentScope 智能体",
            "agent_type": "agentscope",
            "capabilities": ["teaching"],
            "metadata": {"purpose": "test"},
            "is_enabled": True,
            "agentscope_config": {
                "model_provider": "deepseek",
                "model_name": "deepseek-chat",
                "system_prompt": "你是测试导师",
                "runtime_config": {"max_iters": 10},
            },
        }
        created = self.client.post("/api/v1/agents", json=local_payload)
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(
            created.json()["agentscope_config"]["system_prompt"],
            "你是测试导师",
        )

        duplicate = self.client.post("/api/v1/agents", json=local_payload)
        self.assertEqual(duplicate.status_code, 409, duplicate.text)

        self.as_user(MEMBER_ID)
        member_providers = self.client.get("/api/v1/agents/providers")
        self.assertEqual(member_providers.status_code, 403, member_providers.text)

        member_list = self.client.get("/api/v1/agents")
        self.assertEqual(member_list.status_code, 200, member_list.text)
        self.assertIsNone(member_list.json()[0]["agentscope_config"])

        member_detail = self.client.get("/api/v1/agents/test-tutor")
        self.assertEqual(member_detail.status_code, 200, member_detail.text)
        self.assertIsNone(member_detail.json()["agentscope_config"])

        member_create = self.client.post("/api/v1/agents", json=local_payload)
        self.assertEqual(member_create.status_code, 403, member_create.text)

        self.as_user(UNKNOWN_ID)
        unknown_access = self.client.get("/api/v1/agents")
        self.assertEqual(unknown_access.status_code, 403, unknown_access.text)

        self.as_user(ADMIN_ID)
        external_payload = {
            "agent_key": "test-a2a",
            "display_name": "测试 A2A 智能体",
            "description": "外部智能体",
            "agent_type": "a2a",
            "capabilities": ["review"],
            "metadata": {},
            "is_enabled": True,
            "external_config": {
                "protocol": "a2a",
                "agent_card_url": "https://example.com/agent-card.json",
                "auth_type": "bearer",
                "auth_ref": "secret://test-a2a",
                "timeout_seconds": 30,
                "runtime_config": {"streaming": True},
            },
        }
        external = self.client.post("/api/v1/agents", json=external_payload)
        self.assertEqual(external.status_code, 201, external.text)
        self.assertEqual(
            external.json()["external_config"]["protocol"],
            "a2a",
        )

        disabled = self.client.patch(
            "/api/v1/agents/test-tutor/enabled",
            json={"is_enabled": False},
        )
        self.assertEqual(disabled.status_code, 200, disabled.text)
        self.assertEqual(disabled.json()["version"], 2)

        self.as_user(MEMBER_ID)
        hidden = self.client.get("/api/v1/agents/test-tutor")
        self.assertEqual(hidden.status_code, 404, hidden.text)

        self.as_user(ADMIN_ID)
        admin_list = self.client.get(
            "/api/v1/agents",
            params={"include_disabled": True},
        )
        self.assertEqual(admin_list.status_code, 200, admin_list.text)
        keys = {item["agent_key"] for item in admin_list.json()}
        self.assertEqual(keys, {"test-tutor", "test-a2a"})

        deleted = self.client.delete("/api/v1/agents/test-tutor")
        self.assertEqual(deleted.status_code, 204, deleted.text)

    def test_invalid_runtime_config_is_rejected(self) -> None:
        self.as_user(ADMIN_ID)
        payload = {
            "agent_key": "invalid-agent",
            "display_name": "无效智能体",
            "agent_type": "a2a",
            "external_config": {
                "protocol": "a2a",
                "endpoint": "https://example.com",
            },
        }
        response = self.client.post("/api/v1/agents", json=payload)
        self.assertEqual(response.status_code, 422, response.text)


if __name__ == "__main__":
    unittest.main()
