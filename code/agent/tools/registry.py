"""Tool registry for the agent loop (architecture §7, implementation-plan P5).

Every tool has a strict JSON schema (``strict: true``, ``additionalProperties: false`` on
every object) and a description that says when to use it. The list order is fixed so the
prompt-cache prefix stays byte-stable. ``dispatch`` maps one ``tool_use`` block to its
function and returns ``(result, is_error)``; a failure never raises into the loop. It is a
coroutine because ``inspect_media`` and ``analyze_ab_test`` call a model.

Anthropic strict tools accept ``anyOf`` and ``$ref`` but not length or number constraints,
and the request goes out as raw JSON, so the plan schema is cleaned here: definitions are
inlined (Gemini's JSON-schema support for ``$ref`` is less certain) and unsupported
keywords are removed. ``check_plan`` and ``submit_plan`` validate with Pydantic anyway.
"""

from __future__ import annotations

import copy
import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from agent.context import CaseContext
from agent.models import Plan
from agent.tools import plan_tools
from agent.tools.ab_tools import AB_TOOLS
from agent.tools.calc_tools import CALC_TOOLS, METRICS
from agent.tools.common import error
from agent.tools.creative_tools import CREATIVE_TOOLS
from agent.tools.data_tools import DATA_TOOLS

Kind = Literal["data", "creative", "comparison", "calc", "plan"]

# Keywords Anthropic strict tools reject, plus noise that only adds tokens.
_DROPPED_KEYWORDS = frozenset({
    "minLength", "maxLength", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
    "multipleOf", "minItems", "maxItems", "pattern", "title", "default", "discriminator",
})


@dataclass(frozen=True)
class ToolSpec:
    name: str
    kind: Kind
    description: str
    input_schema: dict[str, Any]

    def definition(self) -> dict[str, Any]:
        """The Anthropic tool shape. The Groq and Gemini translators read the same dict."""
        return {"name": self.name, "description": self.description, "strict": True,
                "input_schema": self.input_schema}


def _obj(properties: Mapping[str, Any], required: tuple[str, ...] = ()) -> dict[str, Any]:
    return {"type": "object", "properties": dict(properties), "required": list(required),
            "additionalProperties": False}


_STR = {"type": "string"}
_INT = {"type": "integer"}
_NUM = {"type": "number"}
_DATE = {"type": "string", "description": "YYYY-MM-DD"}


def _inline(schema: dict[str, Any]) -> dict[str, Any]:
    """Resolve local ``$ref``s, drop unsupported keywords, and close every object."""
    defs = schema.get("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            name = node["$ref"].rsplit("/", 1)[-1]
            merged = {**copy.deepcopy(defs[name]), **{k: v for k, v in node.items() if k != "$ref"}}
            return walk(merged)
        out = {}
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                out[key] = {name: walk(sub) for name, sub in value.items()}  # names are not keywords
            elif key not in _DROPPED_KEYWORDS and key != "$defs":
                out[key] = walk(value)
        if out.get("type") == "object":
            out["additionalProperties"] = False
            out.setdefault("properties", {})
            out.setdefault("required", [])
        return out

    return walk(schema)


def plan_schema() -> dict[str, Any]:
    return _inline(Plan.model_json_schema(mode="validation"))


def _specs() -> tuple[ToolSpec, ...]:
    plan_arg = _obj({"plan": plan_schema()}, ("plan",))
    sel = {"scope_id": {**_STR, "description": "optional: one client scope of this case"},
           "ad_id": {**_STR, "description": "optional: one ad of this campaign"}}
    return (
        ToolSpec("get_brief", "data",
                 "The campaign brief: goal, audience, qualifying outcome, total budget, testing "
                 "allowance and deadline text. Use it when the overview's brief summary is not enough.",
                 _obj({"campaign_id": _STR}, ("campaign_id",))),
        ToolSpec("list_case_scopes", "data",
                 "This case's client scopes with eligibility, the shared scope cap and every "
                 "dimension (country, region, audience, platform, channel, device, os, language, "
                 "age band). Use it to check eligibility or a market's dimensions.",
                 _obj({"case_id": _STR}, ("case_id",))),
        ToolSpec("get_ad_limits", "data",
                 "Visible per-ad spend limits and remaining capacity, each marked current, "
                 "superseded or upcoming, with hard stops flagged. Use it before funding a pair.",
                 _obj(sel)),
        ToolSpec("list_deliveries", "data",
                 "Visible delivery rows (date, impressions, clicks, spend) in this case's client "
                 "scopes, filtered by scope and/or ad.",
                 _obj(sel)),
        ToolSpec("get_outcomes", "data",
                 "Latest visible funnel and outcome snapshots for one delivery, with status "
                 "(confirmed, pending, unavailable) and the measurement definition. Use it to see "
                 "why a result is pending or how an outcome is defined.",
                 _obj({"delivery_id": _STR, "event": {**_STR, "description": "optional event name"}},
                      ("delivery_id",))),
        ToolSpec("get_secondary", "data",
                 "Latest visible numerator, denominator and window for the secondary metric of one "
                 "delivery, with status.",
                 _obj({"delivery_id": _STR, "metric": _STR}, ("delivery_id", "metric"))),
        ToolSpec("list_peer_ads", "data",
                 "Peer (competitor or benchmark) ads for the campaign, with their deliveries and the "
                 "scope fields needed to judge comparability. Peers are never funded.",
                 _obj({"campaign_id": _STR}, ("campaign_id",))),
        ToolSpec("get_creative", "creative",
                 "One ad's exact copy and CTA (null stays null), its media type (text, image, carousel, "
                 "video or missing), its files or carousel cards, and a video's length. Quote copy from "
                 "here, never paraphrase it.",
                 _obj({"ad_id": _STR}, ("ad_id",))),
        ToolSpec("get_video_segments", "creative",
                 "Segment rows of one video delivery: time range (from the start of the video), "
                 "playbacks at start and end, retention, CTA clicks and CTA clicks per 100 playbacks "
                 "at the segment's start, with segment_report_id. Use it "
                 "to choose what part of a video to change or test; fund on qualifying outcomes only.",
                 _obj({"delivery_id": _STR}, ("delivery_id",))),
        ToolSpec("inspect_media", "creative",
                 "A vision reading of an ad's media: a still image, every carousel card (numbered "
                 "card 1..n) or video frames with timestamps (scene_timeline by time range). State your "
                 "focus question; the reading is general and you answer the focus from it. Give "
                 "window_start_ms and window_end_ms for a closer look at part of a video. Audio is not "
                 "analyzed. Use it before a creative recommendation or a visual claim; a text-only or "
                 "missing file comes back without a vision reading.",
                 _obj({"ad_id": _STR, "focus": _STR,
                       "window_start_ms": {**_INT, "description": "optional, video only"},
                       "window_end_ms": {**_INT, "description": "optional, video only"}},
                      ("ad_id", "focus"))),
        ToolSpec("get_ab_test", "comparison",
                 "A completed test's visible arms: each arm's deliveries (ad, scope, date, spend, media "
                 "type), assignment method and the raw changed-element and held-fixed text. Give "
                 "comparison_id or delivery_id; give neither to list every visible test.",
                 _obj({"comparison_id": {**_STR, "description": "optional"},
                       "delivery_id": {**_STR, "description": "optional"}})),
        ToolSpec("analyze_ab_test", "comparison",
                 "Analyze a completed test: per-arm pooled primary, cost per outcome, confirmed outcomes "
                 "and secondary (with meets_limit), each with a calc result_id, plus the design read from "
                 "the arm text: varied, held_fixed, isolates_single_element with a reason, and whether "
                 "assignment was randomized. Use it for every analyzed comparison you report.",
                 _obj({"comparison_id": _STR}, ("comparison_id",))),
        ToolSpec("compute_metrics", "calc",
                 "Exact metrics with a result_id (calc_NN). For an (ad_id, scope_id) pair it also "
                 "returns caps (scope cap, current ad limit, capacity cap, pair cap, hard stop) and a "
                 "ready decision_entry to copy into decision_metrics. Call it for every delivered "
                 "pair in an eligible scope. Every number in the plan must come from a result like this.",
                 _obj({**sel,
                       "delivery_ids": {"type": "array", "items": _STR,
                                        "description": "optional: pool these deliveries instead of a pair"},
                       "metrics": {"type": "array", "items": {"type": "string", "enum": list(METRICS)},
                                   "description": "optional: default is all"}})),
        ToolSpec("compute_all_pairs", "calc",
                 "compute_metrics for every delivered (ad, scope) pair in an eligible scope, in one call. "
                 "Each pair comes back with its result_id, decision_entry, rank_value, pair_cap_usd, "
                 "scope_cap_usd, and fundable with the blockers that stop it. Call this first; use "
                 "compute_metrics for anything else.",
                 _obj({})),
        ToolSpec("sensitivity", "calc",
                 "Recompute a pair after a hypothetical change: change='secondary_numerator' with "
                 "delta more or fewer events (e.g. one more uninstall), or change='outcomes' with "
                 "delta more or fewer qualifying outcomes (e.g. -1 for one reversed order).",
                 _obj({"ad_id": _STR, "scope_id": _STR,
                       "change": {"type": "string", "enum": ["secondary_numerator", "outcomes"]},
                       "delta": _INT}, ("ad_id", "scope_id", "change", "delta"))),
        ToolSpec("project_block", "calc",
                 "Projected qualifying outcomes for a quoted all-or-nothing block: floor(block_usd / "
                 "the ad's settled historical spend x its settled outcomes), status projected. Use it "
                 "when the request defines this projection.",
                 _obj({"ad_id": _STR, "block_usd": _NUM, "scope_id": {**_STR, "description": "optional"}},
                      ("ad_id", "block_usd"))),
        ToolSpec("estimate_test", "calc",
                 "Cost and feasibility of a proposed test: estimated_cost_usd, available_for_test_usd "
                 "(budget minus the plan's allocations), fits_budget, per-arm affordability, shortfalls, "
                 "room_after_test_usd, and fits_deadline when needed_by "
                 "is given. Call it when the request prices a test or names a result-needed-by date.",
                 _obj({"arms": _INT, "rollout_total_usd": _NUM, "per_arm_usd": _NUM,
                       "one_time_fees_usd": _NUM, "min_per_arm_usd": _NUM, "start_on": _DATE,
                       "delivery_days": _INT, "settle_days": _INT, "needed_by": _DATE},
                      ("arms", "rollout_total_usd"))),
        ToolSpec("check_plan", "plan",
                 "Check a draft plan against the hard limits and the calculator results. Returns OK, "
                 "or the errors to fix and warnings to fix or justify. Call it before submit_plan.",
                 plan_arg),
        ToolSpec("submit_plan", "plan",
                 "Submit the final plan. This ends the investigation. If the plan breaks a rule, the "
                 "result lists what to fix and you submit again.",
                 copy.deepcopy(plan_arg)),
    )


SPECS: tuple[ToolSpec, ...] = _specs()
BY_NAME: Mapping[str, ToolSpec] = {spec.name: spec for spec in SPECS}


def tool_definitions() -> list[dict[str, Any]]:
    """Tool definitions in the fixed order."""
    return [spec.definition() for spec in SPECS]


def _function(spec: ToolSpec) -> Callable[..., Any]:
    if spec.kind == "data":
        return lambda ctx, **args: DATA_TOOLS[spec.name](ctx.view, **args)
    if spec.kind == "creative":
        return CREATIVE_TOOLS[spec.name]
    if spec.kind == "comparison":
        return AB_TOOLS[spec.name]
    if spec.kind == "calc":
        return CALC_TOOLS[spec.name]
    return plan_tools.PLAN_TOOLS[spec.name]


async def dispatch(ctx: CaseContext, name: str, args: Any) -> tuple[dict[str, Any], bool]:
    """Run one tool call. Returns the JSON-safe result and whether it is an error."""
    spec = BY_NAME.get(name)
    if spec is None:
        return error("unknown_tool", f"no tool named {name!r}; choose from {list(BY_NAME)}"), True
    if not isinstance(args, Mapping):
        return error("bad_input", "tool input must be a JSON object"), True
    # Optional arguments sent as null mean "not given".
    kwargs = {k: v for k, v in args.items() if v is not None}
    try:
        result = _function(spec)(ctx, **kwargs)
        if inspect.isawaitable(result):
            result = await result
    except TypeError as exc:
        return error("bad_input", f"{name}: {exc}"), True
    except plan_tools.PlanInputError as exc:
        return error("bad_plan", str(exc)), True
    return result, "error" in result
