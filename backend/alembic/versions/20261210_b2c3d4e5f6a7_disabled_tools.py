"""tools an administrator switched off

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-10 00:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: str | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "disabled_tools",
        sa.Column("tool_name", sa.String(length=64), nullable=False),
        sa.Column("disabled_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["disabled_by_id"],
            ["users.id"],
            name=op.f("fk_disabled_tools_disabled_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("tool_name", name=op.f("pk_disabled_tools")),
    )


def downgrade() -> None:
    op.drop_table("disabled_tools")
