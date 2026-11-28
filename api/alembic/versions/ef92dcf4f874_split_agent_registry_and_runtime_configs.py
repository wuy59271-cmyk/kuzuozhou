"""split agent registry and runtime configs

Revision ID: ef92dcf4f874
Revises: f02159a500d2
Create Date: 2026-11-29 01:11:06.024329

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'ef92dcf4f874'
down_revision: Union[str, None] = 'f02159a500d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Rename in place so IDs referenced by MCP/Skill bindings are preserved.
    op.rename_table("agent_configs", "agents")
    op.drop_index("ix_agent_configs_enabled", table_name="agents")
    op.create_index("ix_agents_enabled", "agents", ["is_enabled"], unique=False)
    op.drop_constraint("uq_agent_configs_agent_key", "agents", type_="unique")
    op.create_unique_constraint("uq_agents_agent_key", "agents", ["agent_key"])

    op.add_column("agents", sa.Column("agent_type", sa.String(length=32), nullable=True))
    op.add_column("agents", sa.Column("capabilities", sa.JSON(), nullable=True))
    op.add_column("agents", sa.Column("metadata", sa.JSON(), nullable=True))
    op.add_column(
        "agents",
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=True),
    )
    op.execute(
        """
        UPDATE agents
        SET agent_type = 'agentscope',
            capabilities = JSON_ARRAY(),
            metadata = JSON_OBJECT(),
            version = 1
        """
    )
    op.alter_column(
        "agents",
        "agent_type",
        existing_type=sa.String(length=32),
        nullable=False,
    )
    op.alter_column("agents", "capabilities", existing_type=sa.JSON(), nullable=False)
    op.alter_column("agents", "metadata", existing_type=sa.JSON(), nullable=False)
    op.alter_column(
        "agents",
        "version",
        existing_type=sa.Integer(),
        server_default=None,
        nullable=False,
    )
    op.create_index("ix_agents_type", "agents", ["agent_type"], unique=False)

    op.create_table(
        "agentscope_agent_configs",
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("model_provider", sa.String(length=100), nullable=True),
        sa.Column("model_name", sa.String(length=200), nullable=True),
        sa.Column("system_prompt", sa.Text(), nullable=True),
        sa.Column("runtime_config", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_agentscope_agent_configs_agent_id_agents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "agent_id",
            name=op.f("pk_agentscope_agent_configs"),
        ),
    )
    op.execute(
        """
        INSERT INTO agentscope_agent_configs (
            agent_id,
            model_provider,
            model_name,
            system_prompt,
            runtime_config,
            created_at,
            updated_at
        )
        SELECT
            id,
            model_provider,
            model_name,
            system_prompt,
            config,
            created_at,
            updated_at
        FROM agents
        """
    )

    op.create_table(
        "external_agent_configs",
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("protocol", sa.String(length=32), nullable=False),
        sa.Column("endpoint", sa.String(length=1000), nullable=True),
        sa.Column("agent_card_url", sa.String(length=1000), nullable=True),
        sa.Column("auth_type", sa.String(length=64), nullable=True),
        sa.Column("auth_ref", sa.String(length=255), nullable=True),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("runtime_config", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_external_agent_configs_agent_id_agents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "agent_id",
            name=op.f("pk_external_agent_configs"),
        ),
    )
    op.create_index(
        "ix_external_agent_configs_protocol",
        "external_agent_configs",
        ["protocol"],
        unique=False,
    )

    op.drop_constraint(
        "fk_agent_mcp_servers_agent_id_agent_configs",
        "agent_mcp_servers",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "fk_agent_mcp_servers_agent_id_agents",
        "agent_mcp_servers",
        "agents",
        ["agent_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(
        "fk_agent_skills_agent_id_agent_configs",
        "agent_skills",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "fk_agent_skills_agent_id_agents",
        "agent_skills",
        "agents",
        ["agent_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_column("agents", "model_provider")
    op.drop_column("agents", "model_name")
    op.drop_column("agents", "system_prompt")
    op.drop_column("agents", "config")


def downgrade() -> None:
    op.add_column(
        "agents",
        sa.Column("model_provider", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "agents",
        sa.Column("model_name", sa.String(length=200), nullable=True),
    )
    op.add_column("agents", sa.Column("system_prompt", sa.Text(), nullable=True))
    op.add_column("agents", sa.Column("config", sa.JSON(), nullable=True))
    op.execute(
        """
        UPDATE agents AS a
        LEFT JOIN agentscope_agent_configs AS c ON c.agent_id = a.id
        SET a.model_provider = c.model_provider,
            a.model_name = c.model_name,
            a.system_prompt = c.system_prompt,
            a.config = COALESCE(c.runtime_config, JSON_OBJECT())
        """
    )
    op.alter_column("agents", "config", existing_type=sa.JSON(), nullable=False)

    # The pre-split schema cannot represent external runtime configuration.
    op.drop_index(
        "ix_external_agent_configs_protocol",
        table_name="external_agent_configs",
    )
    op.drop_table("external_agent_configs")
    op.drop_table("agentscope_agent_configs")

    op.drop_index("ix_agents_type", table_name="agents")
    op.drop_index("ix_agents_enabled", table_name="agents")
    op.drop_column("agents", "version")
    op.drop_column("agents", "metadata")
    op.drop_column("agents", "capabilities")
    op.drop_column("agents", "agent_type")
    op.drop_constraint("uq_agents_agent_key", "agents", type_="unique")
    op.rename_table("agents", "agent_configs")
    op.create_unique_constraint(
        "uq_agent_configs_agent_key",
        "agent_configs",
        ["agent_key"],
    )
    op.create_index(
        "ix_agent_configs_enabled",
        "agent_configs",
        ["is_enabled"],
        unique=False,
    )

    op.drop_constraint(
        "fk_agent_mcp_servers_agent_id_agents",
        "agent_mcp_servers",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "fk_agent_mcp_servers_agent_id_agent_configs",
        "agent_mcp_servers",
        "agent_configs",
        ["agent_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(
        "fk_agent_skills_agent_id_agents",
        "agent_skills",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "fk_agent_skills_agent_id_agent_configs",
        "agent_skills",
        "agent_configs",
        ["agent_id"],
        ["id"],
        ondelete="CASCADE",
    )
