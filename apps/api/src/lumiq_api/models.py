"""数据库里只放两类东西：能从已发布索引重建的派生数据，和 git 放不了的状态。没有任何内容正文。"""

from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Integer, String, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# SQLite 只有 INTEGER PRIMARY KEY 会自增；PostgreSQL 上仍是 bigint
AutoPk = BigInteger().with_variant(Integer, "sqlite")
# now() 是 PostgreSQL 专有的，CURRENT_TIMESTAMP 两种库都认
Now = text("CURRENT_TIMESTAMP")


class Base(DeclarativeBase):
    pass


class UsageEvent(Base):
    """一次调用的事件。只记次数、token、耗时和客户端地址，不含任何提问或回答的文本。"""

    __tablename__ = "usage_events"

    id: Mapped[int] = mapped_column(AutoPk, primary_key=True, autoincrement=True)
    day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    client_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=Now
    )


class DailyCounter(Base):
    """按天计数的限流与预算。key 形如 agent_requests:<hash> 或 agent_tokens:global。"""

    __tablename__ = "daily_counters"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)


class Inquiry(Base):
    """联系表单的留言。不出现在任何公开页面上。"""

    __tablename__ = "inquiries"

    id: Mapped[int] = mapped_column(AutoPk, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    body: Mapped[str] = mapped_column(String, nullable=False)
    client_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="new")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=Now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=Now, onupdate=Now
    )
