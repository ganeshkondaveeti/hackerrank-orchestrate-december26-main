"""OpenAI as a provider: settings switch, request body, response parsing, credentials, judge.

All offline: the HTTP opener is replaced, so no request leaves the process.
"""

from __future__ import annotations

import json

import pytest
from pydantic import BaseModel

from agent.config import ConfigError, load_settings
from agent.io.trace import UsageLedger, cost_usd
from agent.llm.cache import ResponseCache
from agent.llm.client import LLM, CredentialsMissing, require_credentials
from agent.llm.remote import _from_openai, _openai_body

OPENAI_ENV = {"LLM_PROVIDER": "openai", "OPENAI_MODEL": "gpt-6.1-terra", "OPENAI_VISION_MODEL": "gpt-6.1-terra"}
SYSTEM = [{"type": "text", "text": "Reply JSON."}]
USER = [{"role": "user", "content": [{"type": "text", "text": "Set ok."}]}]


class Out(BaseModel):
    ok: bool


class _Body:
    def __init__(self, payload: dict) -> None:
        self.payload = json.dumps(payload).encode()

    def read(self) -> bytes:
        return self.payload

    def __enter__(self) -> _Body:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


# --- settings ---------------------------------------------------------------------------------

def test_llm_provider_openai_puts_every_role_on_the_openai_models() -> None:
    s = load_settings(local_file=None, environ=OPENAI_ENV)
    assert s.llm.provider == "openai"
    assert {s.role(r).model for r in ("understand", "agent", "ab_text", "judge", "inspect_media")} == {"gpt-6.1-terra"}
    assert s.role("agent").case_models == (("gpt-6.1-terra", 1),)  # the Gemini split does not carry over
    assert s.pricing.price("gpt-6.1-terra").input == 1.0 and s.pricing.price("gpt-6.1-terra").output == 5.0


def test_openai_without_a_model_is_an_error_not_a_gemini_model_sent_to_openai() -> None:
    with pytest.raises(ConfigError, match="OPENAI_MODEL"):
        load_settings(local_file=None, environ={"LLM_PROVIDER": "openai"})


def test_an_openai_model_without_a_price_row_is_refused() -> None:
    with pytest.raises(ConfigError, match="pricing"):
        load_settings(local_file=None, environ={**OPENAI_ENV, "OPENAI_MODEL": "gpt-6.2-sol"})


def test_the_default_stays_on_free_gemini() -> None:
    assert load_settings(local_file=None, environ={}).llm.provider == "gemini"


# --- request and response ---------------------------------------------------------------------

def test_openai_body_is_a_stateless_responses_request_with_tools_and_effort() -> None:
    tool = {"name": "check_plan", "description": "d", "input_schema": {"type": "object"}}
    body = _openai_body("gpt-6.1-terra", 512, "xhigh", SYSTEM, USER, [tool], None, "Out")
    assert body["max_output_tokens"] == 512 and body["store"] is False
    assert "temperature" not in body and "top_p" not in body and "max_tokens" not in body
    assert body["reasoning"] == {"effort": "high"}  # xhigh is not accepted by every model
    assert body["tools"][0] == {"type": "function", "name": "check_plan", "description": "d",
                                "parameters": {"type": "object"}, "strict": False}
    assert body["instructions"] == "Reply JSON."
    assert body["input"] == [{"role": "user", "content": [{"type": "input_text", "text": "Set ok."}]}]


def test_openai_schema_request_and_non_reasoning_model() -> None:
    body = _openai_body("gpt-4.1", 128, "low", SYSTEM, USER, None, {"type": "object"}, "Out")
    assert body["text"]["format"]["type"] == "json_schema" and body["text"]["format"]["name"] == "Out"
    assert "reasoning" not in body  # gpt-4.x rejects the field


def test_a_tool_turn_round_trips_as_function_call_items() -> None:
    history = [
        {"role": "user", "content": [{"type": "text", "text": "Plan it."}]},
        {"role": "assistant", "content": [
            {"type": "text", "text": "Checking."},
            {"type": "tool_use", "id": "call_1", "name": "check_plan", "input": {"a": 1}}]},
        {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "call_1", "content": "{\"status\": \"ok\"}"},
            {"type": "text", "text": "Now submit."}]},
    ]
    items = _openai_body("gpt-6.1-terra", 64, "low", SYSTEM, history, None, None, "x")["input"]
    assert [i.get("type") or i["role"] for i in items] == [
        "user", "assistant", "function_call", "function_call_output", "user"]
    assert items[2] == {"type": "function_call", "call_id": "call_1", "name": "check_plan", "arguments": "{\"a\": 1}"}
    assert items[3] == {"type": "function_call_output", "call_id": "call_1", "output": "{\"status\": \"ok\"}"}


def test_openai_response_parsing() -> None:
    reply = _from_openai({
        "model": "gpt-6.1-terra-2026-10-01", "status": "completed",
        "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [{"type": "output_text", "text": "Using the tool."}]},
            {"type": "function_call", "id": "fc_9", "call_id": "call_9", "name": "check_plan", "arguments": "{\"x\": 2}"},
        ],
        "usage": {"input_tokens": 1000, "output_tokens": 40, "input_tokens_details": {"cached_tokens": 600}},
    }, "gpt-6.1-terra")
    assert reply["model"] == "gpt-6.1-terra" and reply["stop_reason"] == "tool_use"
    assert reply["content"][1] == {"type": "tool_use", "id": "call_9", "name": "check_plan", "input": {"x": 2}}
    assert reply["usage"]["input_tokens"] == 400 and reply["usage"]["cache_read_input_tokens"] == 600
    cut = _from_openai({"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}, "output": []}, "m")
    assert cut["stop_reason"] == "max_tokens"
    refused = _from_openai({"status": "completed", "output": [
        {"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]}, "m")
    assert refused["stop_reason"] == "refusal"


async def test_an_openai_parse_goes_to_the_responses_endpoint_with_the_key(monkeypatch, tmp_path) -> None:
    calls: list = []

    def fake_open(request, timeout):
        calls.append(request)
        return _Body({
            "model": "gpt-6.1-terra-2026-10-01",  # OpenAI names the dated snapshot
            "status": "completed",
            "output": [{"type": "message", "content": [{"type": "output_text", "text": "{\"ok\": true}"}]}],
            "usage": {"input_tokens": 20, "output_tokens": 5},
        })

    monkeypatch.setattr("agent.llm.remote._OPEN", fake_open)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    settings = load_settings(local_file=None, environ=OPENAI_ENV)
    llm = LLM(
        settings, cache=ResponseCache(tmp_path / "cache"),
        ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path / "traces", run_id="openai",
    )
    obj, record = await llm.parse("understand", "Reply JSON.", [{"role": "user", "content": "Set ok."}], Out,
                                  case_id="smoke", max_tokens=128)
    assert obj.ok is True and record.model == "gpt-6.1-terra" and record.input_tokens == 20
    assert cost_usd(record, settings.pricing, cache_ttl=settings.llm.cache_ttl) == pytest.approx((20 * 1.0 + 5 * 5.0) / 1_000_000)
    assert calls[0].full_url == "https://api.openai.com/v1/responses"
    headers = {k.lower(): v for k, v in calls[0].header_items()}
    assert headers["authorization"] == "Bearer test-key"
    sent = json.loads(calls[0].data)
    assert sent["model"] == "gpt-6.1-terra" and sent["max_output_tokens"] == 128 and sent["text"]["format"]["name"]


def test_missing_openai_key_fails_before_any_call(monkeypatch) -> None:
    monkeypatch.setattr("agent.llm.client.load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(CredentialsMissing, match="OPENAI_API_KEY"):
        require_credentials("openai")


# --- evaluator judge --------------------------------------------------------------------------

def test_the_judge_model_follows_llm_provider(monkeypatch) -> None:
    from evaluation.runtime import judge_role

    for key, value in OPENAI_ENV.items():
        monkeypatch.setenv(key, value)
    assert judge_role()[0] == "gpt-6.1-terra"
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    assert judge_role()[0] == "openai/gpt-oss-120b"  # before: the Gemini model name went to Groq
    monkeypatch.delenv("LLM_PROVIDER")
    assert judge_role()[0].startswith("gemini")


def test_the_openai_judge_transport(monkeypatch) -> None:
    import evaluation.judge as judge_mod

    seen: dict = {}

    def fake_post(url, headers, body):
        seen.update(url=url, headers=headers, body=body)
        return {"choices": [{"finish_reason": "stop", "message": {"content": "{\"case_id\": \"c\"}"}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 9, "prompt_tokens_details": {"cached_tokens": 10}}}

    monkeypatch.setattr(judge_mod, "_post", fake_post)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    text, usage = judge_mod._http("openai", "gpt-6.1-terra", 256, "rubric", "packet")
    assert text == "{\"case_id\": \"c\"}" and usage == {"input_tokens": 40, "output_tokens": 9, "cache_read_input_tokens": 10}
    assert seen["url"].startswith("https://api.openai.com/") and "temperature" not in seen["body"]
    assert seen["body"]["response_format"]["json_schema"]["schema"] is judge_mod._SCHEMA
