"""Register the two initial AgentScope agents without overwriting existing rows."""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from config import get_settings  # noqa: E402
from models import Agent, AgentscopeAgentConfig  # noqa: E402


EXAMPLES = (
    {
        "agent_key": "zhou-shi",
        "display_name": "舟师",
        "description": "苦作舟内置阅读与学习助手",
        "capabilities": ["reading", "learning", "tutoring"],
        "system_prompt": (
            "你是舟师，面向正在学习计算机、数学和机器学习的程序员。"
            "回答应结合用户当前材料和阅读进度，避免编造不存在的材料内容。"
        ),
    },
    {
        "agent_key": "general-assistant",
        "display_name": "通用助手",
        "description": "用于验证平台多智能体注册与运行的通用助手",
        "capabilities": ["general", "writing", "analysis"],
        "system_prompt": (
            "你是一个通用智能助手。请准确、简洁地回答问题；"
            "信息不足时明确说明，不要编造事实。"
        ),
    },
)


def main() -> None:
    engine = create_engine(get_settings().mysql_sync_url)
    created: list[str] = []
    skipped: list[str] = []

    with Session(engine) as session:
        for item in EXAMPLES:
            exists = session.scalar(
                select(Agent.id).where(Agent.agent_key == item["agent_key"])
            )
            if exists is not None:
                skipped.append(item["agent_key"])
                continue

            agent = Agent(
                agent_key=item["agent_key"],
                display_name=item["display_name"],
                description=item["description"],
                agent_type="agentscope",
                capabilities=item["capabilities"],
                extra_metadata={"seeded": True},
                is_enabled=True,
                agentscope_config=AgentscopeAgentConfig(
                    model_provider="deepseek",
                    model_name="deepseek-chat",
                    system_prompt=item["system_prompt"],
                    runtime_config={"max_iters": 20},
                ),
            )
            session.add(agent)
            created.append(item["agent_key"])

        session.commit()

    engine.dispose()
    print(f"created={created}")
    print(f"skipped={skipped}")


if __name__ == "__main__":
    main()
