"""add mcp secret references

Revision ID: 63a6dbc898e6
Revises: 435630d84503
Create Date: 2026-11-29 01:56:51.324763

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '63a6dbc898e6'
down_revision: Union[str, None] = '435630d84503'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "mcp_server_configs",
        sa.Column("secret_environment", sa.JSON(), nullable=True),
    )
    op.add_column(
        "mcp_server_configs",
        sa.Column("secret_headers", sa.JSON(), nullable=True),
    )
    op.execute(
        """
        UPDATE mcp_server_configs
        SET secret_environment = JSON_OBJECT(),
            secret_headers = JSON_OBJECT()
        """
    )
    op.alter_column(
        "mcp_server_configs",
        "secret_environment",
        existing_type=sa.JSON(),
        nullable=False,
    )
    op.alter_column(
        "mcp_server_configs",
        "secret_headers",
        existing_type=sa.JSON(),
        nullable=False,
    )


def downgrade() -> None:
    op.drop_column('mcp_server_configs', 'secret_headers')
    op.drop_column('mcp_server_configs', 'secret_environment')
