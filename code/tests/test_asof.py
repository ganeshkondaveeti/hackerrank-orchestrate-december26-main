"""AsOfView cutoff rules (architecture §5.2). Fixtures are real dataset rows found during P0
profiling; the pure rules are also checked on synthetic rows."""

from __future__ import annotations

from datetime import date

import pytest

from agent.data.asof import (
    AsOfView, NotVisible, outcome_status, secondary_status, select_current_limit,
    stated_window_days,
)
from agent.data.store import DataStore
from agent.models import AdLimit, LimitState, OutcomeReport, SecondaryReport, Status

D = date.fromisoformat
UNINSTALLS = "seven_day_uninstall_rate"
ORDERS = "first_fulfilled_attributed_app_order"


# --- case_01 numbers (plan P1) ---

def test_case_01_boston_numbers(view_for) -> None:
    v = view_for("case_01")
    video, text = v.delivery("delivery_01"), v.delivery("delivery_02")
    assert (video.ad_id, video.scope_id, video.spend_usd) == ("ad_13", "scope_110", 72.0)
    assert (text.ad_id, text.scope_id, text.spend_usd) == ("ad_12", "scope_110", 72.0)
    assert v.outcome("delivery_01", ORDERS).count == 12
    assert v.outcome("delivery_02", ORDERS).count == 8
    s1, s2 = v.secondary("delivery_01", UNINSTALLS), v.secondary("delivery_02", UNINSTALLS)
    assert (s1.numerator, s1.denominator, s1.status) == (3, 25, Status.CONFIRMED)
    assert (s2.numerator, s2.denominator, s2.status) == (1, 25, Status.CONFIRMED)
    assert v.creative("ad_13").media_type == "video"


# --- snapshots (EC-ASOF-01 to EC-ASOF-03, EC-ASOF-05, EC-ASOF-08) ---

def test_latest_snapshot(view_for) -> None:
    event = "verified_first_sandbox_campaign_published"
    # Two snapshots: 140 on 08-20, then a restated 70 on 08-28.
    assert view_for("case_247", "2026-08-28").outcome("delivery_1000", event).count == 70
    assert view_for("case_247", "2026-08-28").outcome("delivery_1000", event).report_id == "outcome-report_2059"


def test_future_hidden(view_for) -> None:
    event = "verified_first_sandbox_campaign_published"
    v = view_for("case_247")  # as_of 08-27: the 08-28 restatement is not visible yet
    snap = v.outcome("delivery_1000", event)
    assert (snap.count, snap.report_id) == (140, "outcome-report_2056")
    assert [s.report_id for s in v.outcome_history("delivery_1000", event)] == ["outcome-report_2056"]
    assert "outcome-report_2059" not in v.seen_ids


def test_pending_supersedes(view_for) -> None:
    event = "fulfilled_featured_multipack_order"
    early = view_for("case_253", "2026-12-14").outcome("delivery_1003", event)
    assert (early.status, early.count, early.settles_on) == (Status.PENDING, None, D("2026-12-15"))
    late = view_for("case_253").outcome("delivery_1003", event)  # as_of 12-16
    assert (late.status, late.count) == (Status.CONFIRMED, 22)


def test_pending_latest_wins_over_earlier_count() -> None:
    # EC-ASOF-02: rows come in reported order, so the pending row is the latest.
    pending = OutcomeReport(report_id="r2", delivery_id="d", event="e", stage="outcome", count=None,
                            reported_on=D("2026-01-05"), settles_on=D("2026-01-09"), measurement_definition=None)
    assert outcome_status(pending) is Status.PENDING


def test_secondary_pending_at_cutoff_then_measured_zero(view_for) -> None:
    pending = view_for("case_01").secondary("delivery_04", UNINSTALLS)
    assert (pending.status, pending.report_id, pending.numerator) == (Status.PENDING, "secondary-report_04", None)
    settled = view_for("case_01", "2026-06-08").secondary("delivery_04", UNINSTALLS)
    assert (settled.status, settled.numerator, settled.denominator) == (Status.CONFIRMED, 0, 28)


def test_boundary_inclusive(view_for) -> None:
    on_day = view_for("case_01")  # ad-limit_01 is effective and reported on as_of
    assert on_day.current_limit("scope_110", "ad_12").limit_id == "ad-limit_01"
    assert view_for("case_01", "2026-06-04").current_limit("scope_110", "ad_12") is None
    assert view_for("case_01", "2026-06-04").ad_limits() == []


def test_future_delivery(view_for) -> None:
    v = view_for("case_01", "2026-05-28")  # delivery_04 is dated 05-31
    assert "delivery_04" not in {x.delivery_id for x in v.deliveries()}
    with pytest.raises(NotVisible):
        v.delivery("delivery_04")
    with pytest.raises(NotVisible):
        v.outcome("delivery_04", ORDERS)


def test_missing_secondary(view_for) -> None:
    v = view_for("case_01")
    assert v.outcome("delivery_01", "event_that_does_not_exist").status is Status.UNAVAILABLE
    missing = v.secondary("delivery_01", "metric_that_does_not_exist")  # EC-SEC-06
    assert (missing.status, missing.report_id, missing.source_id) == (Status.UNAVAILABLE, None, None)


# --- status rules on synthetic rows ---

def _secondary(numerator, denominator, window=7, settles=None) -> SecondaryReport:
    return SecondaryReport(report_id="s", delivery_id="d", metric="m", numerator=numerator,
                           denominator=denominator, window_days=window, reported_on=D("2026-01-05"),
                           settles_on=settles)


def test_secondary_status_rules() -> None:
    assert secondary_status(None, None) is Status.UNAVAILABLE
    assert secondary_status(_secondary(None, 20, settles=D("2026-01-09")), None) is Status.PENDING
    assert secondary_status(_secondary(0, 0), None) is Status.UNAVAILABLE  # zero denominator
    assert secondary_status(_secondary(0, 20), None) is Status.CONFIRMED   # measured zero
    assert secondary_status(_secondary(2, 20, window=3), None) is Status.CONFIRMED  # no stated window


def test_partial_window() -> None:
    # EC-SEC-05 / Q7: only a stated, longer window makes a settled snapshot partial.
    assert secondary_status(_secondary(2, 20, window=3), 7) is Status.PARTIAL_WINDOW
    assert secondary_status(_secondary(2, 20, window=7), 7) is Status.CONFIRMED
    assert secondary_status(_secondary(2, 20, window=8), 7) is Status.CONFIRMED


def test_stated_window_override(view_for) -> None:
    v = view_for("case_01", stated_windows={UNINSTALLS: 14})
    assert v.secondary("delivery_01", UNINSTALLS).status is Status.PARTIAL_WINDOW


@pytest.mark.parametrize("metric, days", [
    ("seven_day_uninstall_rate", 7), ("30d_churn_rate", 30), ("two_week_return_rate", 14),
    ("return_rate_14_days", 14), ("fold8_switcher_return_rate", None),
    ("eligible_fold8_return_rate", None), ("late_gift_fulfillment_rate", None),
    ("weekday_cancel_rate", None),
])
def test_stated_window_days(metric: str, days: int | None) -> None:
    assert stated_window_days(metric) == days


def test_no_dataset_snapshot_is_partial(store: DataStore) -> None:
    """Q7 never fires on this dataset (decisions.md)."""
    for rows in store.secondary_by_delivery.values():
        for r in rows:
            assert secondary_status(r, stated_window_days(r.metric)) is not Status.PARTIAL_WINDOW


# --- limits (EC-LIM-01, EC-LIM-02, EC-LIM-04) ---

def test_limit_supersession(view_for) -> None:
    # Provisional $125 (eff 12-11), updated $0 (eff 12-16), next release $125 (eff 12-21, rep 12-17).
    v = view_for("case_557")  # as_of 12-17
    current = v.current_limit("scope_1017", "ad_50")
    assert current.limit_id == "ad-limit_429" and current.max_spend_usd == 0 and current.hard_stop
    assert [lim.limit_id for lim in v.upcoming_limits("scope_1017", "ad_50")] == ["ad-limit_430"]
    states = {lim.limit_id: s for lim, s in v.limit_states("scope_1017", "ad_50")}
    assert states == {"ad-limit_428": LimitState.SUPERSEDED, "ad-limit_429": LimitState.CURRENT,
                      "ad-limit_430": LimitState.UPCOMING}


@pytest.mark.parametrize("as_of, current, upcoming", [
    ("2026-12-10", None, []),
    ("2026-12-15", "ad-limit_428", []),
    ("2026-12-16", "ad-limit_429", []),               # next release not reported yet
    ("2026-12-17", "ad-limit_429", ["ad-limit_430"]),
    ("2026-12-21", "ad-limit_430", []),
])
def test_future_effective_not_applied(view_for, as_of, current, upcoming) -> None:
    v = view_for("case_557", as_of)
    got = v.current_limit("scope_1017", "ad_50")
    assert (got.limit_id if got else None) == current
    assert [lim.limit_id for lim in v.upcoming_limits("scope_1017", "ad_50")] == upcoming


def _limit(limit_id, cap, effective, reported) -> AdLimit:
    return AdLimit(limit_id=limit_id, scope_id="s", ad_id="a", max_spend_usd=cap, remaining_capacity=None,
                   effective_on=D(effective), reported_on=D(reported), reason="r")


def test_select_current_limit_rules() -> None:
    as_of = D("2026-03-10")
    a = _limit("l1", 100, "2026-03-01", "2026-03-01")
    lower = _limit("l2", 40, "2026-03-05", "2026-03-05")        # later effective, lower: wins
    late_report = _limit("l3", 90, "2026-03-05", "2026-03-11")  # reported after the cutoff
    future = _limit("l4", 200, "2026-03-12", "2026-03-09")      # effective after the cutoff
    assert select_current_limit([a, lower, late_report, future], as_of) == lower
    restated = _limit("l5", 60, "2026-03-05", "2026-03-08")     # same effective day, later report
    assert select_current_limit([a, lower, restated], as_of) == restated
    assert select_current_limit([future], as_of) is None
    twin = _limit("l6", 60, "2026-03-05", "2026-03-08")         # full tie: higher ID, deterministic
    assert select_current_limit([twin, restated], as_of).limit_id == "l6"
    assert select_current_limit([restated, twin], as_of).limit_id == "l6"


# --- scope and reach (EC-SCOPE-05, EC-SCOPE-07) ---

def test_scopes_belong_to_the_case(view_for, store: DataStore) -> None:
    v = view_for("case_01")
    scopes = v.scopes()
    assert {s.scope_id for s in scopes} == {s.scope_id for s in store.scopes_by_case["case_01"]}
    assert all(s.case_id == "case_01" for s in scopes)


def test_foreign_scope_refused(view_for) -> None:
    v = view_for("case_01")
    with pytest.raises(NotVisible):
        v.deliveries(scope_id="scope_1017")
    with pytest.raises(NotVisible):
        v.ad_limits(scope_id="scope_1017")
    with pytest.raises(NotVisible):
        v.delivery("delivery_1000")


def _case_with_peers(store: DataStore) -> str:
    for r in store.requests.values():
        if store.peer_ads_by_campaign.get(r.campaign_id):
            v = AsOfView(store, r)
            if v.peer_deliveries():
                return r.case_id
    pytest.skip("no request with visible peer deliveries")


def test_peer_excluded(view_for, store: DataStore) -> None:
    case_id = _case_with_peers(store)
    v = view_for(case_id)
    peer_ids = {d.delivery_id for d in v.peer_deliveries()}
    assert peer_ids and not peer_ids & {d.delivery_id for d in v.deliveries()}
    assert peer_ids <= {d.delivery_id for d in v.deliveries(include_peer=True)}
    assert all(not s.is_peer for s in v.scopes())
    for d in v.peer_deliveries():
        assert v.scope(d.scope_id).is_peer
        assert not v.is_client_scope(d.scope_id)
        assert v.creative(d.ad_id).ad_source == "peer"


def test_other_campaign_ad_refused(view_for, store: DataStore) -> None:
    v = view_for("case_01")
    other = next(c for c in store.creatives.values() if c.campaign_id != v.request.campaign_id)
    with pytest.raises(NotVisible):
        v.creative(other.ad_id)


# --- A/B arms and segments ---

def test_ab_arms_visibility(view_for) -> None:
    arms = view_for("case_01").ab_arms("ab-test_01")
    assert [(a.arm_id, a.delivery_id) for a in arms] == [("arm_01", "delivery_01"), ("arm_02", "delivery_02")]
    assert view_for("case_01", "2026-06-02").ab_arms("ab-test_01") == []  # reported 06-03
    assert [a.arm_id for a in view_for("case_01").ab_arms(delivery_id="delivery_02")] == ["arm_02"]
    assert view_for("case_01").ab_arms("ab-test_99999") == []


def test_segments_visible_and_ordered(store: DataStore) -> None:
    did, rows = next((k, v) for k, v in store.segments_by_delivery.items() if len(v) > 1)
    case_id = next(r.case_id for r in store.requests.values()
                   if store.deliveries[did].scope_id in {s.scope_id for s in store.scopes_by_case[r.case_id]})
    req = store.requests[case_id].model_copy(update={"as_of": max(s.reported_on for s in rows)})
    segs = AsOfView(store, req).segments(did)
    assert [s.segment_start_ms for s in segs] == sorted(s.segment_start_ms for s in segs)
    early = req.model_copy(update={"as_of": min(s.reported_on for s in rows).replace(day=1)})
    if early.as_of < min(s.reported_on for s in rows) and store.deliveries[did].delivery_date <= early.as_of:
        assert AsOfView(store, early).segments(did) == []


# --- seen_ids ---

def test_seen_ids_track_what_was_returned(view_for) -> None:
    v = view_for("case_01")
    assert v.seen_ids == set()
    v.secondary("delivery_04", UNINSTALLS)
    v.current_limit("scope_110", "ad_12")
    v.ab_arms("ab-test_01")
    assert {"secondary-report_04", "delivery_04", "ad-limit_01", "scope_110", "ad_12",
            "ab-test_01", "arm_01", "arm_02"} <= v.seen_ids
    assert "secondary-report_05" not in v.seen_ids  # reported after the cutoff


# --- every request (plan P1 "done when") ---

def test_every_request_runs_cleanly(store: DataStore) -> None:
    for req in store.requests.values():
        v = AsOfView(store, req)
        v.brief()
        assert v.scopes(), req.case_id
        for scope in v.scopes():
            for d in v.deliveries(scope_id=scope.scope_id):
                assert d.delivery_date <= req.as_of
                for snap in (v.outcome(d.delivery_id, req.success_event), *v.outcomes(d.delivery_id)):
                    assert snap.reported_on is None or snap.reported_on <= req.as_of
                sec = v.secondary(d.delivery_id, req.secondary_metric)
                assert sec.reported_on is None or sec.reported_on <= req.as_of
                v.segments(d.delivery_id)
                v.current_limit(scope.scope_id, d.ad_id)
        for lim in v.ad_limits():
            assert lim.reported_on <= req.as_of
        for lim in v.upcoming_limits():
            assert lim.effective_on > req.as_of
        for arm in v.ab_arms():
            assert arm.reported_on <= req.as_of
        for d in v.peer_deliveries():
            v.outcomes(d.delivery_id)
