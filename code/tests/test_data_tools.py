from __future__ import annotations

import json

from agent.data.store import DataStore
from agent.tools.data_tools import DATA_TOOLS, get_ad_limits, get_brief, get_outcomes, get_secondary, list_case_scopes, list_deliveries, list_peer_ads


def _keys_sorted(value) -> bool:
    if isinstance(value, dict):
        return list(value) == sorted(value) and all(_keys_sorted(v) for v in value.values())
    if isinstance(value, list):
        return all(_keys_sorted(v) for v in value)
    return True


def test_tool_names() -> None:
    assert set(DATA_TOOLS) == {"get_brief", "list_case_scopes", "get_ad_limits", "list_deliveries",
                               "get_outcomes", "get_secondary", "list_peer_ads"}


def test_results_are_json_safe_and_sorted(view_for) -> None:
    v = view_for("case_01")
    results = [
        get_brief(v, campaign_id="campaign_03"),
        list_case_scopes(v, case_id="case_01"),
        get_ad_limits(v),
        list_deliveries(v, scope_id="scope_110"),
        get_outcomes(v, delivery_id="delivery_01"),
        get_secondary(v, delivery_id="delivery_04", metric="seven_day_uninstall_rate"),
        list_peer_ads(v, campaign_id="campaign_03"),
    ]
    for r in results:
        assert "error" not in r, r
        assert json.loads(json.dumps(r)) == r
        assert _keys_sorted(r)


def test_brief_tool(view_for) -> None:
    r = get_brief(view_for("case_01"), campaign_id="campaign_03")["brief"]
    assert "raw_markdown" not in r and r["source_id"] == "campaign_03" and r["total_budget_usd"] > 0


def test_wrong_case_or_campaign_is_an_error_result(view_for) -> None:
    v = view_for("case_01")
    assert get_brief(v, campaign_id="campaign_11")["error"]["code"] == "other_campaign"
    assert list_case_scopes(v, case_id="case_557")["error"]["code"] == "other_case"
    assert list_peer_ads(v, campaign_id="campaign_11")["error"]["code"] == "other_campaign"
    assert get_outcomes(v, delivery_id="delivery_1000")["error"]["code"] == "not_visible"
    assert list_deliveries(v, scope_id="scope_1017")["error"]["code"] == "not_visible"
    assert get_ad_limits(v, scope_id="scope_1017")["error"]["code"] == "not_visible"


def test_ad_limit_states(view_for) -> None:
    r = get_ad_limits(view_for("case_557"), scope_id="scope_1017", ad_id="ad_50")
    states = {lim["limit_id"]: (lim["state"], lim["hard_stop"]) for lim in r["limits"]}
    assert states == {"ad-limit_428": ("superseded", False), "ad-limit_429": ("current", True),
                      "ad-limit_430": ("upcoming", False)}


def test_outcomes_and_secondary_values(view_for) -> None:
    v = view_for("case_01")
    snap = get_outcomes(v, delivery_id="delivery_01", event="first_fulfilled_attributed_app_order")["snapshots"]
    assert [(s["count"], s["status"], s["source_id"]) for s in snap] == [(12, "confirmed", "outcome-report_02")]
    sec = get_secondary(v, delivery_id="delivery_04", metric="seven_day_uninstall_rate")["snapshot"]
    assert (sec["status"], sec["numerator"], sec["settles_on"]) == ("pending", None, "2026-06-08")


def test_peer_tool_lists_only_peers(store: DataStore, view_for) -> None:
    from .test_asof import _case_with_peers
    case_id = _case_with_peers(store)
    v = view_for(case_id)
    r = list_peer_ads(v, campaign_id=v.request.campaign_id)
    assert r["peer_ads"]
    for peer in r["peer_ads"]:
        assert peer["ad"]["ad_source"] == "peer"
        for d in peer["deliveries"]:
            assert "eligible" not in d["scope"] and "max_spend_usd" not in d["scope"]
