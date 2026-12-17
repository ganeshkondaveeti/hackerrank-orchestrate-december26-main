"""check_plan: one broken plan per violation code, plus the plans that must pass (§9)."""

from __future__ import annotations

import json
from datetime import date

import pytest

from agent import calc
from agent.data.asof import AsOfView
from agent.data.store import DataStore
from agent.guardrails import CODES, check_plan, errors
from agent.models import (
    AllocationDirectives, BlockQuote, Plan, ProposedComparison, RequestFacts, Status, TestPricing,
)


def gold_plan(gold, case_id: str, **changes) -> Plan:
    row = gold[case_id]
    data = {
        "allocations": json.loads(row["allocations_json"]),
        "decision_metrics": json.loads(row["decision_metrics_json"]),
        "creative_recommendations": json.loads(row["creative_recommendations_json"]),
        "comparisons": json.loads(row["comparisons_json"]),
        "evidence_refs": json.loads(row["evidence_refs_json"]),
        "rationale": row["rationale"],
        "unallocated_budget_usd": float(row["unallocated_budget_usd"]),
    }
    data.update(changes)
    return Plan.model_validate(data)


def alloc(ad: str, scope: str, usd: float) -> dict:
    return {"ad_variant_id": ad, "scope": {"scope_id": scope}, "allocation_usd": usd}


def check(ctx, plan, facts=RequestFacts(), visible=True):
    return check_plan(plan, ctx.view, facts, known_ids=ctx.view.visible_ids() if visible else None)


def codes(violations) -> set[str]:
    return {v.code for v in violations}


# --- plans that pass ---

def test_every_gold_plan_passes(ctx_for, gold) -> None:
    for case_id in gold:
        ctx = ctx_for(case_id)
        assert check_plan(gold_plan(gold, case_id), ctx.view, None, known_ids=ctx.view.visible_ids()) == [], case_id


def test_case_01_passes_with_facts(ctx_for, gold) -> None:
    assert check(ctx_for("case_01"), gold_plan(gold, "case_01")) == []


def test_caps_below_budget(ctx_for, gold) -> None:
    # EC-ALLOC-01: $15 of $180 is left because the binding caps are lower than the budget.
    plan = gold_plan(gold, "case_01")
    assert plan.unallocated_budget_usd == 15 and check(ctx_for("case_01"), plan) == []


def test_zero_budget(ctx_for, gold) -> None:
    ctx = ctx_for("case_34")
    assert ctx.request.budget_usd == 0
    assert check(ctx, gold_plan(gold, "case_34")) == []  # EC-ALLOC-11
    over = gold_plan(gold, "case_34", allocations=[alloc(*_any_funded_pair(ctx), 1)], unallocated_budget_usd=None)
    assert "OVER_BUDGET" in codes(check(ctx, over))


def test_test_cost_not_subtracted(ctx_for, gold) -> None:
    # EC-ALLOC-06: case_636 books $90 of $150 and proposes a $50 test; unallocated stays $60.
    facts = RequestFacts(test_pricing=TestPricing(per_arm_usd=25))
    plan = gold_plan(gold, "case_636")
    assert plan.unallocated_budget_usd == 60
    assert check(ctx_for("case_636"), plan, facts) == []


def test_multi_pairs(ctx_for, gold) -> None:
    # EC-ALLOC-04: one ad in two scopes (case_12) and two ads in one scope (case_16) pass.
    assert check(ctx_for("case_12"), gold_plan(gold, "case_12")) == []
    assert check(ctx_for("case_16"), gold_plan(gold, "case_16")) == []


def test_check_plan_does_not_add_seen_ids(ctx_for, gold) -> None:
    ctx = ctx_for("case_01")
    check_plan(gold_plan(gold, "case_01"), ctx.view, RequestFacts())
    assert ctx.view.seen_ids == set()


# --- one broken plan per code ---

def _any_funded_pair(ctx) -> tuple[str, str]:
    d = ctx.view.deliveries()[0]
    return d.ad_id, d.scope_id


def _find_pair(store: DataStore, predicate):
    """First (case_id, ad_id, scope_id) whose PairMetrics satisfies ``predicate``."""
    for req in store.requests.values():
        view = AsOfView(store, req)
        for d in view.deliveries():
            if not store.scopes[d.scope_id].eligible:
                continue
            pm = calc.pair_metrics(view, RequestFacts(), d.scope_id, d.ad_id)
            if predicate(pm):
                return req.case_id, d.ad_id, d.scope_id
    pytest.skip("no pair matches")


def test_ineligible_scope(ctx_for, store, gold) -> None:
    for req in store.requests.values():
        view = AsOfView(store, req)
        d = next((x for x in view.deliveries() if not store.scopes[x.scope_id].eligible), None)
        if d:
            break
    ctx = ctx_for(req.case_id)
    v = check(ctx, Plan(allocations=[alloc(d.ad_id, d.scope_id, 10)], rationale="x"))
    assert "INELIGIBLE_SCOPE" in codes(v)


def test_foreign_scope(ctx_for, gold) -> None:
    plan = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_1017", 10)], unallocated_budget_usd=170)
    v = check(ctx_for("case_01"), plan)
    assert [x.code for x in errors(v)] == ["INELIGIBLE_SCOPE"]


def test_not_campaign_ad(ctx_for, store, gold) -> None:
    ctx = ctx_for("case_01")
    other = next(c.ad_id for c in store.creatives.values() if c.campaign_id != ctx.request.campaign_id)
    v = check(ctx, gold_plan(gold, "case_01", allocations=[alloc(other, "scope_110", 10)], unallocated_budget_usd=170))
    assert "NOT_CAMPAIGN_AD" in codes(v)


def test_peer_ad(ctx_for, store) -> None:
    from .test_asof import _case_with_peers
    case_id = _case_with_peers(store)
    ctx = ctx_for(case_id)
    peer = ctx.view.peer_ads()[0].ad_id
    scope = ctx.view.scopes()[0].scope_id
    assert "NOT_CAMPAIGN_AD" in codes(check(ctx, Plan(allocations=[alloc(peer, scope, 10)], rationale="x")))


def test_shared_scope_cap(ctx_for, gold) -> None:
    # EC-ALLOC-10 / Q8: gold case_16 funds two ads in one $75 scope at exactly $75 in total.
    plan = gold_plan(gold, "case_16")
    totals: dict[str, float] = {}
    for a in plan.allocations:
        totals[a.scope.scope_id] = totals.get(a.scope.scope_id, 0) + a.allocation_usd
    scope_id = max(totals, key=lambda s: sum(1 for a in plan.allocations if a.scope.scope_id == s))
    bumped = [a.model_dump() for a in plan.allocations]
    target = next(a for a in bumped if a["scope"]["scope_id"] == scope_id and a["allocation_usd"] > 30)
    target["allocation_usd"] += 1
    v = check(ctx_for("case_16"), gold_plan(gold, "case_16", allocations=bumped, unallocated_budget_usd=None))
    assert "OVER_SCOPE_CAP" in codes(v)


def test_over_ad_limit(ctx_for, gold) -> None:
    plan = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 56), alloc("ad_13", "scope_29", 110)],
                     unallocated_budget_usd=14)
    v = check(ctx_for("case_01"), plan)
    assert [x.code for x in errors(v)] == ["OVER_AD_LIMIT"] and errors(v)[0].binding_value == 55.0


def test_hard_stop_ad_limit(ctx_for) -> None:
    v = check(ctx_for("case_557"), Plan(allocations=[alloc("ad_50", "scope_1017", 125)], rationale="x"))
    assert "HARD_STOP" in codes(v)


def test_zero_scope_cap(ctx_for, store) -> None:
    case_id, ad, scope = _find_pair(store, lambda pm: pm.caps.scope_cap_usd == 0)
    v = check(ctx_for(case_id), Plan(allocations=[alloc(ad, scope, 10)], rationale="x"))
    assert "HARD_STOP" in codes(v)  # EC-SCOPE-03


def test_over_budget(ctx_for, gold) -> None:
    ctx = ctx_for("case_01", budget_usd=100.0)
    v = check(ctx, gold_plan(gold, "case_01", unallocated_budget_usd=None))
    assert "OVER_BUDGET" in codes(v)


def test_unallocated_mismatch(ctx_for, gold) -> None:
    v = check(ctx_for("case_01"), gold_plan(gold, "case_01", unallocated_budget_usd=20))
    assert [x.code for x in v] == ["UNALLOCATED_MISMATCH"] and v[0].binding_value == 15


def test_primary_not_confirmed(ctx_for, store) -> None:
    case_id, ad, scope = _find_pair(store, lambda pm: pm.primary.status == Status.PENDING)
    v = check(ctx_for(case_id), Plan(allocations=[alloc(ad, scope, 1)], rationale="x"))
    assert "PRIMARY_NOT_CONFIRMED" in codes(v)


def test_zero_outcomes_not_fundable_on_cost(ctx_for, store) -> None:
    case_id, ad, scope = _find_pair(
        store, lambda pm: pm.objective == "cost_per_outcome" and pm.primary.status == Status.CONFIRMED
        and pm.primary.settled_outcomes == 0)
    v = check(ctx_for(case_id), Plan(allocations=[alloc(ad, scope, 1)], rationale="x"))
    assert "PRIMARY_NOT_CONFIRMED" in codes(v)


def test_secondary_fails(ctx_for, gold) -> None:
    plan = gold_plan(gold, "case_01", allocations=[alloc("ad_13", "scope_110", 55), alloc("ad_13", "scope_29", 110)])
    v = check(ctx_for("case_01"), plan)
    assert [x.code for x in errors(v)] == ["SECONDARY_FAILS"] and errors(v)[0].binding_value == 12.0


def test_secondary_not_confirmed(ctx_for, gold) -> None:
    plan = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 55), alloc("ad_12", "scope_29", 110)])
    assert [x.code for x in errors(check(ctx_for("case_01"), plan))] == ["SECONDARY_NOT_CONFIRMED"]


def test_unknown_source_id(ctx_for, gold) -> None:
    ctx = ctx_for("case_01")
    hidden = gold_plan(gold, "case_01", evidence_refs=[{"source_id": "secondary-report_05", "detail": "settles later"}])
    assert "UNKNOWN_SOURCE_ID" in codes(check(ctx, hidden))  # reported after the cutoff
    unseen = gold_plan(gold, "case_01", evidence_refs=[{"source_id": "secondary-report_02", "detail": "x"}],
                       creative_recommendations=[], comparisons=[])
    assert "UNKNOWN_SOURCE_ID" in codes(check(ctx, unseen, visible=False))  # no tool returned it yet
    ctx.view.secondary("delivery_02", ctx.request.secondary_metric)
    assert "UNKNOWN_SOURCE_ID" not in codes(check(ctx, unseen, visible=False))


def test_unknown_comparison_and_arm(ctx_for, gold) -> None:
    comps = json.loads(gold["case_01"]["comparisons_json"])
    comps[0]["arms"] = ["arm_01", "arm_99"]
    v = check(ctx_for("case_01"), gold_plan(gold, "case_01", comparisons=comps))
    assert any(x.code == "UNKNOWN_SOURCE_ID" and x.binding_value == "arm_99" for x in v)


def _proposed(**fields) -> dict:
    return {"status": "proposed", "comparison_id": None, "arms": ["a", "b"], "varied": ["x"],
            "held_fixed": ["y"], "decision_rule": "switch if better", **fields}


def test_missing_feasibility(ctx_for, gold) -> None:
    facts = RequestFacts(test_pricing=TestPricing(per_arm_usd=25))
    plan = gold_plan(gold, "case_01", comparisons=[_proposed()])
    assert "MISSING_FEASIBILITY" in codes(check(ctx_for("case_01"), plan, facts))
    dated = RequestFacts(result_needed_by=date(2026, 6, 20))
    assert "MISSING_FEASIBILITY" in codes(check(ctx_for("case_01"), plan, dated))


def test_unexpected_feasibility(ctx_for, gold) -> None:
    # EC-TEST-02: no prices in the request, so no cost fields.
    v = check(ctx_for("case_636"), gold_plan(gold, "case_636"), RequestFacts())
    assert "UNEXPECTED_FEASIBILITY" in codes(v)


def test_invented_test_inputs_are_unexpected(ctx_for, gold) -> None:
    # A request with no prices and no needed-by date: no price or timing inputs either.
    invented = _proposed(per_arm_usd=5.0, delivery_days=2, start_on="2026-06-05")
    v = check(ctx_for("case_01"), gold_plan(gold, "case_01", comparisons=[invented]), RequestFacts())
    stray = [x for x in v if x.code == "UNEXPECTED_FEASIBILITY"]
    assert stray and set(stray[0].binding_value) == {"per_arm_usd", "delivery_days", "start_on"}
    # A needed-by date alone allows timing inputs but still no prices.
    dated = RequestFacts(result_needed_by=date(2026, 6, 20))
    v = check(ctx_for("case_01"), gold_plan(gold, "case_01", comparisons=[
        _proposed(per_arm_usd=5.0, delivery_days=2, fits_deadline=True)]), dated)
    stray = [x for x in v if x.code == "UNEXPECTED_FEASIBILITY"]
    assert stray and stray[0].binding_value == ["per_arm_usd"]


def test_unexpected_fits_deadline(ctx_for, gold) -> None:
    facts = RequestFacts(test_pricing=TestPricing(per_arm_usd=25))
    comps = json.loads(gold["case_636"]["comparisons_json"])
    comps[0]["fits_deadline"] = True
    v = check(ctx_for("case_636"), gold_plan(gold, "case_636", comparisons=comps), facts)
    assert codes(v) == {"UNEXPECTED_FITS_DEADLINE"}


def test_integer_amounts(ctx_for, gold) -> None:
    plan = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 54.5), alloc("ad_13", "scope_29", 110)],
                     unallocated_budget_usd=15.5)
    assert [x.code for x in errors(check(ctx_for("case_01"), plan))] == ["NON_INTEGER_AMOUNT"]


def test_non_positive_amount(ctx_for, gold) -> None:
    plan = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 0), alloc("ad_13", "scope_29", 110)],
                     unallocated_budget_usd=70)
    assert "NON_POSITIVE_AMOUNT" in codes(check(ctx_for("case_01"), plan))


def test_duplicate_pair(ctx_for, gold) -> None:
    plan = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 30), alloc("ad_12", "scope_110", 25),
                                                   alloc("ad_13", "scope_29", 110)])
    assert "DUPLICATE_PAIR" in codes(check(ctx_for("case_01"), plan))


@pytest.mark.parametrize("directives", [
    AllocationDirectives(single_lead=True),     # EC-REQ-09: case_01 funds two ads
    AllocationDirectives(max_placements=1),
    AllocationDirectives(reserve_usd=50),
])
def test_directive_breach(ctx_for, gold, directives) -> None:
    v = check(ctx_for("case_01"), gold_plan(gold, "case_01"), RequestFacts(directives=directives))
    assert codes(v) == {"DIRECTIVE_BREACH"}


def test_fill_to_cap(ctx_for, gold) -> None:
    facts = RequestFacts(directives=AllocationDirectives(fill_to_cap=True))
    assert check(ctx_for("case_01"), gold_plan(gold, "case_01"), facts) == []  # gold fills both caps
    short = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 50), alloc("ad_13", "scope_29", 110)],
                      unallocated_budget_usd=20)
    v = check(ctx_for("case_01"), short, facts)
    assert codes(v) == {"DIRECTIVE_BREACH"} and v[0].binding_value == 55


def test_single_block(ctx_for, gold) -> None:
    # EC-REQ-15: one complete quoted block or none.
    facts = RequestFacts(directives=AllocationDirectives(single_block=True),
                         block_quotes=(BlockQuote(ad_id="ad_12", scope_id="scope_110", block_usd=55),))
    whole = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 55)], unallocated_budget_usd=125)
    assert codes(check(ctx_for("case_01"), whole, facts)) <= {"METRICS_COVERAGE"}
    partial = gold_plan(gold, "case_01", allocations=[alloc("ad_12", "scope_110", 40)], unallocated_budget_usd=140)
    assert "DIRECTIVE_BREACH" in codes(check(ctx_for("case_01"), partial, facts))
    two = gold_plan(gold, "case_01")
    assert "DIRECTIVE_BREACH" in codes(check(ctx_for("case_01"), two, facts))


def test_negative_net_value_is_a_warning(ctx_for, gold) -> None:
    ctx = ctx_for("case_12", outcome_value_usd=1.0)
    v = check(ctx, gold_plan(gold, "case_12"))
    assert codes(v) == {"NEGATIVE_NET_VALUE"}
    assert all(x.severity == "warning" for x in v) and errors(v) == []


def test_metrics_coverage_is_a_warning(ctx_for, gold) -> None:
    metrics = json.loads(gold["case_01"]["decision_metrics_json"])[1:]
    v = check(ctx_for("case_01"), gold_plan(gold, "case_01", decision_metrics=metrics))
    assert codes(v) == {"METRICS_COVERAGE"} and errors(v) == []


def test_every_code_is_tested() -> None:
    import inspect
    import sys
    source = inspect.getsource(sys.modules[__name__])
    untested = [c for c in CODES if f'"{c}"' not in source.replace(f'CODES', '')]
    assert not untested, untested


def test_proposed_comparison_shape() -> None:
    p = ProposedComparison.model_validate(_proposed())
    assert "estimated_cost_usd" not in p.model_dump(mode="json")
