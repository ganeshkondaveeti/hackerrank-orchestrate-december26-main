"""Evaluator rules that misread scored-run wording (P9 review): the setup fee, a deadline without a
request price, copy elements and borrowed scenes on text ads, per-ad value terms, and a zero
denominator. Each test also checks that the rule still catches the mistake it is there for."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from evaluation.catalog import Catalog
from evaluation.checks import reasoning
from evaluation.checks.recompute import candidates
from evaluation.rows import OutputRow

CODE_DIR = Path(__file__).resolve().parent.parent
DATASET = CODE_DIR.parent / "dataset"
REQUESTS = DATASET / "sample_marketing_requests.csv"


@pytest.fixture(scope="module")
def catalog():
    cat = Catalog(DATASET, REQUESTS)
    yield cat
    cat.close()


def _row(**fields) -> OutputRow:
    base = dict(case_id="case_01", allocations=[], unallocated=0.0, metrics=[], creatives=[],
                comparisons=[], evidence=[], rationale="")
    base.update(fields)
    return OutputRow(**base)


def _codes(findings, level: str | None = None) -> list[str]:
    return [f.message for f in findings if f.code == "EV-R09" and (level is None or f.severity == level)]


# --- EV-R09: the one-time fee stated next to the per-arm price -----------------------------------

FEE_QUESTION = ("Assess a separate test slot using the balance after those rollout allocations. A useful "
                "comparison requires at least $27 of media per arm plus a one-time $6 setup fee.")


def test_test_price_reads_the_one_time_setup_fee(catalog) -> None:
    request = replace(catalog.request("case_01"), question=FEE_QUESTION)
    assert reasoning._test_price(request, None, []) == (27.0, 6.0, 27.0, None)


def test_feasibility_accepts_the_fee_and_still_flags_a_wrong_cost(catalog) -> None:
    request = replace(catalog.request("case_01"), question=FEE_QUESTION, budget_usd=184.0)
    alloc = [{"ad_variant_id": "ad_x", "scope": {"scope_id": "s"}, "allocation_usd": 122.0}]
    comp = {"status": "proposed", "arms": ["A", "B"], "estimated_cost_usd": 60.0,
            "available_for_test_usd": 62.0, "fits_budget": True}
    findings: list = []
    reasoning._feasibility(catalog, request, _row(allocations=alloc, comparisons=[comp]), None, findings)
    assert _codes(findings) == []
    findings = []
    wrong = dict(comp, estimated_cost_usd=54.0)  # the fee left out
    reasoning._feasibility(catalog, request, _row(allocations=alloc, comparisons=[wrong]), None, findings)
    assert any("estimated_cost_usd 54.0 != 60" in m for m in _codes(findings, "FAIL"))


# --- EV-R09: fits_deadline belongs to a stated result deadline, not to a price -------------------

DEADLINE_QUESTION = ("Price the London video experiment from the signed production note and say whether both "
                     "arms can settle by December 13.")
TIMING = {"start_on": "2026-12-10", "delivery_days": 1, "settle_days": 2, "result_needed_by": "2026-12-13"}


def _deadline_findings(catalog, comp: dict, needed: str | None = "2026-12-13") -> list:
    request = replace(catalog.request("case_01"), question=DEADLINE_QUESTION)
    trace = {"facts": {"test_pricing": None, "result_needed_by": needed}}
    findings: list = []
    reasoning._feasibility(catalog, request, _row(comparisons=[comp]), trace, findings)
    return findings


def test_fits_deadline_without_a_request_price_is_checked_from_the_tests_timing(catalog) -> None:
    comp = {"status": "proposed", "arms": ["A", "B"], "fits_deadline": True, **TIMING}
    findings = _deadline_findings(catalog, comp)
    assert _codes(findings, "FAIL") == []
    # The request asks for a price and the test gives none: a completeness warning, not a failure.
    assert any("asks for the test to be priced" in m for m in _codes(findings, "WARN"))


def test_price_ask_covers_quotes_but_not_a_timeline() -> None:
    assert reasoning._PRICE_ASK.search("Use the latest eligible enrollment roster and approved slot quotes.")
    assert reasoning._PRICE_ASK.search("Use the signed New York placement quote to price the test.")
    assert not reasoning._PRICE_ASK.search("Use the actual footage and the latest signed timeline.")


def test_fits_deadline_still_fails_when_wrong_or_without_a_deadline(catalog) -> None:
    late = {"status": "proposed", "arms": ["A", "B"], "fits_deadline": True, **dict(TIMING, settle_days=3)}
    assert any("fits_deadline True != recomputed False" in m for m in _codes(_deadline_findings(catalog, late), "FAIL"))
    comp = {"status": "proposed", "arms": ["A", "B"], "fits_deadline": True, **TIMING}
    assert any("no result-needed-by date" in m for m in _codes(_deadline_findings(catalog, comp, needed=None), "FAIL"))
    moved = dict(comp, result_needed_by="2026-12-20")
    assert any("result_needed_by 2026-12-20" in m for m in _codes(_deadline_findings(catalog, moved), "FAIL"))


def test_cost_fields_without_any_price_still_fail(catalog) -> None:
    comp = {"status": "proposed", "arms": ["A", "B"], "estimated_cost_usd": 50.0}
    assert any("states no test price" in m for m in _codes(_deadline_findings(catalog, comp), "FAIL"))


# --- EV-R11: copy elements and borrowed scenes on text ads ----------------------------------------

def _r11(catalog, item: dict) -> list[str]:
    findings: list = []
    reasoning._creative(catalog, catalog.request("case_01"), _row(creatives=[item]), None, findings)
    return [f.message for f in findings if f.code == "EV-R11"]


def test_text_ad_copy_elements_are_not_visual_claims(catalog) -> None:
    assert catalog.media_kind("ad_58") == "text"
    for element in ("Opening line", "opening destination", "Opening destination copy"):
        item = {"ad_variant_id": "ad_58", "element": element, "reference": "Open on the calendar",
                "source_id": "ad_58"}
        assert _r11(catalog, item) == [], element


def test_text_ad_visual_claims_still_fail(catalog) -> None:
    assert _r11(catalog, {"ad_variant_id": "ad_58", "element": "opening frame", "reference": "", "source_id": "ad_58"})
    assert _r11(catalog, {"ad_variant_id": "ad_58", "element": "Opening", "reference": "", "source_id": "ad_58"})
    assert _r11(catalog, {"ad_variant_id": "ad_58", "element": "caption", "reference": "00:04-00:07",
                          "source_id": "ad_58"})


def test_text_ad_may_borrow_wording_from_another_ads_scene(catalog) -> None:
    segment = catalog.segment("video-segment_462")
    owner = catalog.delivery(segment["delivery_id"])["ad_id"]
    assert owner != "ad_12" and catalog.media_kind("ad_12") == "text"
    item = {"ad_variant_id": "ad_12", "element": "caption wording", "reference": "00:04-00:07.8",
            "source_id": "video-segment_462"}
    assert _r11(catalog, item) == []


# --- Per-ad value terms (net value) ---------------------------------------------------------------

def test_per_ad_values_need_the_amount_and_ad_in_the_question(catalog) -> None:
    from evaluation.main import _per_ad_values

    question = ("The signed contribution terms published and effective on 2026-12-15 are $22 per qualifying "
                "unit for ad_09 and $25 for ad_11.")
    request = replace(catalog.request("case_01"), question=question, as_of=catalog.request("case_01").as_of)
    as_of = str(request.as_of)
    terms = [
        {"ad_id": "ad_09", "value_usd": 22.0, "published_on": as_of, "effective_on": as_of},
        {"ad_id": "ad_11", "value_usd": 25.0, "published_on": as_of, "effective_on": as_of},
        {"ad_id": "ad_77", "value_usd": 30.0, "published_on": as_of, "effective_on": as_of},  # not in the text
        {"ad_id": "ad_11", "value_usd": 99.0, "published_on": as_of, "effective_on": as_of},  # amount not in the text
        {"ad_id": "ad_09", "value_usd": 25.0, "published_on": "2999-01-01", "effective_on": "2999-01-01"},  # future
    ]
    assert _per_ad_values(terms, request) == {"ad_09": 22.0, "ad_11": 25.0}


def test_candidates_take_a_value_per_ad(catalog) -> None:
    request = replace(catalog.request("case_01"), objective="net_value", outcome_value_usd=None)
    plain = candidates(catalog, request)
    confirmed = [c for c in plain if c.qualifying_outcomes]
    assert confirmed, "case_01 needs a pair with settled outcomes"
    first = confirmed[0]
    table = {c.pair: c for c in candidates(catalog, request, value_usd={first.ad_id: 10.0})}
    got = table[first.pair]
    assert got.primary_status == "confirmed"
    expected = first.qualifying_outcomes * 10.0 - (first.spend_usd or 0) - first.qualifying_outcomes * (request.incentive_cost_usd or 0)
    assert got.primary_value == pytest.approx(expected)
    others = [c for c in table.values() if c.ad_id != first.ad_id and c.qualifying_outcomes]
    assert all(c.primary_status == "unavailable" for c in others)  # no value stated for them


# --- EV-R01: zero denominator ---------------------------------------------------------------------

def test_zero_outcome_cost_ratio_may_be_unavailable(catalog) -> None:
    request = catalog.request("case_01")
    cand = next(c for c in candidates(catalog, request) if c.primary_status == "confirmed")
    zero = replace(cand, qualifying_outcomes=0, primary_value=None)
    metric = {"ad_variant_id": zero.ad_id, "scope": {"scope_id": zero.scope_id},
              "primary": {"name": "cost_per_outcome", "value": None, "unit": "USD", "status": "unavailable"},
              "secondary": {}}
    request = replace(request, objective="cost_per_outcome")
    findings: list = []
    reasoning._metrics(request, _row(metrics=[metric]), {zero.pair: zero}, findings)
    assert not [f for f in findings if f.code == "EV-R01" and "primary status" in f.message]
    findings = []
    reasoning._metrics(request, _row(metrics=[metric]), {cand.pair: cand}, findings)  # outcomes > 0
    assert [f for f in findings if f.code == "EV-R01" and "primary status" in f.message]


# --- EV-R09: a test price stated in a cited, signed ad-limit record --------------------------------

def _record_case(catalog, as_of: str = "2026-01-27"):
    from datetime import date

    question = "Use the signed New York placement quote to price the test and decide whether both arms can report by January 31."
    return replace(catalog.request("case_01"), question=question, budget_usd=166.0, as_of=date.fromisoformat(as_of))


def test_price_from_a_cited_limit_record(catalog) -> None:
    request = _record_case(catalog)
    cited = [{"source_id": "ad-limit_10", "detail": "signed test quote"}]
    row = _row(evidence=cited)
    assert reasoning._test_price(request, None, [], catalog, row) == (22.0, 6.0, 22.0, None)
    assert reasoning._test_price(request, None, [], catalog, _row()) is None  # not cited: no price
    early = _record_case(catalog, as_of="2026-01-20")  # the record is reported on 2026-01-26
    assert reasoning._test_price(early, None, [], catalog, row) is None


def test_feasibility_from_a_cited_record_passes_and_still_catches_a_wrong_cost(catalog) -> None:
    request = _record_case(catalog)
    cited = [{"source_id": "ad-limit_10", "detail": "signed test quote"}]
    alloc = [{"ad_variant_id": "ad_x", "scope": {"scope_id": "s"}, "allocation_usd": 115.0}]
    comp = {"status": "proposed", "arms": ["A", "B"], "estimated_cost_usd": 50.0,
            "available_for_test_usd": 51.0, "fits_budget": True}
    trace = {"facts": {"test_pricing": {"per_arm_usd": 22.0, "one_time_fees_usd": 6.0, "min_per_arm_usd": 22.0}}}
    findings: list = []
    reasoning._feasibility(catalog, request, _row(allocations=alloc, comparisons=[comp], evidence=cited), trace, findings)
    assert _codes(findings, "FAIL") == [] and not [f for f in findings if f.code == "EV-T07"]
    findings = []
    wrong = dict(comp, estimated_cost_usd=44.0)  # setup fee left out
    reasoning._feasibility(catalog, request, _row(allocations=alloc, comparisons=[wrong], evidence=cited), trace, findings)
    assert any("estimated_cost_usd 44.0 != 50" in m for m in _codes(findings, "FAIL"))
