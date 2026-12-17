"""Calculator: gold values, status rules, pooling, rounding, caps and projections (§8)."""

from __future__ import annotations

import json
from datetime import date
from fractions import Fraction

import pytest

from agent import calc
from agent.calc import PrimaryCohort, SecondaryCohort, ValueBasis
from agent.models import RequestFacts, Status, ValueTerm
from agent.tools.calc_tools import compute_metrics, project_block, sensitivity

ORDERS = "first_fulfilled_attributed_app_order"


def _cohort(spend=72.0, outcomes=12, status=Status.CONFIRMED) -> PrimaryCohort:
    return PrimaryCohort("e", status, settled_spend=spend if status == Status.CONFIRMED else None,
                         settled_outcomes=outcomes if status == Status.CONFIRMED else None)


def _sec(num, den, op="<=", limit=10.0) -> SecondaryCohort:
    return SecondaryCohort("m", op, limit, Status.CONFIRMED, num, den, Fraction(100 * num, den))


# --- gold ---

def test_every_gold_metric_entry_is_reproduced(ctx_for, gold) -> None:
    """All 270 decision_metrics entries in the 37 worked plans, field by field."""
    checked = 0
    for case_id, row in gold.items():
        ctx = ctx_for(case_id)
        for g in json.loads(row["decision_metrics_json"]):
            e = calc.pair_metrics(ctx.view, ctx.facts, g["scope"]["scope_id"], g["ad_variant_id"]).decision_entry()
            for part, keys in (("primary", ("name", "value", "unit", "status")),
                               ("secondary", ("name", "value", "unit", "status", "operator", "limit", "meets_limit"))):
                for k in keys:
                    assert e[part][k] == g[part][k], (case_id, g["ad_variant_id"], g["scope"], part, k)
            for k in ("spend_usd", "qualifying_outcomes"):
                if k in g:
                    assert e[k] == g[k], (case_id, k)
            checked += 1
    assert checked == 270


def test_case_01_golden_values(ctx_for) -> None:
    ctx = ctx_for("case_01")
    video = calc.pair_metrics(ctx.view, ctx.facts, "scope_110", "ad_13")
    text = calc.pair_metrics(ctx.view, ctx.facts, "scope_110", "ad_12")
    assert video.objective_value.value == 6.0 and text.objective_value.value == 9.0
    assert video.secondary.rate_pct == 12.0 and video.secondary.meets_limit is False
    assert text.secondary.rate_pct == 4.0 and text.secondary.meets_limit is True
    assert text.secondary.cushion_pp == 6.0 and video.secondary.cushion_pp == -2.0
    assert text.secondary.tolerance_numerator == 2  # 2/25 = 8% <= 10%, 3/25 = 12% fails


# --- secondary ---

@pytest.mark.parametrize("op, num, den, limit, expected", [
    ("<=", 1, 10, 10.0, True),    # exactly at the limit passes
    ("<=", 7, 50, 14.0, True),    # at the limit, where floats give 14.000000000000002
    ("<=", 2, 10, 10.0, False),
    (">=", 9, 10, 90.0, True),    # exactly at a floor passes (EC-SEC-03, EC-REQ-14)
    (">=", 8, 10, 90.0, False),
    ("<=", 0, 25, 0.0, True),     # measured zero meets a 0% ceiling
    (">=", 0, 25, 0.0, True),
    ("<=", 1, 30, 3.3333, False), # 3.3333...% is above 3.3333
    ("<=", 1, 30, 3.34, True),
    ("<=", 1, 3, 33.33, False),
])
def test_meets_limit_both_operators(op, num, den, limit, expected) -> None:
    assert _sec(num, den, op, limit).meets_limit is expected


def test_at_limit_float_trap() -> None:
    assert 7 / 50 * 100 > 14.0  # the reason for exact arithmetic
    assert 29 / 50 * 100 < 58.0
    assert _sec(7, 50, "<=", 14.0).meets_limit is True
    assert _sec(29, 50, ">=", 58.0).meets_limit is True


def test_zero_rate_is_confirmed_zero() -> None:
    s = _sec(0, 25)
    assert (s.rate_pct, s.status, s.meets_limit) == (0.0, Status.CONFIRMED, True)


def test_rounding_is_for_output_only() -> None:
    s = _sec(1, 30)
    assert calc.r2(s.rate_pct) == 3.33
    assert s.rate == Fraction(10, 3)


def test_tolerance_numerator() -> None:
    assert _sec(4, 23, "<=", 6.0).tolerance_numerator == 1     # 1/23 = 4.3% passes, 2/23 = 8.7% fails
    assert _sec(18, 20, ">=", 90.0).tolerance_numerator == 18  # needs 18 of 20


def test_secondary_with_numerator_sensitivity() -> None:
    after = _sec(1, 25).with_numerator(3)
    assert (after.rate_pct, after.meets_limit, after.denominator) == (12.0, False, 25)
    with pytest.raises(calc.CalcInputError):
        _sec(1, 25).with_numerator(26)


def test_pending_secondary_pair(ctx_for) -> None:
    ctx = ctx_for("case_01")
    pm = calc.pair_metrics(ctx.view, ctx.facts, "scope_29", "ad_12")
    assert pm.secondary.status == Status.PENDING
    assert pm.secondary.rate_pct is None and pm.secondary.meets_limit is None
    entry = pm.decision_entry()
    assert entry["secondary"]["value"] is None and entry["secondary"]["meets_limit"] is None


def test_zero_denominator_unavailable(ctx_for, store) -> None:
    ctx = ctx_for("case_01")
    d = ctx.view.deliveries(scope_id="scope_110", ad_id="ad_12")
    missing = calc.secondary_cohort(ctx.view, d, "metric_that_does_not_exist", "<=", 10)
    assert missing.status == Status.UNAVAILABLE and missing.meets_limit is None


# --- primary ---

def test_cost_per_outcome_rules() -> None:
    assert calc.cost_per_outcome(_cohort(72.0, 12)).value == 6.0
    zero = calc.cost_per_outcome(_cohort(72.0, 0))  # EC-MET-01
    assert (zero.value, zero.status) == (None, Status.UNAVAILABLE)
    assert calc.cost_per_outcome(_cohort(status=Status.PENDING)).status == Status.PENDING
    assert calc.confirmed_outcomes(_cohort(72.0, 0)).value == 0.0


def test_per_100_spend_and_outcomes_per_dollar() -> None:
    c = _cohort(80.0, 19)
    assert calc.outcomes_per_dollar(c, scale=100).value == pytest.approx(23.75)
    assert calc.outcomes_per_dollar(c).value == pytest.approx(0.2375)
    assert calc.outcomes_per_dollar(_cohort(0.0, 3)).status == Status.UNAVAILABLE


def test_net_value_formula_and_incentive() -> None:
    c = _cohort(58.0, 19)
    assert calc.net_value(c, ValueBasis(26.0, 0.0, "request")).value == 436.0  # gold case_12
    assert calc.net_value(c, ValueBasis(26.0, 2.5, "request")).value == 436.0 - 19 * 2.5  # EC-REQ-04
    assert calc.net_value_per_dollar(_cohort(61.0, 15), ValueBasis(26.0, 0.0, "request")).value == pytest.approx(329 / 61)
    missing = calc.net_value(c, ValueBasis(None, 0.0, "none"))  # EC-REQ-01
    assert (missing.value, missing.status) == (None, Status.UNAVAILABLE)


def test_net_value_missing_value(ctx_for) -> None:
    # A net_value request with a blank outcome_value_usd and no extracted value terms.
    ctx = ctx_for("case_12", outcome_value_usd=None)
    pm = calc.pair_metrics(ctx.view, ctx.facts, "scope_101", "ad_53")
    assert pm.objective_value.status == Status.UNAVAILABLE


def test_value_terms_respect_the_cutoff(ctx_for) -> None:
    as_of = date(2026, 12, 16)
    term = lambda v, pub, eff: ValueTerm(ad_id="ad_53", value_usd=v, published_on=pub, effective_on=eff)
    facts = RequestFacts(value_terms=(term(20.0, date(2026, 12, 1), date(2026, 12, 1)),
                                      term(30.0, date(2026, 12, 15), date(2026, 12, 15)),
                                      term(99.0, date(2026, 12, 15), date(2026, 12, 20))))  # effective later
    ctx = ctx_for("case_12", facts=facts, outcome_value_usd=None, as_of=as_of.isoformat())
    basis = calc.value_basis(ctx.view, facts, ["ad_53"])
    assert (basis.value_usd, basis.source) == (30.0, "value_term")
    assert calc.value_basis(ctx.view, facts, ["ad_53", "ad_52"]).value_usd is None


def test_pooled_ad_across_scopes(ctx_for) -> None:
    ctx = ctx_for("case_01")
    rows = ctx.view.deliveries(ad_id="ad_13")  # deliveries 01 and 03, both settled
    c = calc.primary_cohort(ctx.view, rows, ORDERS)
    assert c.status == Status.CONFIRMED and c.pooled
    assert (c.settled_spend, c.settled_outcomes) == (162.0, 27)


def test_pooling_rules() -> None:
    from agent.models import Delivery, OutcomeSnapshot

    class FakeView:
        def __init__(self, snaps):
            self.snaps = snaps

        def outcome(self, delivery_id, event):
            return self.snaps[delivery_id]

    def deliv(i, spend):
        return Delivery(delivery_id=f"d{i}", scope_id="s", ad_id="a", delivery_date=date(2026, 1, 1),
                        impressions=1, clicks=0, interactions=None, video_starts=None, spend_usd=spend)

    def snap(i, count, definition=None, status=Status.CONFIRMED):
        return OutcomeSnapshot(delivery_id=f"d{i}", event="e", status=status, report_id=f"r{i}",
                               count=count, measurement_definition=definition)

    ds = [deliv(1, 10.0), deliv(2, 20.0)]
    same = calc.primary_cohort(FakeView({"d1": snap(1, 2, "A"), "d2": snap(2, 3, "A")}), ds, "e")
    assert (same.status, same.settled_spend, same.settled_outcomes, same.pooled) == (Status.CONFIRMED, 30.0, 5, True)
    unspecified = calc.primary_cohort(FakeView({"d1": snap(1, 2, None), "d2": snap(2, 3, "A")}), ds, "e")
    assert unspecified.status == Status.CONFIRMED
    mismatch = calc.primary_cohort(FakeView({"d1": snap(1, 2, "A"), "d2": snap(2, 3, "B")}), ds, "e")  # EC-MET-03
    assert mismatch.status == Status.UNAVAILABLE and "definition_mismatch" in mismatch.notes[0]
    mixed = calc.primary_cohort(FakeView({"d1": snap(1, 2), "d2": snap(2, None, status=Status.PENDING)}), ds, "e")
    assert (mixed.settled_spend, mixed.settled_outcomes) == (10.0, 2)  # Q1: unsettled spend excluded
    assert mixed.unsettled == (("d2", 20.0, Status.PENDING),)
    pending = calc.primary_cohort(FakeView({"d1": snap(1, None, status=Status.PENDING),
                                            "d2": snap(2, None, status=Status.UNAVAILABLE)}), ds, "e")
    assert pending.status == Status.PENDING


# --- caps (Q3, Q8) ---

def test_capacity_cap(ctx_for) -> None:
    # case_01: ad-limit_01 is $55 with 12 units; Boston text costs $9 per order -> $108 capacity cap.
    ctx = ctx_for("case_01")
    caps = calc.pair_metrics(ctx.view, ctx.facts, "scope_110", "ad_12").caps
    assert caps.capacity_cap_usd == 108.0
    assert caps.ad_limit_usd == 55.0 and caps.scope_cap_usd == 70.0
    assert (caps.pair_cap_usd, caps.binding, caps.hard_stop) == (55.0, "ad_limit", False)


def test_hard_stop_caps(ctx_for) -> None:
    ctx = ctx_for("case_557")
    caps = calc.pair_caps(ctx.view, "scope_1017", "ad_50", None)
    assert caps.hard_stop and caps.pair_cap_usd == 0.0
    assert [u.limit_id for u in caps.upcoming_limits] == ["ad-limit_430"]


def test_null_scope_cap_means_uncapped(ctx_for, store) -> None:
    for req in store.requests.values():
        scope = next((s for s in store.scopes_by_case[req.case_id] if s.eligible and s.max_spend_usd is None), None)
        if scope is None:
            continue
        ctx = ctx_for(req.case_id)
        ads = {d.ad_id for d in ctx.view.deliveries(scope_id=scope.scope_id)}
        for ad in ads:
            caps = calc.pair_caps(ctx.view, scope.scope_id, ad, None)
            if caps.current_limit is None:
                assert caps.pair_cap_usd is None and caps.binding is None
                return
    pytest.skip("no uncapped eligible pair without an ad limit")


# --- block projection (EC-REQ-15) ---

def test_block_projection_rounds_down() -> None:
    v = calc.project_block(_cohort(72.0, 12), 125.0)  # 125 / 72 * 12 = 20.83
    assert (v.value, v.status) == (20.0, Status.PROJECTED)
    assert calc.project_block(_cohort(status=Status.PENDING), 125.0).status == Status.PENDING
    assert calc.project_block(_cohort(72.0, 12), 72.0).value == 12.0  # exact, no float shortfall


# --- tools ---

def test_compute_metrics_tool_pair(ctx_for) -> None:
    ctx = ctx_for("case_01")
    r = compute_metrics(ctx, ad_id="ad_12", scope_id="scope_110")
    assert r["result_id"] == "calc_01"
    assert r["decision_entry"]["primary"] == {"name": "cost_per_outcome", "value": 9.0, "unit": "USD", "status": "confirmed"}
    assert r["caps"]["pair_cap_usd"] == 55.0 and r["caps"]["current_ad_limit"]["limit_id"] == "ad-limit_01"
    sec = next(m for m in r["metrics"] if m["name"] == "seven_day_uninstall_rate")
    assert (sec["numerator"], sec["denominator"], sec["meets_limit"], sec["cushion_pp"]) == (1, 25, True, 6.0)
    assert "secondary-report_02" in sec["sources"]
    assert json.loads(json.dumps(r)) == r
    again = compute_metrics(ctx, ad_id="ad_12", scope_id="scope_110")
    assert again["result_id"] == "calc_01" and len(ctx.ledger) == 1  # same request, same ID
    assert compute_metrics(ctx, ad_id="ad_13", scope_id="scope_110")["result_id"] == "calc_02"


def test_compute_metrics_tool_errors(ctx_for) -> None:
    ctx = ctx_for("case_01")
    assert compute_metrics(ctx)["error"]["code"] == "bad_input"
    assert compute_metrics(ctx, ad_id="ad_12", metrics=["vibes"])["error"]["code"] == "bad_input"
    assert compute_metrics(ctx, delivery_ids=["delivery_1000"])["error"]["code"] == "not_visible"
    assert compute_metrics(ctx, scope_id="scope_1017")["error"]["code"] == "not_visible"
    assert len(ctx.ledger) == 0


def test_null_video_starts_never_zero(ctx_for) -> None:
    # EC-MET-09: a text ad has no video starts; nothing turns the null into 0.
    ctx = ctx_for("case_01")
    assert ctx.view.delivery("delivery_02").video_starts is None
    r = compute_metrics(ctx, delivery_ids=["delivery_02"], metrics=["ctr", "funnel"])
    assert r["metrics"][0]["status"] == "confirmed"
    assert all(step["event"] != "video_starts" for step in r["metrics"][1]["steps"])


def test_sensitivity_tool(ctx_for) -> None:
    ctx = ctx_for("case_27")  # "dollar impact if one credited order were reversed"
    r = sensitivity(ctx, ad_id="ad_124", scope_id="scope_26", change="outcomes", delta=-1)
    assert r["difference"]["net_value"] == -42.0  # gold: "$42 at stake"
    sec = sensitivity(ctx_for("case_01"), ad_id="ad_12", scope_id="scope_110", change="secondary_numerator", delta=2)
    assert (sec["after"]["value"], sec["after"]["meets_limit"]) == (12.0, False)
    assert sensitivity(ctx, ad_id="ad_124", scope_id="scope_26", change="mood", delta=1)["error"]["code"] == "bad_input"


def test_project_block_tool(ctx_for) -> None:
    r = project_block(ctx_for("case_01"), ad_id="ad_12", scope_id="scope_110", block_usd=125)
    assert r["projection"]["value"] == 13.0 and r["projection"]["status"] == "projected"  # 125/72*8 = 13.9


def test_every_pair_of_every_request_computes(store) -> None:
    """Plan P2 analogue of the P1 sweep: every tool on every delivered pair, no errors."""
    from collections import Counter

    from agent.context import CaseContext
    from agent.guardrails import check_plan, errors
    from agent.models import Plan
    from agent.tools.calc_tools import compute_metrics, project_block

    seen = Counter()
    for req in store.requests.values():
        ctx = CaseContext.build(store, req)
        pairs = sorted({(d.ad_id, d.scope_id) for d in ctx.view.deliveries()})
        for ad, scope in pairs:
            r = compute_metrics(ctx, ad_id=ad, scope_id=scope)
            assert "error" not in r, (req.case_id, ad, scope, r)
            assert json.loads(json.dumps(r)) == r
            seen[r["decision_entry"]["primary"]["status"]] += 1
            assert "error" not in project_block(ctx, ad_id=ad, scope_id=scope, block_usd=req.budget_usd)
        # An empty plan is always valid; only coverage warnings come back.
        assert errors(check_plan(Plan(rationale="x"), ctx.view, ctx.facts)) == [], req.case_id
    assert seen["confirmed"] > 1000 and set(seen) <= {"confirmed", "pending", "unavailable"}
