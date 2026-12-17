"""Proposed-test cost and feasibility (§10.2, EC-TEST)."""

from __future__ import annotations

from datetime import date

import pytest

from agent import calc
from agent.calc import CalcInputError
from agent.tools.calc_tools import estimate_test as estimate_test_tool


def test_cost_and_availability_gold_case_636() -> None:
    # $25 per arm, two arms, $150 budget, $90 booked: gold reports 50 / 60 / true.
    e = calc.estimate_test(arms=2, per_arm_usd=25, budget_usd=150, rollout_total_usd=90)
    assert (e.estimated_cost_usd, e.available_for_test_usd, e.fits_budget) == (50.0, 60.0, True)
    assert e.fits_deadline is None  # no result-needed-by date, so no deadline answer
    assert e.room_after_test_usd == 10.0  # the $10 above the test that case_636 asks for


def test_shortfall_gold_case_637() -> None:
    # $120 booked leaves $30: each arm could afford $15, $10 short of the $25 minimum.
    e = calc.estimate_test(arms=2, min_per_arm_usd=25, budget_usd=150, rollout_total_usd=120)
    assert (e.estimated_cost_usd, e.available_for_test_usd, e.fits_budget) == (50.0, 30.0, False)
    assert (e.per_arm_affordable_usd, e.shortfall_per_arm_usd, e.shortfall_usd) == (15.0, 10.0, 20.0)
    assert e.room_after_test_usd == 0.0


def test_fees_are_part_of_cost_and_affordability() -> None:
    e = calc.estimate_test(arms=2, per_arm_usd=20, one_time_fees_usd=15, budget_usd=100, rollout_total_usd=50)
    assert e.estimated_cost_usd == 55.0 and not e.fits_budget
    assert e.per_arm_affordable_usd == 17.5


def test_zero_available() -> None:
    e = calc.estimate_test(arms=2, per_arm_usd=10, budget_usd=150, rollout_total_usd=150)
    assert (e.available_for_test_usd, e.fits_budget, e.per_arm_affordable_usd) == (0.0, False, 0.0)


def test_allowance() -> None:
    e = calc.estimate_test(arms=2, per_arm_usd=60, budget_usd=500, rollout_total_usd=0, testing_allowance_usd=100)
    assert not e.fits_budget and "testing allowance" in e.notes[0]


def test_price_below_minimum_does_not_fit() -> None:
    e = calc.estimate_test(arms=2, per_arm_usd=20, min_per_arm_usd=25, budget_usd=500, rollout_total_usd=0)
    assert not e.fits_budget


@pytest.mark.parametrize("delivery, settle, fits", [(3, 4, True), (4, 4, False)])
def test_deadline_counts_delivery_and_settlement(delivery, settle, fits) -> None:
    e = calc.estimate_test(arms=2, per_arm_usd=10, budget_usd=100, rollout_total_usd=0,
                           start_on=date(2026, 6, 1), delivery_days=delivery, settle_days=settle,
                           needed_by=date(2026, 6, 8))
    assert e.fits_deadline is fits
    assert e.result_ready_on == date(2026, 6, 1 + delivery + settle)


def test_bad_inputs() -> None:
    with pytest.raises(CalcInputError):
        calc.estimate_test(arms=0, per_arm_usd=10, budget_usd=100, rollout_total_usd=0)
    with pytest.raises(CalcInputError):
        calc.estimate_test(arms=2, budget_usd=100, rollout_total_usd=0)
    with pytest.raises(CalcInputError):
        calc.estimate_test(arms=2, per_arm_usd=10, budget_usd=100, rollout_total_usd=0, needed_by=date(2026, 1, 1))


def test_tool_uses_the_request_budget_and_cutoff(ctx_for) -> None:
    ctx = ctx_for("case_637")
    r = estimate_test_tool(ctx, arms=2, rollout_total_usd=120, min_per_arm_usd=25)
    assert (r["estimated_cost_usd"], r["available_for_test_usd"], r["fits_budget"]) == (50.0, 30.0, False)
    assert r["result_id"].startswith("calc_") and "fits_deadline" not in r
    dated = estimate_test_tool(ctx, arms=2, rollout_total_usd=120, per_arm_usd=25, delivery_days=2,
                               settle_days=3, needed_by="2099-01-01")
    assert dated["start_on"] == ctx.view.as_of.isoformat() and dated["fits_deadline"] is True
    assert estimate_test_tool(ctx, arms=2, rollout_total_usd=0, per_arm_usd=5, needed_by="soon")["error"]["code"] == "bad_input"
