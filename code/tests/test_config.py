from __future__ import annotations

from pathlib import Path

import pytest

from agent.config import CODE_DIR, ROLES, ConfigError, load_settings


def test_defaults_load() -> None:
    s = load_settings(local_file=None, environ={})
    assert set(s.roles) == set(ROLES)
    assert s.llm.provider == "gemini"
    assert s.role("agent").model == "gemini-3.5-flash-lite"
    assert {s.role(r).model for r in ("understand", "ab_text", "judge")} == {"gemini-3.1-flash-lite"}
    assert s.role("inspect_media").model == "gemini-3.8-flash"
    assert s.agent.max_turns == 12
    assert s.agent.correction_rounds == 2
    assert s.run.concurrency == 1
    assert s.paths.dataset == (CODE_DIR.parent / "dataset").resolve()
    assert s.pricing.price("gemini-3.5-flash-lite").input == 0
    assert s.pricing.price("claude-opus-5-5").input == 4.0


def test_llm_provider_selects_groq_models() -> None:
    s = load_settings(local_file=None, environ={
        "LLM_PROVIDER": "groq",
        "GROQ_MODEL": "openai/gpt-oss-120b",
        "GROQ_VISION_MODEL": "qwen/qwen3.8-27b",
    })
    assert s.llm.provider == "groq"
    assert s.role("understand").model == "openai/gpt-oss-120b"
    assert s.role("agent").model == "openai/gpt-oss-120b"
    assert s.role("agent").case_models == (("openai/gpt-oss-120b", 1),)
    assert s.role("inspect_media").model == "qwen/qwen3.8-27b"
    assert "LLM_PROVIDER" in s.sources


def test_llm_provider_keeps_gemini_role_split() -> None:
    s = load_settings(local_file=None, environ={
        "LLM_PROVIDER": "gemini",
        "GEMINI_MODEL": "gemini-3.5-flash-lite",
        "GEMINI_VISION_MODEL": "gemini-3.8-flash",
    })
    assert s.llm.provider == "gemini"
    assert s.role("understand").model == "gemini-3.1-flash-lite"
    assert s.role("agent").model == "gemini-3.5-flash-lite"
    assert s.role("inspect_media").model == "gemini-3.8-flash"


def test_anthropic_profile_overlays_the_free_default() -> None:
    s = load_settings(local_file=CODE_DIR / "settings.anthropic.toml", environ={})
    assert s.llm.provider == "anthropic"
    assert {s.role(r).model for r in ROLES} == {"claude-opus-5-5"}
    assert s.role("agent").effort == "high"
    assert s.run.concurrency == 8


def test_settings_are_frozen() -> None:
    s = load_settings(local_file=None, environ={})
    with pytest.raises(AttributeError):
        s.agent.max_turns = 99  # type: ignore[misc]


def test_env_override_parses_toml_values() -> None:
    s = load_settings(local_file=None, environ={
        "CAA__run__concurrency": "3",
        "CAA__roles__agent__effort": "xhigh",
        "CAA__llm__response_cache": "false",
        "UNRELATED": "x",
    })
    assert s.run.concurrency == 3
    assert s.role("agent").effort == "xhigh"
    assert s.llm.response_cache is False
    assert "environment" in s.sources


def test_local_file_merges_over_defaults(tmp_path: Path) -> None:
    local = tmp_path / "settings.toml"
    local.write_text('[agent]\nmax_turns = 6\n', encoding="utf-8")
    s = load_settings(local_file=local, environ={})
    assert s.agent.max_turns == 6
    assert s.agent.correction_rounds == 2


@pytest.mark.parametrize("env, message", [
    ({"CAA__roles__agent__effort": "extreme"}, "effort"),
    ({"CAA__run__concurrency": "0"}, "concurrency"),
    ({"CAA__roles__judge__model": "unknown-model"}, "pricing"),
    ({"CAA__llm__cache_ttl": "10m"}, "cache_ttl"),
    ({"CAA__run": "1"}, "section"),
])
def test_invalid_settings_rejected(env: dict[str, str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        load_settings(local_file=None, environ=env)


def test_no_secret_fields() -> None:
    text = (CODE_DIR / "settings.example.toml").read_text(encoding="utf-8").lower()
    for word in ("api_key =", "sk-ant-", "token =", "password"):
        assert word not in text


def test_agent_loops_are_split_per_case_by_weight() -> None:
    import csv

    agent = load_settings(local_file=None, environ={}).role("agent")
    assert agent.case_models == (("gemini-3.5-flash-lite", 2), ("gemini-3.1-flash-lite", 1))
    assert agent.model_for(None) == "gemini-3.5-flash-lite"
    assert agent.model_for("case_36") == agent.model_for("case_36")
    with (CODE_DIR.parent / "dataset" / "marketing_requests.csv").open(encoding="utf-8") as fh:
        case_ids = [row["case_id"] for row in csv.DictReader(fh)]
    share = sum(agent.model_for(c) == "gemini-3.5-flash-lite" for c in case_ids) / len(case_ids)
    assert 0.6 < share < 0.73


def test_overlay_case_models_replace_the_default_table() -> None:
    agent = load_settings(local_file=CODE_DIR / "settings.anthropic.toml", environ={}).role("agent")
    assert agent.case_models == (("claude-opus-5-5", 1),)
    assert agent.model_for("case_36") == "claude-opus-5-5"


def test_stale_case_models_are_rejected(tmp_path: Path) -> None:
    local = tmp_path / "settings.toml"
    local.write_text('[roles.agent]\nmodel = "claude-opus-5-5"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="not in roles.agent.case_models"):
        load_settings(local_file=local, environ={})


@pytest.mark.parametrize("table, message", [
    ('{ "gemini-3.5-flash-lite" = 0 }', "positive whole number"),
    ('{ "gemini-3.5-flash-lite" = 1, "unknown-model" = 1 }', "pricing"),
    ("{}", "table of model = weight"),
])
def test_bad_case_models_rejected(tmp_path: Path, table: str, message: str) -> None:
    local = tmp_path / "settings.toml"
    local.write_text(f"[roles.agent]\ncase_models = {table}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        load_settings(local_file=local, environ={})
