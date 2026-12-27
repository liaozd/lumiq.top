import pytest

from lumiq_api.settings import Settings, SettingsError


def test_defaults_are_safe():
    s = Settings(_env_file=None)
    assert s.enable_agent is False and s.enable_mcp is False and s.trust_proxy is False
    assert s.agent_requests_per_ip_per_day == 20 and s.agent_daily_token_budget == 1_000_000
    assert s.startup_problems() == []


def test_enabling_agent_requires_its_variables():
    s = Settings(_env_file=None, enable_agent=True)
    assert set(s.startup_problems()) == {"DATABASE_URL", "LLM_API_KEY", "LLM_MODEL"}


def test_missing_variable_is_named():
    s = Settings(_env_file=None, enable_mcp=True)
    with pytest.raises(SettingsError, match="DATABASE_URL"):
        s.assert_startup()


def test_env_names_match_example():
    from pathlib import Path

    # 示例文件在仓库根目录，和 compose 读的 .env 放在一起
    example = Path(__file__).resolve().parents[3] / ".env.example"
    names = {
        line.split("=", 1)[0]
        for line in example.read_text().splitlines()
        if line and not line.startswith("#")
    }
    fields = {f.upper() for f in Settings.model_fields}
    assert names <= fields, names - fields


def test_trust_proxy_reads_env():
    assert Settings(_env_file=None, TRUST_PROXY="true").trust_proxy is True


def test_separated_worker_is_the_default():
    """生产是 web 和定时任务分开部署：嵌入模式默认关，刷新间隔默认 6 小时。"""
    s = Settings(_env_file=None)
    assert s.embedded_worker is False and s.web_workers == 1
    assert s.content_refresh_seconds == 6 * 3600
    assert s.conflicts() == []


def test_embedded_worker_cannot_run_in_multiple_web_processes():
    s = Settings(_env_file=None, EMBEDDED_WORKER="true", WEB_WORKERS="2")
    with pytest.raises(SettingsError, match="WEB_WORKERS"):
        s.assert_startup()
    ok = Settings(_env_file=None, EMBEDDED_WORKER="true", WEB_WORKERS="1")
    assert ok.conflicts() == []
