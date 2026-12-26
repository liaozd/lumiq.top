"""站内 Agent 的接口。先过三类硬限制，再调用模型；触顶时返回固定文案。"""

import asyncio
import json
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from ..agent.graph import ESTIMATED_PROMPT_TOKENS, AgentResult, build_agent, run_agent
from ..agent.llm import build_model, model_ready
from ..budget import limiter
from ..http.client import client_ip, hash_ip
from ..settings import get_settings

router = APIRouter(prefix="/api/v1")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    lang: str = Field(default="zh", pattern="^(zh|en)$")


def _limited(message: str) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": message, "code": "budget_exhausted"})


async def _admit(request: Request, ip_hash: str | None) -> JSONResponse | None:
    """三类硬限制都在调用模型之前判断。任何一项不满足都返回 429。"""
    s = get_settings()
    if not model_ready() or not s.database_url or not s.ip_hash_salt:
        return JSONResponse(
            status_code=503, content={"detail": "问答暂未就绪。", "code": "not_ready"}
        )
    if not await limiter.check_and_consume(
        "agent_request", ip_hash or "anon", s.agent_requests_per_ip_per_day
    ):
        return _limited("你今天的提问次数已用完，明天再来。")
    if not await limiter.reserve_tokens(
        ESTIMATED_PROMPT_TOKENS + s.agent_max_output_tokens, s.agent_daily_token_budget
    ):
        return _limited("今天的问答额度已用完，明天自动恢复。")
    return None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/agent/chat")
async def chat(payload: ChatIn, request: Request):
    s = get_settings()
    ip_hash = hash_ip(client_ip(request, s.trust_proxy), s.ip_hash_salt)
    if denied := await _admit(request, ip_hash):
        return denied

    model = build_model()
    if model is None:
        return JSONResponse(
            status_code=503, content={"detail": "问答暂未就绪。", "code": "not_ready"}
        )

    queue: asyncio.Queue = asyncio.Queue()

    async def stage(name: str) -> None:
        await queue.put(_sse("status", {"stage": name}))

    graph = build_agent(request.app.state.store, model, on_stage=stage)

    async def run() -> None:
        started = time.monotonic()
        try:
            result: AgentResult = await run_agent(graph, payload.message, payload.lang)
            await queue.put(
                _sse(
                    "answer",
                    {
                        "text": result.text,
                        "refused": result.refused,
                        "citations": result.citations,
                    },
                )
            )
            used = result.prompt_tokens + result.completion_tokens
            # 预留的量多扣了就不再补，少了就补上差额
            reserved = ESTIMATED_PROMPT_TOKENS + s.agent_max_output_tokens
            if used > reserved:
                await limiter.add_tokens(used - reserved)
            await limiter.record_usage(
                limiter.KIND_AGENT,
                ip_hash,
                tokens=used,
                latency_ms=int((time.monotonic() - started) * 1000),
            )
        except Exception:
            await queue.put(_sse("error", {"detail": "问答出了点问题，请稍后再试。"}))
        finally:
            await queue.put(None)

    asyncio.create_task(run())

    async def stream():
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item
        yield _sse("done", {})

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
