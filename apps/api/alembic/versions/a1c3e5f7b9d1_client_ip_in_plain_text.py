"""client ip in plain text

Revision ID: a1c3e5f7b9d1
Revises: 89486d99135a
Create Date: 2026-12-27

访客地址不再加盐哈希，直接明文保存：列名从 ip_hash 改为 client_ip，长度放到能装下 IPv6。
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1c3e5f7b9d1"
down_revision: str | None = "89486d99135a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("usage_events", "inquiries")


def upgrade() -> None:
    for table in TABLES:
        # batch 模式：SQLite 不支持直接改列，会复制表；PostgreSQL 上就是普通的 ALTER
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "ip_hash",
                new_column_name="client_ip",
                existing_type=sa.String(length=32),
                type_=sa.String(length=45),
                existing_nullable=True,
            )


def downgrade() -> None:
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "client_ip",
                new_column_name="ip_hash",
                existing_type=sa.String(length=45),
                type_=sa.String(length=32),
                existing_nullable=True,
            )
