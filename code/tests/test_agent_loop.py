"""P5: tool registry, reconciliation, the agent loop with a scripted LLM, and the run driver."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from anthropic.types.beta.beta_message import BetaMessage

from agent import calc
from agent.agent_loop import run_loop
from agent.config import CODE_DIR, load_settings
from agent.io.trace import CaseTrace, UsageLedger
from agent.llm.client import LLM
from agent.models import Plan
from agent.orchestrator import RunSummary, campaign_block, case_block, run, written_ids
from agent.reconcile import last_resort_cut, review
from agent.tools.registry import SPECS, dispatch, tool_definitions

from .llm_fakes import FakeClient

ANTHROPIC_SETTINGS = CODE_DIR / "settings.anthropic.toml"
CASE = "case_01"


def _pairs(ctx):
    with ctx.view.unrecorded():
        return sorted({(d.ad_id, d.scope_id) for d in ctx.view.deliveries()
                       if ctx.view.store.scopes[d.scope_id].eligible})


def _entries(ctx):
    with ctx.view.unrecorded():
        return [calc.pair_metrics(ctx.view, ctx.facts, s, a).decision_entry() for a, s in _pairs(ctx)]


def _plan(ctx, **extra) -> dict:
    req = ctx.request
    plan = {"allocations": [], "decision_metrics": _entries(ctx),
            "evidence_refs": [{"source_id": req.case_id, "detail": "budget and secondary limit"}],
            "rationale": "Nothing is funded in this scripted plan.", "creative_recommendations": [],
            "comparisons": [], "calc_result_ids": []}
    plan.update(extra)
    return plan


def _reply(*calls: tuple[str, dict], text: str | None = None) -> BetaMessage:
    content = [{"type": "tool_use", "id": f"toolu_{i}", "name": name, "input": args}
               for i, (name, args) in enumerate(calls)]
    if text:
        content.append({"type": "text", "text": text})
    return BetaMessage.model_validate({
        "id": "msg", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
        "stop_reason": "tool_use" if calls else "end_turn", "content": content,
        "usage": {"input_tokens": 10, "output_tokens": 5}})


def _llm(tmp_path, items):
    settings = load_settings(local_file=ANTHROPIC_SETTINGS, environ={})
    client = FakeClient(items)
    llm = LLM(settings, client=client, cache=None, ledger=UsageLedger(tmp_path / "usage.jsonl"),
              traces_dir=tmp_path / "traces", run_id="t", use_cache=False)
    return llm, client


def _results(call_kwargs) -> list[dict]:
    last = call_kwargs["messages"][-1]
    return [b for b in last["content"] if b.get("type") == "tool_result"]


# --- registry ------------------------------------------------------------------------------


def test_tools_are_strict_closed_and_in_a_fixed_order() -> None:
    defs = tool_definitions()
    assert [d["name"] for d in defs] == [s.name for s in SPECS]
    assert defs == tool_definitions()
    assert {"check_plan", "submit_plan", "compute_metrics"} <= {d["name"] for d in defs}
    text = json.dumps(defs)
    assert "$ref" not in text and '"minLength"' not in text and '"minimum"' not in text

    def closed(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
            for v in node.values():
                closed(v)
        elif isinstance(node, list):
            for v in node:
                closed(v)
    for d in defs:
        assert d["strict"] is True
        closed(d["input_schema"])


async def test_dispatch_returns_errors_as_results(ctx_for) -> None:
    ctx = ctx_for(CASE)
    result, is_error = await dispatch(ctx, "no_such_tool", {})
    assert is_error and result["error"]["code"] == "unknown_tool"
    result, is_error = await dispatch(ctx, "get_brief", {"campaign_id": ctx.request.campaign_id, "bogus": 1})
    assert is_error and result["error"]["code"] == "bad_input"
    result, is_error = await dispatch(ctx, "check_plan", {"plan": {"allocations": "nope"}})
    assert is_error and result["error"]["code"] == "bad_plan"
    ad, scope = _pairs(ctx)[0]
    result, is_error = await dispatch(ctx, "compute_metrics", {"ad_id": ad, "scope_id": scope, "delivery_ids": None})
    assert not is_error and result["result_id"].startswith("calc_") and "decision_entry" in result


# --- reconciliation ------------------------------------------------------------------------


async def test_review_accepts_matching_numbers_and_adds_the_ids(ctx_for) -> None:
    ctx = ctx_for(CASE)
    for ad, scope in _pairs(ctx):
        await dispatch(ctx, "compute_metrics", {"ad_id": ad, "scope_id": scope})
    rev = review(Plan.model_validate(_plan(ctx)), ctx)
    assert rev.ok, rev.errors
    assert len(rev.plan.calc_result_ids) == len(_pairs(ctx))


async def test_review_rejects_a_number_that_no_calculator_returned(ctx_for) -> None:
    ctx = ctx_for(CASE)
    for ad, scope in _pairs(ctx):
        await dispatch(ctx, "compute_metrics", {"ad_id": ad, "scope_id": scope})
    raw = _plan(ctx, calc_result_ids=["calc_99"])
    raw["decision_metrics"][0]["primary"]["value"] = 1234.5
    rev = review(Plan.model_validate(raw), ctx)
    assert any("calc_99" in e for e in rev.errors)
    assert any("primary.value is 1234.5" in e for e in rev.errors)


def test_review_requires_a_calculator_result_per_pair(ctx_for) -> None:
    ctx = ctx_for(CASE)
    rev = review(Plan.model_validate(_plan(ctx)), ctx)
    assert any("no compute_metrics result" in e for e in rev.errors)


def test_last_resort_cut_trims_to_the_budget_and_drops_unfundable_pairs(ctx_for) -> None:
    ctx = ctx_for(CASE)
    req = ctx.request
    allocs = [{"ad_variant_id": a, "scope": {"scope_id": s}, "allocation_usd": req.budget_usd * 2}
              for a, s in _pairs(ctx)]
    cut, notes = last_resort_cut(Plan.model_validate(_plan(ctx, allocations=allocs)), ctx)
    assert sum(a.allocation_usd for a in cut.allocations) <= req.budget_usd
    assert notes
    rev = review(cut, ctx)
    assert not [e for e in rev.errors if not e.startswith("decision_metrics")]


# --- the loop ------------------------------------------------------------------------------


async def test_scripted_loop_gets_violations_then_ends_on_submit(ctx_for, tmp_path) -> None:
    ctx = ctx_for(CASE)
    calls = [("compute_metrics", {"ad_id": a, "scope_id": s}) for a, s in _pairs(ctx)]
    over = [{"ad_variant_id": _pairs(ctx)[0][0], "scope": {"scope_id": _pairs(ctx)[0][1]},
             "allocation_usd": ctx.request.budget_usd + 50}]
    items = [_reply(*calls), _reply(("check_plan", {"plan": _plan(ctx, allocations=over)})),
             _reply(("submit_plan", {"plan": _plan(ctx)}))]
    llm, client = _llm(tmp_path, items)
    trace = CaseTrace(case_id=CASE)
    result = await run_loop(llm, ctx, system="s", messages=[{"role": "user", "content": "go"}], trace=trace,
                            max_turns=12, correction_rounds=2)
    assert result.status == "accepted" and result.turns == 3
    sent = client.beta.messages.calls
    assert len(sent) == 3 and all(kind == "stream" for kind, _ in sent)
    first_results = _results(sent[1][1])
    assert len(first_results) == len(calls)  # parallel calls answered in one user message
    check = json.loads(_results(sent[2][1])[0]["content"])
    assert check["status"] == "violations" and any("OVER_BUDGET" in e for e in check["errors"])
    assert [e["kind"] for e in trace.events].count("turn") == 3


async def test_rejected_submissions_get_two_corrections_then_the_cut(ctx_for, tmp_path) -> None:
    ctx = ctx_for(CASE)
    bad = _plan(ctx)  # no compute_metrics call, so the numbers are never reconciled
    llm, client = _llm(tmp_path, [_reply(("submit_plan", {"plan": bad})) for _ in range(3)])
    trace = CaseTrace(case_id=CASE)
    result = await run_loop(llm, ctx, system="s", messages=[{"role": "user", "content": "go"}], trace=trace,
                            max_turns=12, correction_rounds=2)
    assert result.status == "cut" and result.correction_rounds == 2
    sent = client.beta.messages.calls
    first_fix = json.loads(_results(sent[1][1])[0]["content"])
    assert "Correction round 1 of 2" in first_fix["instruction"]
    assert "last_resort_cut" in trace.flags


async def test_text_reply_is_nudged_and_the_turn_limit_asks_for_submission(ctx_for, tmp_path) -> None:
    ctx = ctx_for(CASE)
    items = [_reply(text="thinking out loud"), _reply(text="still talking"),
             _reply(("submit_plan", {"plan": {"allocations": []}}))]
    llm, client = _llm(tmp_path, items)
    trace = CaseTrace(case_id=CASE)
    result = await run_loop(llm, ctx, system="s", messages=[{"role": "user", "content": "go"}], trace=trace,
                            max_turns=2, correction_rounds=2)
    sent = client.beta.messages.calls
    assert "Reply with tool calls" in json.dumps(sent[1][1]["messages"][-1])
    assert "Turn limit reached" in json.dumps(sent[2][1]["messages"][-1])
    assert result.turns == 3 and any(e["kind"] == "final_request" for e in trace.events)


# --- seeded evidence and the run -----------------------------------------------------------


def test_campaign_block_is_shared_and_case_block_has_a_line_per_delivery(ctx_for) -> None:
    a, b = ctx_for("case_01"), ctx_for("case_04")
    assert a.request.campaign_id == b.request.campaign_id
    assert campaign_block(a.view) == campaign_block(b.view)
    text = case_block(a)
    with a.view.unrecorded():
        deliveries = a.view.deliveries()
    for d in deliveries:
        assert sum(line.startswith(f"- {d.delivery_id} |") for line in text.splitlines()) == 1
    assert a.request.question in text
    assert {d.delivery_id for d in deliveries} <= a.view.seen_ids


async def test_run_sorts_by_campaign_resumes_and_writes_a_manifest(store, tmp_path, monkeypatch) -> None:
    from agent import orchestrator

    seen: list[str] = []

    async def fake_case(store_, req, llm, settings, *, facts=None, readers=None):
        seen.append(req.case_id)
        ctx = orchestrator.CaseContext.build(store_, req)
        row = orchestrator._row(orchestrator._safe_plan(ctx, "test"), req)
        return orchestrator.CaseOutcome(req.case_id, "safe_row", row)

    monkeypatch.setattr(orchestrator, "run_case", fake_case)
    settings = load_settings(local_file=None, environ={
        "CAA__paths__traces": json.dumps(str(tmp_path / "traces"))})
    requests = tmp_path / "requests.csv"
    ids = ["case_04", "case_12", "case_01"]
    requests.write_text("case_id\n" + "\n".join(ids) + "\n", encoding="utf-8")
    out = tmp_path / "out.csv"
    llm, _ = _llm(tmp_path, [])
    first = await run(store, settings, requests, out, llm=llm, limit=2, progress=lambda _l: None)
    assert isinstance(first, RunSummary) and len(first.written) == 2
    campaigns = [store.requests[c].campaign_id for c in seen]
    assert campaigns == sorted(campaigns, key=lambda c: int(c.split("_")[1]))
    second = await run(store, settings, requests, out, llm=llm, progress=lambda _l: None)
    assert set(second.skipped) == set(first.written) and len(second.written) == 1
    assert written_ids(out) == set(ids)
    manifest = json.loads(second.manifest.read_text())
    assert manifest["output_sha256"] and manifest["prompts"]["version"]

    from agent.validator import validate_file
    report = validate_file(out, store=store)
    assert report.rows == 3 and report.ok, [str(i) for i in report.issues if i.level == "FAIL"]


async def test_replace_reruns_cases_in_place_and_continues_the_run(store, tmp_path, monkeypatch) -> None:
    import pytest

    from agent import orchestrator

    label = {"text": "first"}

    async def fake_case(store_, req, llm, settings, *, facts=None, readers=None):
        ctx = orchestrator.CaseContext.build(store_, req)
        row = orchestrator._row(orchestrator._safe_plan(ctx, "test"), req)
        return orchestrator.CaseOutcome(req.case_id, "safe_row", row.model_copy(update={"rationale": label["text"]}))

    monkeypatch.setattr(orchestrator, "run_case", fake_case)
    traces = tmp_path / "traces"
    settings = load_settings(local_file=None, environ={"CAA__paths__traces": json.dumps(str(traces))})
    requests = tmp_path / "requests.csv"
    ids = ["case_04", "case_12", "case_01"]
    requests.write_text("case_id\n" + "\n".join(ids) + "\n", encoding="utf-8")
    out = tmp_path / "out.csv"
    llm, _ = _llm(tmp_path, [])
    first = await run(store, settings, requests, out, llm=llm, progress=lambda _l: None)
    before = out.read_text(encoding="utf-8").splitlines()
    (traces / "case_12.json").write_text('{"old": true}', encoding="utf-8")

    label["text"] = "rerun"
    again = await run(store, settings, requests, out, llm=llm, progress=lambda _l: None,
                      replace=("case_12",), run_id=first.run_id)
    after = out.read_text(encoding="utf-8").splitlines()
    assert again.run_id == first.run_id and again.written == ["case_12"]
    assert [line.split(",", 1)[0] for line in after] == [line.split(",", 1)[0] for line in before]
    changed = [i for i, (x, y) in enumerate(zip(before, after)) if x != y]
    assert len(changed) == 1 and after[changed[0]].startswith("case_12,") and after[changed[0]].endswith("rerun")
    assert json.loads((traces / "superseded" / first.run_id / "case_12.json").read_text()) == {"old": True}
    manifest = json.loads(again.manifest.read_text())
    assert again.manifest == first.manifest and manifest["written"] == first.written  # the first pass is kept
    assert manifest["passes"][0]["cases"] == ["case_12"]
    assert manifest["output_sha256"] == manifest["passes"][0]["output_sha256"] != manifest["passes"][0]["output_sha256_before"]

    with pytest.raises(ValueError):
        await run(store, settings, requests, out, llm=llm, run_id=first.run_id)  # run_id needs replace
    with pytest.raises(ValueError):
        await run(store, settings, requests, out, llm=llm, replace=("case_99",))  # not in the output


def test_replace_rows_keeps_untouched_rows_byte_for_byte(tmp_path) -> None:
    import pytest

    from agent.io.csv_writer import replace_rows

    sample = Path(__file__).resolve().parent.parent.parent / "dataset" / "sample_output.csv"
    out = tmp_path / "out.csv"
    out.write_bytes(sample.read_bytes())
    assert replace_rows(out, []) == []
    assert out.read_bytes() == sample.read_bytes()
    with pytest.raises(ValueError):
        from agent.models import OutputRow
        replace_rows(out, [OutputRow.model_construct(case_id="case_999")])


def test_missing_nullable_fields_mean_null_and_unallocated_is_ignored(ctx_for) -> None:
    from agent.tools.plan_tools import parse_plan

    ctx = ctx_for(CASE)
    raw = _plan(ctx, unallocated_budget_usd=0, comparisons=[
        {"status": "proposed", "arms": ["a", "b"], "varied": ["opening"], "held_fixed": ["audience"],
         "decision_rule": "switch if cheaper and the limit holds"}])
    for entry in raw["decision_metrics"]:
        if entry["secondary"]["meets_limit"] is None:
            del entry["secondary"]["meets_limit"]
        if entry["primary"]["value"] is None:
            del entry["primary"]["value"]
    plan = parse_plan(raw)
    assert plan.unallocated_budget_usd is None
    assert plan.comparisons[0].comparison_id is None


async def test_review_replaces_a_matched_metric_with_the_calculator_entry(ctx_for) -> None:
    ctx = ctx_for(CASE)
    for ad, scope in _pairs(ctx):
        await dispatch(ctx, "compute_metrics", {"ad_id": ad, "scope_id": scope})
    raw = _plan(ctx)
    raw["decision_metrics"][0]["primary"]["numerator"] = 12
    rev = review(Plan.model_validate(raw), ctx)
    assert rev.ok, rev.errors
    assert rev.plan.decision_metrics[0].primary.numerator is None


async def test_compute_all_pairs_covers_every_delivered_eligible_pair_with_ledger_ids(ctx_for) -> None:
    ctx = ctx_for(CASE)
    result, is_error = await dispatch(ctx, "compute_all_pairs", {})
    assert not is_error
    got = [(p["ad_id"], p["scope_id"]) for p in result["pairs"]]
    assert sorted(got) == _pairs(ctx)
    assert all(p["result_id"] in ctx.ledger for p in result["pairs"])
    assert any(p["fundable"] for p in result["pairs"]) and any(p["blockers"] for p in result["pairs"])
    rev = review(Plan.model_validate(_plan(ctx)), ctx)
    assert rev.ok, rev.errors


async def test_last_checked_plan_stands_in_when_turns_run_out(ctx_for, tmp_path) -> None:
    ctx = ctx_for(CASE)
    items = [_reply(("compute_all_pairs", {})), _reply(("check_plan", {"plan": _plan(ctx)})),
             _reply(("get_brief", {"campaign_id": ctx.request.campaign_id}))]
    llm, _ = _llm(tmp_path, items)
    trace = CaseTrace(case_id=CASE)
    result = await run_loop(llm, ctx, system="s", messages=[{"role": "user", "content": "go"}], trace=trace,
                            max_turns=2, correction_rounds=2)
    assert result.status == "accepted" and "checked_plan_used" in trace.flags


def test_a_cut_recomputes_a_proposed_tests_figures_for_the_new_rollout(ctx_for) -> None:
    from agent.reconcile import _refresh_tests
    from agent.tools.calc_tools import estimate_test

    ctx = ctx_for(CASE)
    old = estimate_test(ctx, arms=2, rollout_total_usd=10.0, per_arm_usd=25.0)
    plan = Plan.model_validate(_plan(ctx, comparisons=[{
        "status": "proposed", "comparison_id": None, "arms": ["a", "b"], "varied": ["x"], "held_fixed": ["y"],
        "decision_rule": "switch if cheaper and inside the limit",
        "estimated_cost_usd": old["estimated_cost_usd"], "available_for_test_usd": old["available_for_test_usd"],
        "fits_budget": old["fits_budget"], "per_arm_usd": 25.0}]))
    notes: list[str] = []
    fresh = _refresh_tests(plan, ctx, notes)  # the scripted plan funds nothing: rollout is $0
    comp = fresh.comparisons[0]
    assert comp.available_for_test_usd == ctx.request.budget_usd and comp.estimated_cost_usd == 50.0
    assert notes and notes[0].startswith("cut: test figures recomputed") and fresh.calc_result_ids
    assert comp.arms == ["a", "b"]  # the tool's arm count must not replace the arm names
    Plan.model_validate(fresh.model_dump())  # the refreshed plan still meets the contract


def test_evidence_completion_cites_the_records_behind_each_pair(ctx_for) -> None:
    from agent.evidence import complete_evidence

    ctx = ctx_for(CASE)
    plan = Plan.model_validate(_plan(ctx))
    out, added = complete_evidence(plan, ctx)
    ids = {r.source_id for r in out.evidence_refs}
    assert out.evidence_refs[: len(plan.evidence_refs)] == plan.evidence_refs  # the agent's refs stay first
    assert any(i.startswith("outcome-report_") for i in added) and any(i.startswith("secondary-report_") for i in added)
    assert ids <= ctx.view.visible_ids()
    again, more = complete_evidence(out, ctx)
    assert more == [] and again == out


def test_a_stale_test_figure_points_at_the_estimate_for_the_plans_rollout(ctx_for) -> None:
    """The ledger returns an existing result for repeated inputs, so "the last estimate" can be
    the wrong one. With an estimate for the plan's own rollout, the error names it and its figures."""
    from agent.reconcile import _check_numbers
    from agent.tools.calc_tools import estimate_test

    ctx = ctx_for(CASE)
    at_zero = estimate_test(ctx, arms=2, rollout_total_usd=0.0, per_arm_usd=25.0)
    estimate_test(ctx, arms=2, rollout_total_usd=40.0, per_arm_usd=25.0)  # created later
    stale = Plan.model_validate(_plan(ctx, comparisons=[{
        "status": "proposed", "comparison_id": None, "arms": ["a", "b"], "varied": ["x"], "held_fixed": ["y"],
        "decision_rule": "switch if cheaper and inside the limit",
        "estimated_cost_usd": 50.0, "available_for_test_usd": 1.0, "fits_budget": True}]))
    errors = _check_numbers(stale, ctx, [])
    assert any(at_zero["result_id"] in e and "Copy" in e for e in errors), errors
