"""Groq and Gemini calls share parse, the response cache, and the free-tier cap."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
from pydantic import BaseModel

from agent.config import load_settings
from agent.io.trace import UsageLedger
from agent.llm.cache import ResponseCache
from agent.llm.client import ImageInput, LLM, LLMCallError, LLMError
from agent.llm.remote import _from_gemini, _from_groq, _gemini_body, _groq_body


class Out(BaseModel):
    ok: bool


def _free_settings():
    # The committed default is the free Gemini profile.
    return load_settings(local_file=None, environ={})


class _Body:
    def __init__(self, payload: dict) -> None:
        self.payload = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self.payload

    def __enter__(self) -> _Body:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def test_groq_tool_call_becomes_tool_use() -> None:
    message = _from_groq(
        {
            "model": "qwen/qwen3.8-27b",
            "choices": [{
                "finish_reason": "tool_calls",
                "message": {
                    "content": None,
                    "tool_calls": [{
                        "id": "call_1",
                        "function": {"name": "check_plan", "arguments": "{\"value\": 1}"},
                    }],
                },
            }],
            "usage": {"prompt_tokens": 8, "completion_tokens": 3},
        },
        "qwen/qwen3.8-27b",
    )
    assert message["stop_reason"] == "tool_use"
    assert message["content"][0]["name"] == "check_plan"
    assert message["content"][0]["input"] == {"value": 1}
    assert message["usage"]["input_tokens"] == 8


def test_gemini_safety_block_is_a_refusal() -> None:
    message = _from_gemini({"promptFeedback": {"blockReason": "SAFETY"}}, "gemini-3.5-flash-lite")
    assert message["stop_reason"] == "refusal"
    assert message["stop_details"]["category"] == "SAFETY"


def test_groq_schema_request_has_no_sampling_parameters() -> None:
    body = _groq_body(
        "openai/gpt-oss-20b", 128, "low",
        [{"type": "text", "text": "Reply JSON."}],
        [{"role": "user", "content": [{"type": "text", "text": "Set ok."}]}],
        None, {"type": "object"}, "Out",
    )
    assert body["reasoning_effort"] == "low"
    assert "temperature" not in body
    assert body["response_format"]["type"] == "json_schema"
    assert body["messages"][0]["role"] == "system"


async def test_gemini_parse_is_cached_and_the_repeat_does_not_call_again(monkeypatch, tmp_path) -> None:
    calls: list[object] = []

    def fake_open(request, timeout):
        calls.append(request)
        return _Body({
            "candidates": [{
                "finishReason": "STOP",
                "content": {"parts": [{"text": "{\"ok\": true}"}]},
            }],
            "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 2},
        })

    monkeypatch.setattr("agent.llm.remote._OPEN", fake_open)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    settings = _free_settings()
    llm = LLM(
        settings, cache=ResponseCache(tmp_path / "cache"),
        ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path / "traces", run_id="free",
    )
    first_obj, first = await llm.parse("understand", "Reply JSON.", [{"role": "user", "content": "Set ok."}], Out, case_id="smoke", max_tokens=128)
    second_obj, second = await llm.parse("understand", "Reply JSON.", [{"role": "user", "content": "Set ok."}], Out, case_id="smoke", max_tokens=128)
    assert first_obj.ok is True and second_obj.ok is True
    assert first.cache_hit is False and second.cache_hit is True
    assert first.input_tokens == 11 and first.output_tokens == 2
    assert len(calls) == 1
    headers = {name.lower(): value for name, value in calls[0].header_items()}
    assert headers["x-goog-api-key"] == "test-key"
    # Groq's edge returns 403 (error 1010) for urllib's default agent.
    assert not headers["user-agent"].startswith("Python-urllib")


async def test_groq_rejects_a_fourth_image_before_the_request(monkeypatch, tmp_path) -> None:
    def fail_open(*args, **kwargs):
        raise AssertionError("the request should not be sent")

    monkeypatch.setattr("agent.llm.remote._OPEN", fail_open)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    settings = _free_settings()
    role = settings.role("understand")
    settings = replace(
        settings,
        llm=replace(settings.llm, provider="groq"),
        roles={**settings.roles, "understand": replace(role, model="qwen/qwen3.8-27b")},
    )
    llm = LLM(settings, cache=None, ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path, use_cache=False)
    images = tuple(ImageInput(data=b"\x89PNG") for _ in range(4))
    with pytest.raises(LLMError, match="at most 3"):
        await llm.parse(
            "understand", "Look.", [{"role": "user", "content": "What is this?"}], Out,
            images=images, max_tokens=64,
        )


async def test_a_prompt_over_the_groq_minute_is_refused(monkeypatch, tmp_path) -> None:
    def fail_open(*args, **kwargs):
        raise AssertionError("the request should not be sent")

    monkeypatch.setattr("agent.llm.remote._OPEN", fail_open)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    settings = _free_settings()
    role = settings.role("understand")
    settings = replace(
        settings,
        llm=replace(settings.llm, provider="groq"),
        roles={**settings.roles, "understand": replace(role, model="openai/gpt-oss-20b")},
    )
    llm = LLM(settings, cache=None, ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path, use_cache=False)
    huge = "word " * 20_000
    with pytest.raises(LLMCallError, match="per-minute"):
        await llm.parse("understand", huge, [{"role": "user", "content": "ok"}], Out, max_tokens=64)


def test_groq_qwen_gets_no_low_medium_high_effort() -> None:
    body = _groq_body(
        "qwen/qwen3.8-27b", 128, "low",
        [{"type": "text", "text": "Reply JSON."}],
        [{"role": "user", "content": [{"type": "text", "text": "Set ok."}]}],
        None, {"type": "object"}, "Out",
    )
    assert "reasoning_effort" not in body


def test_gemini_uses_json_schema_fields() -> None:
    schema = {"type": "object", "additionalProperties": False, "$defs": {}}
    body = _gemini_body(64, [{"type": "text", "text": "s"}], [{"role": "user", "content": [{"type": "text", "text": "u"}]}], None, schema)
    assert body["generationConfig"]["responseJsonSchema"] == schema
    assert "responseSchema" not in body["generationConfig"]
    tool = {"name": "check_plan", "description": "d", "input_schema": {"type": "object"}}
    body = _gemini_body(64, [], [{"role": "user", "content": [{"type": "text", "text": "u"}]}], [tool], None)
    declaration = body["tools"][0]["functionDeclarations"][0]
    assert declaration["parametersJsonSchema"] == {"type": "object"}


def test_gemini_thought_signature_is_echoed_on_the_next_turn() -> None:
    reply = _from_gemini({
        "candidates": [{
            "finishReason": "STOP",
            "content": {"parts": [
                {"text": "summary", "thought": True},
                {"functionCall": {"name": "check_plan", "args": {"v": 1}}, "thoughtSignature": "SIG"},
            ]},
        }],
        "usageMetadata": {
            "promptTokenCount": 100, "cachedContentTokenCount": 40,
            "candidatesTokenCount": 5, "thoughtsTokenCount": 20,
        },
    }, "gemini-3.5-flash-lite")
    assert reply["stop_reason"] == "tool_use"
    assert [b["type"] for b in reply["content"]] == ["tool_use"]
    assert reply["usage"]["input_tokens"] == 60
    assert reply["usage"]["cache_read_input_tokens"] == 40
    assert reply["usage"]["output_tokens"] == 25
    # Round-trip through BetaMessage, as the cache and step callers do.
    from anthropic.types.beta import BetaMessage

    blocks = [b.model_dump(mode="json") for b in BetaMessage.model_validate(reply).content]
    call_id = blocks[0]["id"]
    body = _gemini_body(64, [], [
        {"role": "user", "content": [{"type": "text", "text": "plan"}]},
        {"role": "assistant", "content": blocks},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call_id, "content": "ok"}]},
    ], None, None)
    model_turn = body["contents"][1]
    assert model_turn["role"] == "model"
    assert model_turn["parts"][0]["thoughtSignature"] == "SIG"
    assert body["contents"][2]["parts"][0]["functionResponse"]["name"] == "check_plan"


async def test_groq_output_cap_is_trimmed_to_the_minute_and_reserved(monkeypatch, tmp_path) -> None:
    sent: list[dict] = []

    def fake_open(request, timeout):
        sent.append(json.loads(request.data))
        return _Body({
            "model": "openai/gpt-oss-20b",
            "choices": [{"finish_reason": "stop", "message": {"content": "{\"ok\": true}"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3},
        })

    monkeypatch.setattr("agent.llm.remote._OPEN", fake_open)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    settings = _free_settings()
    role = settings.role("understand")
    settings = replace(
        settings,
        llm=replace(settings.llm, provider="groq"),
        roles={**settings.roles, "understand": replace(role, model="openai/gpt-oss-20b")},
    )
    llm = LLM(settings, cache=None, ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path, use_cache=False)
    obj, _ = await llm.parse("understand", "Reply JSON.", [{"role": "user", "content": "ok"}], Out, max_tokens=16_000)
    assert obj.ok is True
    assert sent[0]["max_tokens"] < 8_000
    pace = llm._paces["openai/gpt-oss-20b"]
    assert sum(n for _, n in pace._calls) <= 8_000
    assert sum(n for _, n in pace._calls) > sent[0]["max_tokens"]


async def test_groq_prompt_that_leaves_no_output_room_is_refused(monkeypatch, tmp_path) -> None:
    def fail_open(*args, **kwargs):
        raise AssertionError("the request should not be sent")

    monkeypatch.setattr("agent.llm.remote._OPEN", fail_open)
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    settings = _free_settings()
    role = settings.role("understand")
    settings = replace(
        settings,
        llm=replace(settings.llm, provider="groq"),
        roles={**settings.roles, "understand": replace(role, model="openai/gpt-oss-20b")},
    )
    llm = LLM(settings, cache=None, ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path, use_cache=False)
    nearly_full = "abcd" * 7_900  # about 7_900 tokens by the client estimate
    with pytest.raises(LLMCallError, match="per-minute"):
        await llm.parse("understand", nearly_full, [{"role": "user", "content": "ok"}], Out, max_tokens=64)


async def test_every_turn_of_a_case_goes_to_its_one_model(monkeypatch, tmp_path) -> None:
    models: list[str] = []

    def fake_open(request, timeout):
        models.append(request.full_url.split("/models/")[1].split(":")[0])
        return _Body({
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "done"}]}}],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 1},
        })

    monkeypatch.setattr("agent.llm.remote._OPEN", fake_open)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    settings = _free_settings()
    agent = settings.role("agent")
    by_model: dict[str, str] = {}
    for n in range(40):
        by_model.setdefault(agent.model_for(f"case_{n}"), f"case_{n}")
    assert set(by_model) == {"gemini-3.5-flash-lite", "gemini-3.1-flash-lite"}
    llm = LLM(settings, cache=None, ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path, use_cache=False)
    tool = {"name": "check_plan", "description": "d", "input_schema": {"type": "object"}}
    for model, case_id in by_model.items():
        models.clear()
        history = [{"role": "user", "content": "plan"}]
        for turn in range(3):
            _, record = await llm.step("agent", "Plan.", history, [tool], case_id=case_id, max_tokens=64)
            assert record.model == model
            history = [*history, {"role": "assistant", "content": f"turn {turn}"}, {"role": "user", "content": "go on"}]
        assert models == [model, model, model]


def test_the_token_estimate_counts_an_image_flat_not_its_base64_bytes(monkeypatch) -> None:
    from agent.llm.client import ImageInput, _estimate_tokens

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-used")  # no call is made; a clean checkout has no .env
    settings = load_settings(environ={})
    llm = LLM(settings, cache=None, use_cache=False)
    big = ImageInput(data=b"\xff" * 400_000, media_type="image/jpeg")
    prepared = llm.prepare("inspect_media", "s", [{"role": "user", "content": "look"}], images=[big, big])
    assert 2 * 2048 <= _estimate_tokens(prepared) < 2 * 2048 + 200
