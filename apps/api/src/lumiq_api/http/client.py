"""客户端地址：默认用直连地址，只有显式信任代理时才读转发头。保存前一律脱敏。"""

import hashlib

from fastapi import Request


def client_ip(request: Request, trust_proxy: bool) -> str:
    if trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


def hash_ip(ip: str, salt: str | None) -> str | None:
    """没有盐就不保存。返回 SHA-256 加盐后的前 16 位，无法还原出原始地址。"""
    if not salt:
        return None
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()[:16]
