"""Data tools exposed to the agent (architecture §7).

Each tool is a pure function ``(view, **args) -> dict``. It reads only through ``AsOfView``,
so the cutoff and case scope always apply. The result is JSON-safe with sorted keys, so
traces and response-cache keys are stable.

A request the view refuses (another case's scope, another campaign, a hidden delivery)
comes back as ``{"error": {"code": ..., "message": ...}}`` instead of raising, so the agent
can read the problem and carry on. JSON schemas are attached in the tool registry (P5).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from agent.data.asof import AsOfView
from agent.tools.common import ToolFn, error, tool

data_tool = tool

@data_tool
def get_brief(view: AsOfView, campaign_id: str) -> dict[str, Any]:
    """Goal, audience, qualifying outcome, budget, testing allowance and deadline."""
    if campaign_id != view.request.campaign_id:
        return error("other_campaign", f"campaign {campaign_id!r} is not this request's campaign")
    brief = view.brief()
    return {"brief": brief.model_dump(mode="json", exclude={"raw_markdown", "file_name"})}


@data_tool
def list_case_scopes(view: AsOfView, case_id: str) -> dict[str, Any]:
    """This case's client scopes with eligibility, scope cap and dimensions."""
    if case_id != view.request.case_id:
        return error("other_case", f"case {case_id!r} is not the case being planned")
    return {"case_id": case_id, "scopes": view.scopes()}


@data_tool
def get_ad_limits(view: AsOfView, scope_id: str | None = None, ad_id: str | None = None) -> dict[str, Any]:
    """Visible per-ad limits, each marked current, superseded or upcoming (rule Q2)."""
    limits = []
    for lim, state in view.limit_states(scope_id, ad_id):
        row = lim.model_dump(mode="json")
        row["state"] = state
        row["hard_stop"] = lim.hard_stop
        limits.append(row)
    return {"as_of": view.as_of, "limits": limits}


@data_tool
def list_deliveries(view: AsOfView, scope_id: str | None = None, ad_id: str | None = None) -> dict[str, Any]:
    """Visible delivery rows in this case's client scopes."""
    return {"as_of": view.as_of, "deliveries": view.deliveries(scope_id=scope_id, ad_id=ad_id)}


@data_tool
def get_outcomes(view: AsOfView, delivery_id: str, event: str | None = None) -> dict[str, Any]:
    """Latest visible funnel and outcome snapshots for a delivery, with status."""
    snaps = [view.outcome(delivery_id, event)] if event else view.outcomes(delivery_id)
    return {"as_of": view.as_of, "delivery_id": delivery_id, "snapshots": snaps}


@data_tool
def get_secondary(view: AsOfView, delivery_id: str, metric: str) -> dict[str, Any]:
    """Latest visible numerator, denominator and window for a secondary metric, with status."""
    return {"as_of": view.as_of, "snapshot": view.secondary(delivery_id, metric)}


@data_tool
def list_peer_ads(view: AsOfView, campaign_id: str) -> dict[str, Any]:
    """Peer ads for the campaign, with their deliveries and the scope fields used to judge
    whether a peer is comparable. Peers are benchmarks only and are never funded."""
    if campaign_id != view.request.campaign_id:
        return error("other_campaign", f"campaign {campaign_id!r} is not this request's campaign")
    peers = []
    for ad in view.peer_ads():
        deliveries = []
        for d in view.peer_deliveries(ad.ad_id):
            row = d.model_dump(mode="json")
            row["scope"] = view.scope(d.scope_id).model_dump(
                mode="json", exclude={"case_id", "eligible", "max_spend_usd"})
            deliveries.append(row)
        peers.append({"ad": ad, "deliveries": deliveries})
    return {"as_of": view.as_of, "peer_ads": peers}


DATA_TOOLS: Mapping[str, ToolFn] = {
    fn.__name__: fn for fn in (
        get_brief, list_case_scopes, get_ad_limits, list_deliveries,
        get_outcomes, get_secondary, list_peer_ads,
    )
}
