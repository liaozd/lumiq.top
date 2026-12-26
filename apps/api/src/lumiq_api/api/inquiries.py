"""联系表单的提交端点。留言只能从这里进来，没有任何读取端点。"""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field

from ..http.client import client_ip, hash_ip
from ..inquiries import service
from ..inquiries.service import InquiryError
from ..settings import get_settings

router = APIRouter(prefix="/api/v1")


class InquiryIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    body: str = Field(min_length=1, max_length=5000)
    # 诱饵字段：对人类隐藏，机器人往往会填
    website: str | None = None


@router.post("/inquiries", status_code=202)
async def create(payload: InquiryIn, request: Request) -> JSONResponse:
    s = get_settings()
    # 诱饵命中：返回和成功一样的表现，但什么都不保存
    if service.is_honeypot_filled(payload.website):
        return JSONResponse(status_code=202, content={"detail": "已收到"})
    try:
        await service.submit(
            payload.name,
            payload.email,
            payload.body,
            hash_ip(client_ip(request, s.trust_proxy), s.ip_hash_salt),
            s.inquiries_per_ip_per_hour,
        )
    except InquiryError as error:
        return JSONResponse(
            status_code=error.status, content={"detail": error.message, "code": error.code}
        )
    return JSONResponse(status_code=202, content={"detail": "已收到"})
