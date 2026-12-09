"""allow the viewer role

Revision ID: a1b2c3d4e5f6
Revises: 2313c05dd538
Create Date: 2026-12-10 00:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "2313c05dd538"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# op.f(): the name is already final, so the metadata naming convention must not prefix it again.
CONSTRAINT = op.f("ck_users_user_role")


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, "users", type_="check")
    op.create_check_constraint(CONSTRAINT, "users", "role IN ('user', 'admin', 'viewer')")


def downgrade() -> None:
    op.execute("UPDATE users SET role = 'user' WHERE role = 'viewer'")
    op.drop_constraint(CONSTRAINT, "users", type_="check")
    op.create_check_constraint(CONSTRAINT, "users", "role IN ('user', 'admin')")
