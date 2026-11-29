"""Unit tests for agent providers and registry."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from agent_providers.agentscope import AgentscopeProvider
from agent_providers.agentscope_runtime import AgentScopeRuntime
from agent_providers.base import (
    AgentModelConfigurationError,
    AgentProbeNotSupportedError,
    AgentProviderConfigError,
    AgentRuntimeNotSupportedError,
    DuplicateAgentProviderError,
    UnknownAgentProviderError,
)
from agent_providers.registry import get_agent_provider_registry
from agent_chat_service import AgentChatService
from agent_schemas import (
    AgentscopeConfigInput,
    AgentWrite,
    ExternalAgentConfigInput,
)
from config import Settings
from models import Agent, AgentscopeAgentConfig


def agentscope_body(**overrides) -> AgentWrite:
    values = {
        "agent_key": "test-agent",
        "display_name": "测试智能体",
        "agent_type": "agentscope",
        "agentscope_config": AgentscopeConfigInput(
            model_provider="deepseek",
            model_name="deepseek-chat",
            system_prompt="你是测试助手",
            runtime_config={"max_iters": 10},
        ),
    }
    values.update(overrides)
    return AgentWrite(**values)


def http_body(**overrides) -> AgentWrite:
    values = {
        "agent_key": "test-http",
        "display_name": "测试 HTTP 智能体",
        "agent_type": "http",
        "external_config": ExternalAgentConfigInput(
            protocol="http",
            endpoint="https://example.com/agent",
            timeout_seconds=30,
        ),
    }
    values.update(overrides)
    return AgentWrite(**values)


def a2a_body(**overrides) -> AgentWrite:
    values = {
        "agent_key": "test-a2a",
        "display_name": "测试 A2A 智能体",
        "agent_type": "a2a",
        "external_config": ExternalAgentConfigInput(
            protocol="a2a",
            agent_card_url="https://example.com/agent-card.json",
            auth_type="bearer",
            auth_ref="secret://agents/test-a2a",
            timeout_seconds=30,
        ),
    }
    values.update(overrides)
    return AgentWrite(**values)


class AgentProviderRegistryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = get_agent_provider_registry()

    def test_builtin_descriptors_are_available(self) -> None:
        descriptors = self.registry.descriptors()
        self.assertEqual(
            [item.provider_type for item in descriptors],
            ["a2a", "agentscope", "http"],
        )
        for descriptor in descriptors:
            self.assertFalse(descriptor.supports_probe)
            field_keys = [field.key for field in descriptor.fields]
            self.assertEqual(len(field_keys), len(set(field_keys)))
        by_type = {item.provider_type: item for item in descriptors}
        self.assertTrue(by_type["agentscope"].supports_runtime)
        self.assertEqual(
            by_type["agentscope"].capabilities,
            ["configuration", "chat"],
        )
        self.assertFalse(by_type["http"].supports_runtime)
        self.assertFalse(by_type["a2a"].supports_runtime)

    def test_duplicate_provider_is_rejected(self) -> None:
        from agent_providers.registry import AgentProviderRegistry

        with self.assertRaises(DuplicateAgentProviderError):
            AgentProviderRegistry(
                [AgentscopeProvider(), AgentscopeProvider()]
            )

    def test_unknown_provider_is_rejected(self) -> None:
        with self.assertRaises(UnknownAgentProviderError):
            self.registry.get("unknown")

    def test_configs_are_validated_by_provider(self) -> None:
        self.registry.validate(agentscope_body())
        self.registry.validate(http_body())
        self.registry.validate(a2a_body())

        with self.assertRaises(AgentProviderConfigError):
            self.registry.validate(
                agentscope_body(agentscope_config=None)
            )
        with self.assertRaises(AgentProviderConfigError):
            self.registry.validate(
                http_body(
                    external_config=ExternalAgentConfigInput(
                        protocol="http",
                        agent_card_url="https://example.com/card.json",
                    )
                )
            )
        with self.assertRaises(AgentProviderConfigError):
            self.registry.validate(
                a2a_body(
                    external_config=ExternalAgentConfigInput(
                        protocol="a2a",
                        agent_card_url="https://example.com/card.json",
                        auth_ref="plain-text-token",
                    )
                )
            )

    def test_provider_builds_typed_storage_config(self) -> None:
        agentscope_config = self.registry.get("agentscope").build_config(
            agentscope_body()
        )
        self.assertIsNotNone(agentscope_config.agentscope_config)
        self.assertIsNone(agentscope_config.external_config)

        a2a_config = self.registry.get("a2a").build_config(a2a_body())
        self.assertIsNone(a2a_config.agentscope_config)
        self.assertEqual(a2a_config.external_config.protocol, "a2a")


class AgentProviderSkeletonTest(unittest.IsolatedAsyncioTestCase):
    async def test_probe_does_not_fake_success(self) -> None:
        provider = get_agent_provider_registry().get("http")
        with self.assertRaises(AgentProbeNotSupportedError):
            await provider.probe(http_body())

    async def test_agentscope_requires_model_key(self) -> None:
        agent = Agent(
            agent_key="test-agent",
            display_name="测试智能体",
            agent_type="agentscope",
            agentscope_config=AgentscopeAgentConfig(
                model_provider="deepseek",
                model_name="deepseek-chat",
                system_prompt="你是测试助手",
                runtime_config={},
            ),
        )
        provider = AgentscopeProvider(
            Settings(deepseek_api_key=None, _env_file=None)
        )
        with self.assertRaises(AgentModelConfigurationError):
            await provider.build_runtime(agent)

    async def test_runtime_adapter_returns_text_and_closes_client(self) -> None:
        class FakeClient:
            closed = False

            async def close(self) -> None:
                self.closed = True

        class FakeScopeAgent:
            def __init__(self) -> None:
                self.model = SimpleNamespace(client=FakeClient())

            async def reply(self, _):
                return SimpleNamespace(
                    id="reply-1",
                    get_text_content=lambda: "真实结构回复",
                )

        scope_agent = FakeScopeAgent()
        runtime = AgentScopeRuntime(scope_agent)
        result = await runtime.reply("你好")
        await runtime.close()

        self.assertEqual(result.text, "真实结构回复")
        self.assertEqual(result.reply_id, "reply-1")
        self.assertTrue(scope_agent.model.client.closed)

    async def test_runtime_adapter_streams_text_events(self) -> None:
        from agentscope.event import (
            ReplyEndEvent,
            ReplyStartEvent,
            TextBlockDeltaEvent,
        )

        class FakeScopeAgent:
            async def reply_stream(self, _):
                yield ReplyStartEvent(
                    session_id="session-1",
                    reply_id="reply-1",
                    name="测试智能体",
                )
                yield TextBlockDeltaEvent(
                    reply_id="reply-1",
                    block_id="block-1",
                    delta="舟师",
                )
                yield TextBlockDeltaEvent(
                    reply_id="reply-1",
                    block_id="block-1",
                    delta="已连接",
                )
                yield ReplyEndEvent(
                    session_id="session-1",
                    reply_id="reply-1",
                )

        runtime = AgentScopeRuntime(FakeScopeAgent())
        events = [event async for event in runtime.reply_stream("你好")]
        self.assertEqual(
            [event.event_type for event in events],
            ["start", "text_delta", "text_delta", "done"],
        )
        self.assertEqual(events[1].data["delta"], "舟师")

    async def test_unsupported_provider_runtime_fails_closed(self) -> None:
        agent = Agent(
            agent_key="test-http",
            display_name="HTTP 智能体",
            agent_type="http",
        )
        with self.assertRaises(AgentRuntimeNotSupportedError):
            await AgentChatService().chat(
                agent,
                "你好",
                user_id="test-user",
                session_id="test-session",
                history=[],
            )


if __name__ == "__main__":
    unittest.main()
