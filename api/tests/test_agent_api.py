"""Integration tests for agent CRUD and platform roles."""

from __future__ import annotations

import os
import unittest
from contextlib import asynccontextmanager

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

import main
from agent_chat_service import get_agent_chat_service
from agent_providers.base import AgentChatResult, AgentHistoryMessage
from auth import get_current_user_id
from config import get_settings
from models import Agent, AgentMessage, AgentRun, PlatformUser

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

    def test_mcp_skill_crud_and_agent_bindings(self) -> None:
        self.as_user(ADMIN_ID)
        mcp_payload = {
            "mcp_key": "search-tools",
            "display_name": "搜索工具",
            "description": "测试 MCP",
            "transport": "stdio",
            "command": "npx",
            "args": ["search-mcp"],
            "environment": {"LOG_LEVEL": "info"},
            "headers": {},
            "secret_environment": {
                "SEARCH_TOKEN": "secret://mcp/search-token",
            },
            "config": {"scope": "test"},
            "is_enabled": True,
        }
        created_mcp = self.client.post("/api/v1/mcp-servers", json=mcp_payload)
        self.assertEqual(created_mcp.status_code, 201, created_mcp.text)
        self.assertEqual(
            created_mcp.json()["secret_environment_keys"],
            ["SEARCH_TOKEN"],
        )
        self.assertNotIn(
            "secret://mcp/search-token",
            created_mcp.text,
        )

        duplicate_mcp = self.client.post(
            "/api/v1/mcp-servers",
            json=mcp_payload,
        )
        self.assertEqual(duplicate_mcp.status_code, 409, duplicate_mcp.text)

        invalid_secret = {
            **mcp_payload,
            "mcp_key": "invalid-secret",
            "environment": {"API_KEY": "plain-text"},
            "secret_environment": {},
        }
        invalid_secret_response = self.client.post(
            "/api/v1/mcp-servers",
            json=invalid_secret,
        )
        self.assertEqual(
            invalid_secret_response.status_code,
            422,
            invalid_secret_response.text,
        )

        hidden_secret_config = {
            **mcp_payload,
            "mcp_key": "invalid-config",
            "secret_environment": {},
            "config": {"api_key": "plain-text"},
        }
        hidden_secret_response = self.client.post(
            "/api/v1/mcp-servers",
            json=hidden_secret_config,
        )
        self.assertEqual(
            hidden_secret_response.status_code,
            422,
            hidden_secret_response.text,
        )

        update_secret_preserved = {
            key: value
            for key, value in mcp_payload.items()
            if key != "secret_environment"
        }
        update_secret_preserved["display_name"] = "搜索工具 v2"
        updated_mcp = self.client.put(
            "/api/v1/mcp-servers/search-tools",
            json=update_secret_preserved,
        )
        self.assertEqual(updated_mcp.status_code, 200, updated_mcp.text)
        self.assertEqual(
            updated_mcp.json()["secret_environment_keys"],
            ["SEARCH_TOKEN"],
        )

        overlap_secret = {
            **update_secret_preserved,
            "environment": {"SEARCH_TOKEN": "not-a-secret"},
        }
        overlap_response = self.client.put(
            "/api/v1/mcp-servers/search-tools",
            json=overlap_secret,
        )
        self.assertEqual(overlap_response.status_code, 422, overlap_response.text)

        skill_payload = {
            "skill_key": "reading-method",
            "display_name": "阅读方法",
            "description": "测试 Skill",
            "source_path": "skills/reading-method",
            "instructions": "先读摘要",
            "config": {"version": 1},
            "is_enabled": True,
        }
        created_skill = self.client.post("/api/v1/skills", json=skill_payload)
        self.assertEqual(created_skill.status_code, 201, created_skill.text)

        duplicate_skill = self.client.post("/api/v1/skills", json=skill_payload)
        self.assertEqual(duplicate_skill.status_code, 409, duplicate_skill.text)

        agent_payload = {
            "agent_key": "resource-agent",
            "display_name": "资源配置测试智能体",
            "agent_type": "agentscope",
            "agentscope_config": {
                "model_provider": "deepseek",
                "model_name": "deepseek-chat",
                "system_prompt": "你是测试助手",
                "runtime_config": {},
            },
        }
        created_agent = self.client.post(
            "/api/v1/agents",
            json=agent_payload,
        )
        self.assertEqual(created_agent.status_code, 201, created_agent.text)

        first_attach = self.client.put(
            "/api/v1/agents/resource-agent/mcp-servers/search-tools"
        )
        self.assertEqual(first_attach.status_code, 200, first_attach.text)
        second_attach = self.client.put(
            "/api/v1/agents/resource-agent/mcp-servers/search-tools"
        )
        self.assertEqual(second_attach.status_code, 200, second_attach.text)
        self.assertEqual(len(second_attach.json()["mcp_servers"]), 1)

        first_skill_attach = self.client.put(
            "/api/v1/agents/resource-agent/skills/reading-method"
        )
        self.assertEqual(
            first_skill_attach.status_code,
            200,
            first_skill_attach.text,
        )

        self.as_user(MEMBER_ID)
        member_mcp_list = self.client.get("/api/v1/mcp-servers")
        self.assertEqual(member_mcp_list.status_code, 403, member_mcp_list.text)
        member_skill_list = self.client.get("/api/v1/skills")
        self.assertEqual(member_skill_list.status_code, 403, member_skill_list.text)

        member_agent = self.client.get("/api/v1/agents/resource-agent")
        self.assertEqual(member_agent.status_code, 200, member_agent.text)
        summary = member_agent.json()
        self.assertEqual(summary["mcp_servers"][0]["mcp_key"], "search-tools")
        self.assertNotIn("command", summary["mcp_servers"][0])
        self.assertNotIn("secret_environment_keys", summary["mcp_servers"][0])
        self.assertEqual(summary["skills"][0]["skill_key"], "reading-method")

        self.as_user(ADMIN_ID)
        detached_mcp = self.client.delete(
            "/api/v1/agents/resource-agent/mcp-servers/search-tools"
        )
        self.assertEqual(detached_mcp.status_code, 204, detached_mcp.text)
        detached_skill = self.client.delete(
            "/api/v1/agents/resource-agent/skills/reading-method"
        )
        self.assertEqual(detached_skill.status_code, 204, detached_skill.text)

        final_agent = self.client.get("/api/v1/agents/resource-agent")
        self.assertEqual(final_agent.json()["mcp_servers"], [])
        self.assertEqual(final_agent.json()["skills"], [])

        reattached_mcp = self.client.put(
            "/api/v1/agents/resource-agent/mcp-servers/search-tools"
        )
        self.assertEqual(reattached_mcp.status_code, 200, reattached_mcp.text)
        reattached_skill = self.client.put(
            "/api/v1/agents/resource-agent/skills/reading-method"
        )
        self.assertEqual(reattached_skill.status_code, 200, reattached_skill.text)

        deleted_mcp = self.client.delete("/api/v1/mcp-servers/search-tools")
        self.assertEqual(deleted_mcp.status_code, 204, deleted_mcp.text)
        deleted_skill = self.client.delete("/api/v1/skills/reading-method")
        self.assertEqual(deleted_skill.status_code, 204, deleted_skill.text)

        linked_agent = self.client.get("/api/v1/agents/resource-agent")
        self.assertEqual(linked_agent.json()["mcp_servers"], [])
        self.assertEqual(linked_agent.json()["skills"], [])

    def test_agent_chat_route_uses_runtime_and_permissions(self) -> None:
        class FakeChatService:
            def __init__(self) -> None:
                self.messages: list[str] = []

            async def chat(
                self,
                agent,
                message: str,
                *,
                user_id: str,
                session_id: str,
                history: list[AgentHistoryMessage],
            ) -> AgentChatResult:
                del user_id, session_id, history
                self.messages.append(message)
                return AgentChatResult(
                    text=f"{agent.display_name}：{message}",
                    reply_id="reply-test",
                )

        fake_service = FakeChatService()
        main.app.dependency_overrides[get_agent_chat_service] = (
            lambda: fake_service
        )
        try:
            self.as_user(ADMIN_ID)
            agent_payload = {
                "agent_key": "chat-agent",
                "display_name": "聊天测试智能体",
                "agent_type": "agentscope",
                "agentscope_config": {
                    "model_provider": "deepseek",
                    "model_name": "deepseek-chat",
                    "system_prompt": "你是测试助手",
                    "runtime_config": {"max_iters": 5},
                },
            }
            created = self.client.post("/api/v1/agents", json=agent_payload)
            self.assertEqual(created.status_code, 201, created.text)

            self.as_user(MEMBER_ID)
            reply = self.client.post(
                "/api/v1/agents/chat-agent/chat",
                json={"message": "你好"},
            )
            self.assertEqual(reply.status_code, 200, reply.text)
            self.assertEqual(reply.json()["reply_id"], "reply-test")
            self.assertTrue(reply.json()["session_id"])
            self.assertTrue(reply.json()["run_id"])
            self.assertEqual(len(fake_service.messages), 1)
            prompt = fake_service.messages[0]
            self.assertIn("[第一层 核心教材]", prompt)
            self.assertIn("[第二层 学习状态]", prompt)
            self.assertIn("[用户问题]\n你好", prompt)
            self.assertIn("[用户问题]\n你好", reply.json()["text"])

            self.as_user(ADMIN_ID)
            disabled = self.client.patch(
                "/api/v1/agents/chat-agent/enabled",
                json={"is_enabled": False},
            )
            self.assertEqual(disabled.status_code, 200, disabled.text)

            self.as_user(MEMBER_ID)
            blocked = self.client.post(
                "/api/v1/agents/chat-agent/chat",
                json={"message": "停用后不应调用"},
            )
            self.assertEqual(blocked.status_code, 409, blocked.text)
            self.assertEqual(len(fake_service.messages), 1)

            self.as_user(ADMIN_ID)
            deleted = self.client.delete("/api/v1/agents/chat-agent")
            self.assertEqual(deleted.status_code, 204, deleted.text)
        finally:
            main.app.dependency_overrides.pop(
                get_agent_chat_service,
                None,
            )

    def test_runtime_config_status_requires_admin(self) -> None:
        self.as_user(ADMIN_ID)
        admin = self.client.get("/api/v1/system/config-status")
        self.assertEqual(admin.status_code, 200, admin.text)
        self.assertEqual(admin.json()["settings_source"], "env")

        self.as_user(MEMBER_ID)
        member = self.client.get("/api/v1/system/config-status")
        self.assertEqual(member.status_code, 403, member.text)

    def test_agent_stream_route_returns_sse_events(self) -> None:
        from agent_providers.base import AgentStreamEvent

        class FakeRuntime:
            def __init__(self) -> None:
                self.closed = False
                self.observed: list[AgentHistoryMessage] = []

            async def observe(
                self,
                history: list[AgentHistoryMessage],
            ) -> None:
                self.observed.extend(history)

            async def reply_stream(self, message: str):
                yield AgentStreamEvent(
                    event_type="start",
                    data={"reply_id": "stream-reply"},
                )
                yield AgentStreamEvent(
                    event_type="text_delta",
                    data={"reply_id": "stream-reply", "delta": message},
                )
                yield AgentStreamEvent(
                    event_type="done",
                    data={"reply_id": "stream-reply"},
                )

            async def close(self) -> None:
                self.closed = True

        fake_runtime = FakeRuntime()

        class FakeChatService:
            async def prepare_runtime(
                self,
                agent,
                *,
                user_id: str,
                session_id: str,
                history: list[AgentHistoryMessage],
            ):
                del agent, user_id, session_id, history
                return fake_runtime

            @asynccontextmanager
            async def session_guard(
                self,
                agent,
                *,
                user_id: str,
                session_id: str,
            ):
                del agent, user_id, session_id
                yield

        main.app.dependency_overrides[get_agent_chat_service] = (
            lambda: FakeChatService()
        )
        try:
            self.as_user(ADMIN_ID)
            payload = {
                "agent_key": "stream-agent",
                "display_name": "流式测试智能体",
                "agent_type": "agentscope",
                "agentscope_config": {
                    "model_provider": "deepseek",
                    "model_name": "deepseek-chat",
                    "system_prompt": "你是测试助手",
                    "runtime_config": {},
                },
            }
            created = self.client.post("/api/v1/agents", json=payload)
            self.assertEqual(created.status_code, 201, created.text)

            with self.client.stream(
                "POST",
                "/api/v1/agents/stream-agent/chat/stream",
                json={"message": "流式回复"},
            ) as response:
                self.assertEqual(response.status_code, 200)
                body = "".join(response.iter_text())
            self.assertIn("event: session", body)
            self.assertIn('"session_id":', body)
            self.assertIn('"run_id":', body)
            self.assertIn("event: start", body)
            self.assertIn("event: text_delta", body)
            self.assertIn("[第一层 核心教材]", body)
            self.assertIn("[第二层 学习状态]", body)
            self.assertIn("[用户问题]\\n流式回复", body)
            self.assertIn("event: done", body)
            self.assertFalse(fake_runtime.closed)

            with Session(self.engine) as db:
                run = (
                    db.query(AgentRun)
                    .filter(AgentRun.user_id == ADMIN_ID)
                    .order_by(AgentRun.started_at.desc())
                    .first()
                )
                self.assertIsNotNone(run)
                assert run is not None
                self.assertEqual(run.status, "completed")
                messages = (
                    db.query(AgentMessage)
                    .filter(AgentMessage.session_id == run.session_id)
                    .order_by(AgentMessage.id)
                    .all()
                )
                self.assertEqual(
                    [message.role for message in messages],
                    ["user", "assistant"],
                )
                self.assertEqual(messages[0].content, "流式回复")
                self.assertIn("[用户问题]\n流式回复", messages[1].content)

            deleted = self.client.delete("/api/v1/agents/stream-agent")
            self.assertEqual(deleted.status_code, 204, deleted.text)
        finally:
            main.app.dependency_overrides.pop(
                get_agent_chat_service,
                None,
            )

    def test_agent_chat_sessions_persist_and_isolate_history(self) -> None:
        class FakeChatService:
            def __init__(self) -> None:
                self.calls: list[dict] = []

            async def chat(
                self,
                agent,
                message: str,
                *,
                user_id: str,
                session_id: str,
                history: list[AgentHistoryMessage],
            ) -> AgentChatResult:
                self.calls.append(
                    {
                        "agent": agent.agent_key,
                        "message": message,
                        "user_id": user_id,
                        "session_id": session_id,
                        "history": history,
                    }
                )
                return AgentChatResult(
                    text=f"第 {len(self.calls)} 次回复",
                    reply_id=f"session-reply-{len(self.calls)}",
                )

        fake_service = FakeChatService()
        main.app.dependency_overrides[get_agent_chat_service] = (
            lambda: fake_service
        )
        try:
            self.as_user(ADMIN_ID)
            payload = {
                "agent_key": "session-agent",
                "display_name": "会话测试智能体",
                "agent_type": "agentscope",
                "agentscope_config": {
                    "model_provider": "deepseek",
                    "model_name": "deepseek-chat",
                    "system_prompt": "你是测试助手",
                    "runtime_config": {},
                },
            }
            created = self.client.post("/api/v1/agents", json=payload)
            self.assertEqual(created.status_code, 201, created.text)

            self.as_user(MEMBER_ID)
            first = self.client.post(
                "/api/v1/agents/session-agent/chat",
                json={
                    "message": "SVM 的核心思想是什么？",
                    "reading_context": {
                        "item_id": "ml-001-svm-1995",
                        "selected_text": "支持向量机寻找最大间隔超平面。",
                    },
                },
            )
            self.assertEqual(first.status_code, 200, first.text)
            session_id = first.json()["session_id"]
            self.assertIn("当前阅读材料：", fake_service.calls[0]["message"])
            self.assertIn(
                "支持向量机寻找最大间隔超平面。",
                fake_service.calls[0]["message"],
            )
            self.assertEqual(fake_service.calls[0]["history"], [])

            second = self.client.post(
                "/api/v1/agents/session-agent/chat",
                json={
                    "message": "它和逻辑回归有什么区别？",
                    "session_id": session_id,
                },
            )
            self.assertEqual(second.status_code, 200, second.text)
            self.assertEqual(second.json()["session_id"], session_id)
            self.assertEqual(
                fake_service.calls[1]["history"],
                [
                    AgentHistoryMessage(
                        role="user",
                        content="SVM 的核心思想是什么？",
                    ),
                    AgentHistoryMessage(
                        role="assistant",
                        content="第 1 次回复",
                    ),
                ],
            )

            fresh = self.client.post(
                "/api/v1/agents/session-agent/chat",
                json={"message": "开始一个新问题"},
            )
            self.assertEqual(fresh.status_code, 200, fresh.text)
            self.assertNotEqual(fresh.json()["session_id"], session_id)
            self.assertEqual(fake_service.calls[2]["history"], [])

            sessions = self.client.get(
                "/api/v1/agent-sessions",
                params={"agent_key": "session-agent"},
            )
            self.assertEqual(sessions.status_code, 200, sessions.text)
            self.assertEqual(len(sessions.json()), 2)
            self.assertEqual(
                {item["id"] for item in sessions.json()},
                {session_id, fresh.json()["session_id"]},
            )

            restored = self.client.get(
                f"/api/v1/agent-sessions/{session_id}/messages"
            )
            self.assertEqual(restored.status_code, 200, restored.text)
            self.assertEqual(
                [item["content"] for item in restored.json()["messages"]],
                [
                    "SVM 的核心思想是什么？",
                    "第 1 次回复",
                    "它和逻辑回归有什么区别？",
                    "第 2 次回复",
                ],
            )
            self.assertEqual(
                restored.json()["session"]["current_item_id"],
                "ml-001-svm-1995",
            )

            self.as_user(ADMIN_ID)
            forbidden = self.client.get(
                f"/api/v1/agent-sessions/{session_id}/messages"
            )
            self.assertEqual(forbidden.status_code, 404, forbidden.text)

            self.as_user(MEMBER_ID)
            invalid_context = self.client.post(
                "/api/v1/agents/session-agent/chat",
                json={
                    "message": "不存在的材料",
                    "reading_context": {"item_id": "not-found"},
                },
            )
            self.assertEqual(invalid_context.status_code, 422)

            with Session(self.engine) as db:
                runs = (
                    db.query(AgentRun)
                    .filter(AgentRun.user_id == MEMBER_ID)
                    .all()
                )
                self.assertEqual(len(runs), 3)
                self.assertTrue(
                    all(run.status == "completed" for run in runs)
                )

            self.as_user(ADMIN_ID)
            deleted = self.client.delete("/api/v1/agents/session-agent")
            self.assertEqual(deleted.status_code, 204, deleted.text)
        finally:
            main.app.dependency_overrides.pop(
                get_agent_chat_service,
                None,
            )

    def test_agent_chat_failure_marks_run_failed(self) -> None:
        class FailingChatService:
            async def chat(
                self,
                agent,
                message: str,
                *,
                user_id: str,
                session_id: str,
                history: list[AgentHistoryMessage],
            ) -> AgentChatResult:
                del agent, message, user_id, session_id, history
                raise RuntimeError("provider unavailable")

        main.app.dependency_overrides[get_agent_chat_service] = (
            lambda: FailingChatService()
        )
        try:
            self.as_user(ADMIN_ID)
            payload = {
                "agent_key": "failing-agent",
                "display_name": "失败测试智能体",
                "agent_type": "agentscope",
                "agentscope_config": {
                    "model_provider": "deepseek",
                    "model_name": "deepseek-chat",
                    "system_prompt": "你是测试助手",
                    "runtime_config": {},
                },
            }
            created = self.client.post("/api/v1/agents", json=payload)
            self.assertEqual(created.status_code, 201, created.text)

            self.as_user(MEMBER_ID)
            failed = self.client.post(
                "/api/v1/agents/failing-agent/chat",
                json={"message": "这轮会失败"},
            )
            self.assertEqual(failed.status_code, 502, failed.text)

            with Session(self.engine) as db:
                run = (
                    db.query(AgentRun)
                    .filter(AgentRun.user_id == MEMBER_ID)
                    .order_by(AgentRun.started_at.desc())
                    .first()
                )
                self.assertIsNotNone(run)
                assert run is not None
                self.assertEqual(run.status, "failed")
                self.assertEqual(run.error, "RuntimeError")
                self.assertIsNotNone(run.finished_at)

            self.as_user(ADMIN_ID)
            deleted = self.client.delete("/api/v1/agents/failing-agent")
            self.assertEqual(deleted.status_code, 204, deleted.text)
        finally:
            main.app.dependency_overrides.pop(
                get_agent_chat_service,
                None,
            )


if __name__ == "__main__":
    unittest.main()
