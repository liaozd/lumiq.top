"""全部配置都来自环境变量。仓库里只有 .env.example，不含任何真实值。"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class SettingsError(Exception):
    """配置不完整时抛出，message 里列出缺少的变量名。"""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # 已发布内容的来源。同目录下有静态产物时优先读本地文件，否则走 HTTP。
    # 索引是构建时固化在镜像里的，不换镜像就不会变：worker 启动时刷一次，之后每 6 小时兜底
    site_origin: str = "https://www.lumiq.top"
    content_refresh_seconds: int = 6 * 3600
    static_dir: str | None = None

    # 数据库。缺失时依赖数据库的功能一律"未就绪"，站点仍可访问
    database_url: str | None = None

    # 模型。只在 ENABLE_AGENT 打开时才要求齐全
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None

    # 向量检索是可选项：有密钥且数据库有 pgvector 才启用
    embedding_api_key: str | None = None
    embedding_base_url: str | None = None
    embedding_model: str | None = None

    # 只有确认服务在可信代理后面时才打开，否则按直连地址限流
    trust_proxy: bool = False

    # web 的 uvicorn 进程数。定时任务单独部署时可以大于 1；每个进程约 130 MB
    web_workers: int = 1
    # 定时任务跑在 web 进程里（本地单容器用）。生产是分开部署的，所以默认关。
    # 打开时 web 只能单进程，见 startup_problems
    embedded_worker: bool = False

    # 功能开关。默认关闭，上线时分步打开
    enable_agent: bool = False
    enable_mcp: bool = False

    # 三类硬限制的默认值
    agent_requests_per_ip_per_day: int = 20
    agent_daily_token_budget: int = 1_000_000
    agent_max_output_tokens: int = 1000
    inquiries_per_ip_per_hour: int = 5
    content_requests_per_ip_per_minute: int = 120
    mcp_requests_per_ip_per_minute: int = 60

    usage_retention_days: int = 30
    # MCP 自带 DNS 重绑定防护，会校验 Host 头。这里列出允许的 host[:port]，逗号分隔
    mcp_allowed_hosts: str = "www.lumiq.top,api.lumiq.top,127.0.0.1:*,localhost:*,[::1]:*"

    def startup_problems(self) -> list[str]:
        """启动前检查：按已打开的功能列出缺少的变量名。"""
        missing: list[str] = []
        if self.enable_agent:
            for name in ("database_url", "llm_api_key", "llm_model"):
                if not getattr(self, name):
                    missing.append(name.upper())
        if self.enable_mcp and not self.database_url:
            missing.append("DATABASE_URL")
        return missing

    def conflicts(self) -> list[str]:
        """配置之间互相矛盾的地方。和缺少变量一样，启动时就报出来。"""
        problems: list[str] = []
        if self.embedded_worker and self.web_workers > 1:
            problems.append(
                "EMBEDDED_WORKER 打开时 WEB_WORKERS 只能是 1，否则每个进程里都会跑一份定时任务"
            )
        return problems

    def assert_startup(self) -> None:
        missing = self.startup_problems()
        if missing:
            raise SettingsError(f"缺少必需的环境变量：{', '.join(sorted(set(missing)))}")
        conflicts = self.conflicts()
        if conflicts:
            raise SettingsError("；".join(conflicts))


@lru_cache
def get_settings() -> Settings:
    return Settings()
