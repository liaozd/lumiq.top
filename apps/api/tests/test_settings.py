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
