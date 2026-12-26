"""Alembic 环境。连接串来自 DATABASE_URL，不从 alembic.ini 读。"""

from sqlalchemy import pool

from alembic import context
from lumiq_api.db import database_url
from lumiq_api.models import Base

config = context.config
url = database_url()
if url is None:
    raise RuntimeError("需要 DATABASE_URL 才能执行迁移")

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    import asyncio

    from sqlalchemy.ext.asyncio import async_engine_from_config

    async def run() -> None:
        connectable = async_engine_from_config(
            {**config.get_section(config.config_ini_section, {}), "sqlalchemy.url": url},
            prefix="sqlalchemy.",
            poolclass=pool.NullPool,
        )
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
        await connectable.dispose()

    asyncio.run(run())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
