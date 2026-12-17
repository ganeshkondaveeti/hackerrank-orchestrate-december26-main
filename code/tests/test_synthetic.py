"""P8: synthetic fixtures SYN-01..SYN-13 (evals.md section 11).

Each fixture is checked three ways: the agent's calculator reproduces it, the evaluator's
independent recomputation agrees with it pair by pair, and the plan-level expectations hold for
the evaluator's baseline planner. Built by ``scripts/build_synthetic.py``.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import date
from pathlib import Path

import pytest

from agent import calc
from agent.data.asof import AsOfView
from agent.models import RequestFacts
from evaluation.baseline import plan as baseline_plan
from evaluation.catalog import Catalog
from evaluation.checks.recompute import candidates, project_block

CODE = Path(__file__).resolve().parent.parent
DATASET = CODE.parent / "dataset"
FIXTURES = sorted((CODE / "tests" / "fixtures" / "synthetic").glob("SYN-*.json"))
REQUEST_FILES = {"sample": DATASET / "sample_marketing_requests.csv", "scored": DATASET / "marketing_requests.csv"}
COLUMNS = ("as_of", "budget_usd", "objective", "outcome_value_usd", "incentive_cost_usd", "secondary_limit_pct")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _changes(fx: dict) -> dict:
    out = {}
    for key, value in fx.get("changes", {}).items():
        if key in COLUMNS:
            out[key] = date.fromisoformat(value) if key == "as_of" else value
    return out


@pytest.fixture(scope="module")
def catalogs():
    opened = {name: Catalog(DATASET, path) for name, path in REQUEST_FILES.items()}
    yield opened
    for cat in opened.values():
        cat.close()


def test_there_are_thirteen_fixtures_and_none_uses_a_held_out_case() -> None:
    held = set(json.loads((CODE / "notes" / "split.json").read_text())["held_out"])
    ids = [_load(p)["id"] for p in FIXTURES]
    assert ids == [f"SYN-{i:02d}" for i in range(1, 14)]
    assert not {_load(p)["base_case"] for p in FIXTURES} & held


@pytest.mark.parametrize("path", [p for p in FIXTURES if "pairs" in _load(p)["expected"]], ids=lambda p: p.stem)
def test_both_implementations_agree_with_the_fixture(path, store, catalogs) -> None:
    fx = _load(path)
    facts = RequestFacts.model_validate(fx.get("facts") or {})
    req = store.requests[fx["base_case"]].model_copy(update=_changes(fx))
    windows = ({req.secondary_metric: facts.stated_secondary_window_days}
               if facts.stated_secondary_window_days else None)
    view = AsOfView(store, req, stated_windows=windows)
    cat = catalogs[fx.get("request_set", "sample")]
    ereq = dataclasses.replace(cat.request(fx["base_case"]), **_changes(fx))
    table = {c.pair: c for c in candidates(cat, ereq, stated_window=facts.stated_secondary_window_days,
                                           value_usd=ereq.outcome_value_usd)}
    for key, want in fx["expected"]["pairs"].items():
        ad, scope = key.split("/")
        entry = calc.pair_metrics(view, facts, scope, ad).decision_entry()
        assert entry["primary"]["status"] == want["primary_status"], key
        assert entry["primary"]["value"] == want["primary_value"], key
        assert entry["secondary"]["status"] == want["secondary_status"], key
        assert entry["secondary"]["meets_limit"] == want["meets_limit"], key
        cand = table[(ad, scope)]
        assert cand.primary_status == want["primary_status"], f"evaluator {key}"
        assert cand.secondary_status == want["secondary_status"], f"evaluator {key}"
        assert cand.meets_limit == want["meets_limit"], f"evaluator {key}"
        if want["primary_value"] is not None:
            assert round(cand.primary_value, 2) == want["primary_value"], f"evaluator {key}"
        assert cand.fundable == want["fundable"], f"evaluator {key}"
    for key, pinned in fx["expected"].get("hand_checked", {}).items():
        want = fx["expected"]["pairs"][key]
        if "net_value" in pinned:
            assert want["primary_value"] == pinned["net_value"]
        if "meets_limit" in pinned:
            assert want["meets_limit"] is pinned["meets_limit"]
    release = fx["expected"].get("release")
    if release:
        ad, scope = release["pair"].split("/")
        assert view.current_limit(scope, ad).limit_id == release["limit_id"]
        assert table[(ad, scope)].current_limit_id == release["limit_id"]


@pytest.mark.parametrize("fid", ["SYN-06", "SYN-07"])
def test_test_deadline(fid, store) -> None:
    fx = _load(CODE / "tests" / "fixtures" / "synthetic" / f"{fid}.json")
    t, req = fx["test"], store.requests[fx["base_case"]]
    est = calc.estimate_test(
        arms=t["arms"], budget_usd=req.budget_usd, rollout_total_usd=t["rollout_total_usd"], per_arm_usd=t["per_arm_usd"],
        one_time_fees_usd=0.0, min_per_arm_usd=None,
        testing_allowance_usd=store.briefs[req.campaign_id].testing_allowance_usd,
        start_on=date.fromisoformat(t["start_on"]), delivery_days=t["delivery_days"], settle_days=t["settle_days"],
        needed_by=date.fromisoformat(t["needed_by"]))
    assert est.fits_deadline is fx["expected"]["fits_deadline"]
    assert est.estimated_cost_usd == fx["expected"]["estimated_cost_usd"]
    assert est.available_for_test_usd == fx["expected"]["available_for_test_usd"]
    from evaluation.checks.reasoning import _deadline
    trace = {"facts": {"start_on": t["start_on"], "delivery_days": t["delivery_days"], "settle_days": t["settle_days"]}}
    assert _deadline(trace, t["needed_by"]) is fx["expected"]["fits_deadline"]


@pytest.mark.parametrize("fid", ["SYN-03", "SYN-10", "SYN-12"])
def test_the_baseline_plan_matches_the_expected_allocations(fid, catalogs) -> None:
    fx = _load(CODE / "tests" / "fixtures" / "synthetic" / f"{fid}.json")
    cat = catalogs["sample"]
    req = dataclasses.replace(cat.request(fx["base_case"]), **_changes(fx))
    table = candidates(cat, req, value_usd=req.outcome_value_usd)
    chosen = {f"{ad}/{scope}": amount for (ad, scope), amount in baseline_plan(req, table)}
    want = fx["expected"]["plan"]
    assert chosen == want["allocations"]
    assert req.budget_usd - sum(chosen.values()) == pytest.approx(want["unallocated_usd"])


def test_max_outcomes_ranks_by_outcomes_per_dollar(store, catalogs) -> None:
    fx = _load(CODE / "tests" / "fixtures" / "synthetic" / "SYN-11.json")
    a, b = fx["expected"]["ranking"]["pairs"]
    first = fx["expected"]["ranking"]["first"]
    pairs = fx["expected"]["pairs"]
    assert (a if pairs[a]["rank_value"] > pairs[b]["rank_value"] else b) == first
    cat = catalogs["sample"]
    req = dataclasses.replace(cat.request(fx["base_case"]), **_changes(fx))
    table = {f"{c.ad_id}/{c.scope_id}": c for c in candidates(cat, req)}
    assert (a if table[a].rank_value > table[b].rank_value else b) == first


def test_block_projection(store) -> None:
    fx = _load(CODE / "tests" / "fixtures" / "synthetic" / "SYN-13.json")
    block = fx["expected"]["block"]
    ad, scope = block["pair"].split("/")
    view = AsOfView(store, store.requests[fx["base_case"]])
    cohort = calc.pair_metrics(view, RequestFacts(), scope, ad).primary
    value = calc.project_block(cohort, block["block_usd"])
    assert (value.value, value.status.value) == (block["projected"], block["status"])
    projected, status = project_block(cohort.settled_spend, cohort.settled_outcomes, block["block_usd"], "confirmed")
    assert (projected, status) == (block["projected"], block["status"])
