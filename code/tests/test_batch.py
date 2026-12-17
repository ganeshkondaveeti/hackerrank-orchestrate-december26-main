"""Message Batches: custom ids, cache skips, fallbacks, and result collection."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from agent.config import CODE_DIR, load_settings
from agent.llm.batch import BatchWork, Batches, custom_id
from agent.llm.cache import ResponseCache
from agent.llm.client import LLM, RefusalError
from agent.io.trace import UsageLedger

from .llm_fakes import FakeClient, ParsedMessage, beta_message

# These tests drive the Anthropic SDK path; the committed default is Gemini.
ANTHROPIC_SETTINGS = CODE_DIR / "settings.anthropic.toml"


class Out(BaseModel):
    ok: bool


class FakeBatches:
    def __init__(self, rows=None, statuses=None) -> None:
        self.rows = list(rows or [])
        self.statuses = list(statuses or ["ended"])
        self.created: list[dict] = []
        self.retrieves = 0
        self.result_kwargs = None

    async def create(self, *, requests, betas, **kwargs):
        self.created.append({"requests": list(requests), "betas": list(betas), **kwargs})
        return SimpleNamespace(id="msgbatch_1", processing_status="in_progress")

    async def retrieve(self, batch_id, **kwargs):
        self.retrieves += 1
        self.retrieve_kwargs = kwargs
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return SimpleNamespace(id=batch_id, processing_status=status)

    async def results(self, batch_id, **kwargs):
        self.result_kwargs = kwargs

        async def generate():
            for row in self.rows:
                yield row

        return generate()


def _succeeded(cid: str, message):
    return SimpleNamespace(custom_id=cid, result=SimpleNamespace(type="succeeded", message=message))


def _client(tmp_path, rows=None, statuses=None):
    settings = load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    fake = FakeClient([])
    batches = FakeBatches(rows, statuses)
    fake.beta.messages.batches = batches
    llm = LLM(
        settings, client=fake, cache=ResponseCache(tmp_path / "cache"),
        ledger=UsageLedger(tmp_path / "usage.jsonl"), traces_dir=tmp_path / "traces", run_id="run-1",
    )
    return llm, batches


def test_custom_id_is_role_and_case() -> None:
    assert custom_id("understand", "alpha") == "understand:alpha"
    with pytest.raises(ValueError):
        custom_id("understand", "a:b")


async def test_cached_items_are_not_submitted(tmp_path) -> None:
    llm, batches = _client(tmp_path)
    # Seed the response cache with a normal parse, then batch the same request.
    llm.client.beta.messages.items.append(ParsedMessage(beta_message('{"ok": true}'), Out(ok=True)))
    await llm.parse("understand", "Extract.", [{"role": "user", "content": "Set ok."}], Out, case_id="alpha")
    result = await Batches(llm).run(
        "understand", Out, [BatchWork("alpha", "Extract.", [{"role": "user", "content": "Set ok."}])],
    )
    assert batches.created == []
    obj, record = result.outputs["understand:alpha"]
    assert obj == Out(ok=True)
    assert record.cache_hit is True
    assert result.failures == {}


async def test_duplicate_custom_id_is_rejected(tmp_path) -> None:
    llm, batches = _client(tmp_path)
    work = [
        BatchWork("alpha", "Extract.", [{"role": "user", "content": "A"}]),
        BatchWork("alpha", "Extract.", [{"role": "user", "content": "B"}]),
    ]
    with pytest.raises(ValueError, match="duplicate"):
        await Batches(llm).submit("understand", Out, work)
    assert batches.created == []


async def test_submit_sends_fallbacks(tmp_path) -> None:
    settings = load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    llm, batches = _client(tmp_path)
    runner = Batches(llm)
    submitted = await runner.submit(
        "understand", Out, [BatchWork("alpha", "Extract.", [{"role": "user", "content": "Set ok."}])],
    )
    assert submitted.batch_id == "msgbatch_1"
    assert submitted.sent == 1 and submitted.cached == 0
    request = batches.created[0]
    assert request["betas"] == [settings.llm.fallback_beta]
    params = request["requests"][0]["params"]
    assert request["requests"][0]["custom_id"] == "understand:alpha"
    assert params["fallbacks"] == settings.llm.fallbacks
    assert params["thinking"] == {"type": "adaptive"}
    assert params["output_config"]["effort"] == settings.role("understand").effort
    assert params["output_config"]["format"]["type"] == "json_schema"
    assert params["model"] == settings.role("understand").model
    for banned in ("temperature", "top_p", "top_k", "tool_choice"):
        assert banned not in params


async def test_collect_parses_and_a_rerun_is_a_cache_hit(tmp_path) -> None:
    settings = load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    message = beta_message('{"ok": true}', input_tokens=11, output_tokens=7)
    llm, batches = _client(
        tmp_path,
        rows=[_succeeded("understand:alpha", message)],
        statuses=["in_progress", "ended"],
    )
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)

    result = await Batches(llm).run(
        "understand", Out,
        [BatchWork("alpha", "Extract.", [{"role": "user", "content": "Set ok."}])],
        interval_s=0.25, sleep=sleep,
    )
    assert slept == [0.25]
    assert batches.retrieves == 2
    assert batches.result_kwargs["betas"] == [settings.llm.fallback_beta]
    obj, record = result.outputs["understand:alpha"]
    assert obj == Out(ok=True)
    assert record.batch is True and record.cache_hit is False
    assert (record.input_tokens, record.output_tokens) == (11, 7)
    assert result.failures == {}

    again, batches2 = _client(tmp_path)
    # Share the cache the first run filled.
    again.cache = llm.cache
    again.ledger = llm.ledger
    result2 = await Batches(again).run(
        "understand", Out, [BatchWork("alpha", "Extract.", [{"role": "user", "content": "Set ok."}])],
    )
    assert batches2.created == []
    assert result2.outputs["understand:alpha"][1].cache_hit is True


async def test_refusal_and_missing_results_are_failures(tmp_path) -> None:
    token = "secret-token-value"
    refused = beta_message("no", stop="refusal", stop_details={
        "type": "refusal", "category": "general_harms", "explanation": "policy",
        "fallback_credit_token": token,
    })
    errored = SimpleNamespace(
        custom_id="understand:beta",
        result=SimpleNamespace(type="errored", error=SimpleNamespace(error=SimpleNamespace(message="nope"))),
    )
    llm, _ = _client(tmp_path, rows=[
        _succeeded("understand:alpha", refused),
        errored,
    ])
    result = await Batches(llm).run("understand", Out, [
        BatchWork("alpha", "Extract.", [{"role": "user", "content": "A"}]),
        BatchWork("beta", "Extract.", [{"role": "user", "content": "B"}]),
        BatchWork("gamma", "Extract.", [{"role": "user", "content": "C"}]),
    ])
    assert "understand:alpha" not in result.outputs
    assert isinstance(result.failures["understand:alpha"], RefusalError)
    assert token not in str(result.failures["understand:alpha"])
    assert "nope" in str(result.failures["understand:beta"])
    assert "missing" in str(result.failures["understand:gamma"])
    prepared = llm.prepare("understand", "Extract.", [{"role": "user", "content": "A"}], output_model=Out)
    assert llm.peek(prepared, Out) is False
    assert llm.ledger.read()[0].batch is True
    assert llm.ledger.read()[0].stop_reason == "refusal"
