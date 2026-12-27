"""联系留言：提交、防垃圾、站长查看。"""

from sqlalchemy import select, update

from ..budget.limiter import KIND_INQUIRY, check_and_consume, record_usage
from ..db import database_url, session_scope
from ..models import Inquiry

MAX_BODY = 5000


class InquiryError(Exception):
    def __init__(self, code: str, message: str, status: int):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def is_honeypot_filled(website: str | None) -> bool:
    """诱饵字段对人类隐藏。填了就是机器人。"""
    return bool((website or "").strip())


async def submit(name: str, email: str, body: str, client_ip: str | None, per_hour: int) -> None:
    if not database_url():
        raise InquiryError("not_ready", "留言功能暂未就绪，请直接发邮件。", 503)
    allowed = await check_and_consume("inquiry", client_ip or "anon", per_hour)
    if not allowed:
        raise InquiryError("rate_limited", "提交太频繁，请稍后再试。", 429)
    async with session_scope() as session:
        session.add(
            Inquiry(
                name=name.strip()[:200],
                email=email.strip()[:320],
                body=body.strip()[:MAX_BODY],
                client_ip=client_ip,
            )
        )
        await session.commit()
    await record_usage(KIND_INQUIRY, client_ip)


async def list_inquiries(status: str | None, limit: int) -> list[Inquiry]:
    async with session_scope() as session:
        stmt = select(Inquiry).order_by(Inquiry.created_at.desc(), Inquiry.id.desc()).limit(limit)
        if status:
            stmt = stmt.where(Inquiry.status == status)
        return list((await session.scalars(stmt)).all())


async def get_inquiry(inquiry_id: int) -> Inquiry | None:
    async with session_scope() as session:
        return await session.get(Inquiry, inquiry_id)


async def set_status(inquiry_id: int, status: str) -> bool:
    if status not in {"new", "read", "archived"}:
        raise ValueError(f"未知状态: {status}")
    async with session_scope() as session:
        result = await session.execute(
            update(Inquiry).where(Inquiry.id == inquiry_id).values(status=status)
        )
        await session.commit()
    return bool(getattr(result, "rowcount", 0))
