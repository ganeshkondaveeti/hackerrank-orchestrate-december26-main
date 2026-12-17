"""P8: synthetic unit tests for the two objectives with few samples (net_value: 2,
max_confirmed_outcomes: 1). Each builds on a real sample request with a changed objective or
value, so the expected figures follow from the dataset by hand."""

from __future__ import annotations

import pytest

from agent import calc
from agent.calc import PrimaryCohort, ValueBasis
from agent.guardrails import check_plan
from agent.models import Plan, Status
from agent.tools.calc_tools import compute_all_pairs

MAX = "max_confirmed_outcomes"


def _cohort(spend: float, outcomes: int, status: Status = Status.CONFIRMED) -> PrimaryCohort:
    return PrimaryCohort(event="e", status=status, settled_spend=spend, settled_outcomes=outcomes)


def _by_pair(result: dict) -> dict:
    return {f"{p['ad_id']}/{p['scope_id']}": p for p in result["pairs"]}


# --- max_confirmed_outcomes -------------------------------------------------------------------

def test_max_outcomes_reports_the_count_and_ranks_by_outcomes_per_dollar() -> None:
    few_cheap, many_dear = _cohort(10.0, 5), _cohort(100.0, 20)
    assert calc.objective_value(MAX, many_dear, ValueBasis(None, 0.0, "none")).value == 20.0
    # More outcomes in total is not the ranking: 5 for $10 (0.5 per $) beats 20 for $100 (0.2 per $).
    assert calc.rank_value(MAX, few_cheap, ValueBasis(None, 0.0, "none")).value == 0.5
    assert calc.rank_value(MAX, many_dear, ValueBasis(None, 0.0, "none")).value == 0.2


def test_max_outcomes_with_pending_or_no_spend_has_no_rank() -> None:
    assert calc.rank_value(MAX, _cohort(40.0, 3, Status.PENDING), ValueBasis(None, 0.0, "none")).value is None
    assert calc.rank_value(MAX, _cohort(0.0, 3), ValueBasis(None, 0.0, "none")).status == Status.UNAVAILABLE


def test_max_outcomes_ranks_higher_first_and_needs_no_outcome_value(ctx_for) -> None:
    ctx = ctx_for("case_02", objective=MAX, outcome_value_usd=None)
    pairs = compute_all_pairs(ctx)["pairs"]
    ranked = [p for p in pairs if p["rank_value"]["value"] is not None]
    assert ranked and all(p["rank_value"]["order"] == "higher is better" for p in ranked)
    assert not any("value" in " ".join(p["blockers"]) for p in pairs)  # no value per outcome is needed


def test_max_outcomes_still_enforces_the_secondary_limit(ctx_for) -> None:
    ctx = ctx_for("case_02", objective=MAX)
    failing = next(p for p in compute_all_pairs(ctx)["pairs"]
                   if p["decision_entry"]["secondary"]["meets_limit"] is False)
    plan = Plan.model_validate({
        "allocations": [{"ad_variant_id": failing["ad_id"], "scope": {"scope_id": failing["scope_id"]},
                         "allocation_usd": 5}],
        "decision_metrics": [failing["decision_entry"]],
        "evidence_refs": [{"source_id": ctx.request.case_id, "detail": "budget"}],
        "rationale": "x", "creative_recommendations": [], "comparisons": [], "calc_result_ids": [],
    })
    codes = {v.code for v in check_plan(plan, ctx.view, ctx.facts)}
    assert "SECONDARY_FAILS" in codes


# --- net_value --------------------------------------------------------------------------------

def test_net_value_at_or_below_zero_is_a_blocker(ctx_for) -> None:
    # case_32 at a value of $2.50: ad_102 nets +$9, ad_101 nets -$6 (SYN-03, by hand).
    pairs = _by_pair(compute_all_pairs(ctx_for("case_32", objective="net_value", outcome_value_usd=2.5)))
    assert pairs["ad_102/scope_123"]["fundable"] is True
    loser = pairs["ad_101/scope_123"]
    assert loser["fundable"] is False and any("net value" in b for b in loser["blockers"])


def test_net_value_breakeven_is_not_fundable() -> None:
    # 4 outcomes worth $5 each against $20 of spend nets exactly zero.
    assert calc.net_value(_cohort(20.0, 4), ValueBasis(5.0, 0.0, "request")).value == 0.0
    assert calc.net_value_per_dollar(_cohort(20.0, 4), ValueBasis(5.0, 0.0, "request")).value == 0.0


def test_an_incentive_can_turn_net_value_negative() -> None:
    c = _cohort(20.0, 4)
    assert calc.net_value(c, ValueBasis(6.0, 0.0, "request")).value == pytest.approx(4.0)
    assert calc.net_value(c, ValueBasis(6.0, 1.5, "request")).value == pytest.approx(-2.0)
