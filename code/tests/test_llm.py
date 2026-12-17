"""LLM wrapper: cache, usage, fallbacks, stop reasons, tool choice."""

from __future__ import annotations

from dataclasses import replace

import pytest
from pydantic import BaseModel

from agent.config import CODE_DIR, ModelPrice, Pricing, load_settings
from agent.io.trace import CallRecord, UsageLedger, cost_usd
from agent.llm.cache import ResponseCache
from agent.llm.client import (
    MAX_OUTPUT_TOKENS,
    TOOL_CHOICE_AUTO,
    CredentialsMissing,
    ImageInput,
    LLM,
    LLMCallError,
    RefusalError,
    TruncatedError,
    _SmokeReply,
    _client_default_headers,
    require_credentials,
)
from agent.llm.prompts import PROMPT_DIR, PROMPT_FILES, load_prompt, prompt_manifest, prompt_version

from .llm_fakes import (
    FakeClient, ParsedMessage, auth_error, beta_message, connection_error, rate_limit_error, status_error,
)

# These tests drive the Anthropic SDK path; the committed default is Gemini.
ANTHROPIC_SETTINGS = CODE_DIR / "settings.anthropic.toml"


class Out(BaseModel):
    ok: bool


def _llm(tmp_path, items, *, settings=None, use_cache=True):
    settings = settings or load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    cache = ResponseCache(tmp_path / "cache") if use_cache else None
    ledger = UsageLedger(tmp_path / "usage.jsonl")
    client = FakeClient(items)
    llm = LLM(
        settings, client=client, cache=cache, ledger=ledger,
        traces_dir=tmp_path / "traces", run_id="run-1", use_cache=use_cache,
    )
    return llm, client.beta.messages, ledger


def _parsed(obj=None, **kwargs):
    obj = Out(ok=True) if obj is None else obj
    return ParsedMessage(beta_message(**kwargs), obj)


async def test_usage_is_recorded_and_the_repeat_is_a_cache_hit(tmp_path) -> None:
    llm, messages, ledger = _llm(tmp_path, [_parsed()])
    obj, first = await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, case_id="alpha")
    assert obj == Out(ok=True)
    assert first.cache_hit is False
    assert (first.input_tokens, first.output_tokens) == (20, 10)
    assert first.cache_creation_input_tokens == 3
    assert first.cache_read_input_tokens == 4
    assert first.batch is False
    assert first.run_id == "run-1"
    assert first.role == "understand"
    assert first.case_id == "alpha"

    again, second = await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, case_id="alpha")
    assert again == Out(ok=True)
    assert second.cache_hit is True
    assert second.prompt_hash == first.prompt_hash
    assert len(messages.calls) == 1

    rows = ledger.read()
    assert [row.cache_hit for row in rows] == [False, True]
    for row in rows:
        for name in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
            assert isinstance(getattr(row, name), int)
    assert cost_usd(second, llm.settings.pricing, cache_ttl=llm.settings.llm.cache_ttl) == 0.0
    assert cost_usd(first, llm.settings.pricing, cache_ttl="5m") > 0
    trace = (tmp_path / "traces" / "alpha.json").read_text(encoding="utf-8")
    assert trace.count('"prompt_hash"') == 2
    assert "\r" not in trace


async def test_smoke_second_call_is_a_cache_hit(tmp_path) -> None:
    llm, messages, ledger = _llm(tmp_path, [ParsedMessage(beta_message('{"ok": true}'), _SmokeReply(ok=True))])
    first, second = await llm.smoke()
    assert first.cache_hit is False and second.cache_hit is True
    assert len(messages.calls) == 1
    assert {row.stop_reason for row in ledger.read()} == {"end_turn"}


async def test_ttl_change_does_not_bust_the_response_cache(tmp_path) -> None:
    settings = load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    llm, _, _ = _llm(tmp_path, [_parsed()])
    await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out)
    other = replace(settings, llm=replace(settings.llm, cache_ttl="1h"))
    again, messages, _ = _llm(tmp_path, [], settings=other)
    # Same cache directory as the first client.
    again.cache = llm.cache
    _, record = await again.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out)
    assert record.cache_hit is True
    assert messages.calls == []


async def test_max_tokens_retries_once_then_caches_the_success(tmp_path) -> None:
    llm, messages, ledger = _llm(tmp_path, [
        beta_message("partial", stop="max_tokens"),
        _parsed(),
    ])
    obj, record = await llm.parse(
        "understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, max_tokens=100, case_id="alpha",
    )
    assert obj.ok is True
    assert record.stop_reason == "end_turn"
    assert [call[1]["max_tokens"] for call in messages.calls] == [100, 200]
    _, hit = await llm.parse(
        "understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, max_tokens=100, case_id="alpha",
    )
    assert hit.cache_hit is True
    assert len(messages.calls) == 2
    assert [row.stop_reason for row in ledger.read()] == ["max_tokens", "end_turn", "end_turn"]


async def test_max_tokens_twice_is_truncated_and_not_cached(tmp_path) -> None:
    llm, messages, _ = _llm(tmp_path, [
        beta_message("a", stop="max_tokens"),
        beta_message("b", stop="max_tokens"),
    ])
    with pytest.raises(TruncatedError) as caught:
        await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, max_tokens=100)
    assert caught.value.record.stop_reason == "max_tokens"
    assert len(messages.calls) == 2
    prepared = llm.prepare("understand", "Extract.", [{"role": "user", "content": "Set ok."}], output_model=Out, max_tokens=100)
    assert llm.peek(prepared, Out) is False


async def test_max_tokens_at_the_ceiling_is_not_retried(tmp_path) -> None:
    llm, messages, _ = _llm(tmp_path, [beta_message("a", stop="max_tokens")])
    with pytest.raises(TruncatedError):
        await llm.step(
            "agent", "Decide.", [{"role": "user", "content": "Campaign."}],
            [{"name": "submit_plan"}], max_tokens=MAX_OUTPUT_TOKENS,
        )
    assert len(messages.calls) == 1


async def test_refusal_is_not_returned_or_cached(tmp_path) -> None:
    token = "secret-token-value"
    refused = beta_message("no", stop="refusal", stop_details={
        "type": "refusal",
        "category": "general_harms",
        "explanation": "policy",
        "fallback_credit_token": token,
    })
    llm, messages, ledger = _llm(tmp_path, [ParsedMessage(refused, None), ParsedMessage(refused, None)])
    with pytest.raises(RefusalError) as caught:
        await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, case_id="alpha")
    assert caught.value.detail == "general_harms: policy"
    assert token not in str(caught.value)
    assert token not in (tmp_path / "traces" / "alpha.json").read_text(encoding="utf-8")
    assert token not in (tmp_path / "usage.jsonl").read_text(encoding="utf-8")
    with pytest.raises(RefusalError):
        await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, case_id="alpha")
    assert len(messages.calls) == 2
    assert all(row.cache_hit is False and row.stop_reason == "refusal" for row in ledger.read())


async def test_tool_choice_is_always_auto_and_sampling_is_absent(tmp_path) -> None:
    settings = load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    llm, messages, _ = _llm(tmp_path, [beta_message(text=None, tool="check_plan")])
    message, _ = await llm.step(
        "agent", "Decide.",
        [{"role": "user", "content": "Campaign block."}, {"role": "user", "content": "Case block."}],
        [{"name": "check_plan", "input_schema": {"type": "object"}}],
        case_id="alpha",
    )
    assert message.content[0].name == "check_plan"
    kind, kwargs = messages.calls[0]
    assert kind == "stream"
    assert kwargs["tool_choice"] == TOOL_CHOICE_AUTO
    assert kwargs["tool_choice"]["type"] == "auto"
    for banned in ("temperature", "top_p", "top_k"):
        assert banned not in kwargs
    assert kwargs["thinking"] == {"type": "adaptive"}
    assert kwargs["fallbacks"] == settings.llm.fallbacks
    assert kwargs["betas"] == [settings.llm.fallback_beta]
    assert kwargs["output_config"] == {"effort": settings.role("agent").effort}
    assert kwargs["model"] == settings.role("agent").model
    assert "output_format" not in kwargs
    system = kwargs["system"][0]
    assert system["cache_control"] == {"type": "ephemeral", "ttl": settings.llm.cache_ttl}
    assert kwargs["messages"][0]["content"][-1]["cache_control"]["ttl"] == settings.llm.cache_ttl
    assert "cache_control" not in kwargs["messages"][1]["content"][-1]

    cached, hit = await llm.step(
        "agent", "Decide.",
        [{"role": "user", "content": "Campaign block."}, {"role": "user", "content": "Case block."}],
        [{"name": "check_plan", "input_schema": {"type": "object"}}],
    )
    assert hit.cache_hit is True
    assert cached.content[0].name == "check_plan"
    assert len(messages.calls) == 1


async def test_parse_sends_the_schema_and_no_tool_choice(tmp_path) -> None:
    settings = load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    llm, messages, _ = _llm(tmp_path, [_parsed()])
    image = ImageInput(data=b"\x89PNGbytes", media_type="image/png")
    await llm.parse(
        "inspect_media", "Look.", [{"role": "user", "content": "What is shown?"}], Out, images=[image],
    )
    kind, kwargs = messages.calls[0]
    assert kind == "parse"
    assert "tool_choice" not in kwargs
    assert "tools" not in kwargs
    assert kwargs["output_format"] is Out
    assert kwargs["max_tokens"] == settings.role("inspect_media").max_tokens
    blocks = kwargs["messages"][0]["content"]
    assert blocks[-1]["type"] == "image"
    assert blocks[-1]["source"]["media_type"] == "image/png"
    assert blocks[-1]["source"]["data"]


async def test_images_are_part_of_the_cache_key(tmp_path) -> None:
    one = ImageInput(data=b"one", media_type="image/png")
    two = ImageInput(data=b"two", media_type="image/png")
    llm, messages, _ = _llm(tmp_path, [_parsed(), _parsed()])
    _, first = await llm.parse("inspect_media", "Look.", [{"role": "user", "content": "What?"}], Out, images=[one])
    _, second = await llm.parse("inspect_media", "Look.", [{"role": "user", "content": "What?"}], Out, images=[two])
    assert first.prompt_hash != second.prompt_hash
    assert len(messages.calls) == 2
    _, hit = await llm.parse("inspect_media", "Look.", [{"role": "user", "content": "What?"}], Out, images=[one])
    assert hit.cache_hit is True


def test_campaign_index_must_exist(tmp_path) -> None:
    llm, messages, _ = _llm(tmp_path, [])
    with pytest.raises(ValueError, match="campaign block"):
        llm.prepare("agent", "Decide.", [{"role": "user", "content": "Only one."}], campaign_index=1)
    assert messages.calls == []


@pytest.mark.parametrize("error, kind", [
    (rate_limit_error(), "rate_limit"),
    (status_error(), "status"),
    (connection_error(), "connection"),
])
async def test_sdk_errors_keep_their_type(tmp_path, error, kind) -> None:
    llm, messages, ledger = _llm(tmp_path, [error])
    with pytest.raises(LLMCallError) as caught:
        await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out)
    assert caught.value.kind == kind
    assert isinstance(caught.value.__cause__, type(error))
    assert len(messages.calls) == 1
    assert ledger.read() == []


async def test_rejected_credentials_fail_before_a_record(tmp_path) -> None:
    llm, _, ledger = _llm(tmp_path, [auth_error()])
    with pytest.raises(CredentialsMissing, match="ant auth login"):
        await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out)
    assert ledger.read() == []


def test_workspace_header_prefers_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("ANTHROPIC_WORKSPACE_ID", "wrkspc_from_env")
    monkeypatch.setattr("agent.llm.client._profile_workspace_id", lambda: "wrkspc_from_profile")
    assert _client_default_headers() == {"anthropic-workspace-id": "wrkspc_from_env"}


def test_workspace_header_uses_the_login_profile(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_WORKSPACE_ID", raising=False)
    monkeypatch.setattr("agent.llm.client._profile_workspace_id", lambda: "wrkspc_from_profile")
    assert _client_default_headers() == {"anthropic-workspace-id": "wrkspc_from_profile"}


def test_workspace_header_is_absent_when_unset(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_WORKSPACE_ID", raising=False)
    monkeypatch.setattr("agent.llm.client._profile_workspace_id", lambda: None)
    assert _client_default_headers() is None


def test_missing_credentials_name_the_fix(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_PROFILE", raising=False)
    monkeypatch.setattr("agent.llm.client.load_dotenv", lambda: None)
    monkeypatch.setattr("agent.llm.client.default_credentials", lambda **kwargs: None)
    with pytest.raises(CredentialsMissing, match="ANTHROPIC_API_KEY"):
        require_credentials()


def test_building_a_real_client_checks_credentials(monkeypatch) -> None:
    monkeypatch.setattr(
        "agent.llm.client.require_credentials",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(CredentialsMissing("missing")),
    )
    with pytest.raises(CredentialsMissing):
        LLM(load_settings(local_file=ANTHROPIC_SETTINGS, environ={}))


async def test_bad_case_id_is_rejected(tmp_path) -> None:
    llm, messages, ledger = _llm(tmp_path, [_parsed()])
    with pytest.raises(ValueError, match="case_id"):
        await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, case_id="../x")
    assert messages.calls == []
    assert ledger.read() == []


def test_cost_formula() -> None:
    pricing = Pricing(
        checked_on="t", source="t",
        cache_write_5m_multiplier=1.25, cache_write_1h_multiplier=2.0, batch_discount=0.5,
        models={"m": ModelPrice(input=4.0, output=20.0, cache_read=0.2)},
    )
    record = CallRecord(
        role="understand", model="m", case_id=None,
        input_tokens=1_000, output_tokens=1_000,
        cache_creation_input_tokens=1_000, cache_read_input_tokens=1_000,
        batch=False, cache_hit=False, latency_ms=1, stop_reason="end_turn", prompt_hash="ab",
    )
    # 1000/1e6 * (4 + 4*1.25 + 0.2 + 20) = 0.0292
    assert cost_usd(record, pricing, cache_ttl="5m") == pytest.approx(0.0292)
    assert cost_usd(replace(record, batch=True), pricing, cache_ttl="5m") == pytest.approx(0.0146)
    assert cost_usd(replace(record, cache_hit=True), pricing, cache_ttl="5m") == 0.0
    assert cost_usd(record, pricing, cache_ttl="1h") == pytest.approx(0.0322)


def test_prompt_files_share_one_version() -> None:
    version = prompt_version()
    assert version == "2"  # frozen for the held-out run and the full run (evals.md section 15)
    manifest = prompt_manifest()
    assert manifest["version"] == version
    assert manifest["prompts"] == list(PROMPT_FILES)
    for name in PROMPT_FILES:
        body = load_prompt(name)
        assert body
        assert not body.startswith("version:")
        text = (PROMPT_DIR / name).read_text(encoding="utf-8")
        assert "\r" not in text
        assert text.startswith(f"version: {version}\n")
