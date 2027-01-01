"""drop inquiries table

Revision ID: b7e2c4d19a03
Revises: a1c3e5f7b9d1
Create Date: 2027-01-01

站点收敛后移除联系页与留言系统。执行本迁移前请先导出尚未处理的留言。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7e2c4d19a03"
down_revision: str | None = "a1c3e5f7b9d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

Now = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    op.drop_table("inquiries")


def downgrade() -> None:
    op.create_table(
        "inquiries",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("client_ip", sa.String(length=45), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="new"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=Now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=Now),
    )
