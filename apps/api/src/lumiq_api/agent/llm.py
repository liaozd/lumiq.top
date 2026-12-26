"""模型的接入点。生产用 OpenAI 兼容接口（DashScope、通义等都可以），测试注入脚本化的模型。"""

from pydantic import SecretStr

from ..agent.graph import ChatModel, ModelResult
from ..settings import get_settings


class OpenAICompatibleModel:
    """通过 langchain-openai 调用 OpenAI 兼容接口。"""

    def __init__(self, api_key: str, model: str, base_url: str | None, max_output_tokens: int):
        from langchain_openai import ChatOpenAI

        self._client = ChatOpenAI(
            api_key=SecretStr(api_key),
            model=model,
            base_url=base_url,
            # 每次回答的输出上限，是三类硬限制之一
            max_completion_tokens=max_output_tokens,
            timeout=60,
        )
        self.model_name = model

    async def complete(self, system: str, user: str) -> ModelResult:
        from langchain_core.messages import HumanMessage, SystemMessage

        response = await self._client.ainvoke(
            [SystemMessage(content=system), HumanMessage(content=user)]
        )
        usage = (
            response.response_metadata.get("token_usage", {}) if response.response_metadata else {}
        )
        content = response.content if isinstance(response.content, str) else str(response.content)
        return ModelResult(
            text=content,
            prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
            completion_tokens=int(usage.get("completion_tokens", 0) or 0),
        )


def model_ready() -> bool:
    s = get_settings()
    return bool(s.llm_api_key and s.llm_model)


def build_model() -> ChatModel | None:
    s = get_settings()
    if not model_ready():
        return None
    return OpenAICompatibleModel(
        api_key=s.llm_api_key or "",
        model=s.llm_model or "",
        base_url=s.llm_base_url,
        max_output_tokens=s.agent_max_output_tokens,
    )
