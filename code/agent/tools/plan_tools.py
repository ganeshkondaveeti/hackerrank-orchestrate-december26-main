"""``check_plan`` and ``submit_plan`` (implementation-plan P5).

``check_plan`` runs the same review that a submission gets: the hard limits from
``agent.guardrails`` plus the number reconciliation from ``agent.reconcile``. It returns
``OK`` or the errors and warnings. ``submit_plan`` only acknowledges here; the agent loop
reads the submitted plan, reviews it and either ends the loop or returns the corrections as
this call's result.
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from agent.models import Plan

if TYPE_CHECKING:
    from agent.context import CaseContext


class PlanInputError(ValueError):
    """The plan argument does not fit the output contract."""


def _normalize(raw: dict[str, Any]) -> dict[str, Any]:
    """Fill contract fields that are required but nullable when the model left them out.

    Gemini drops null-valued fields from function arguments, so a pending metric arrives
    without ``value`` or ``meets_limit`` and a proposed test without ``comparison_id``.
    Missing there means null, as it does for every optional tool argument. The plan's
    ``unallocated_budget_usd`` is ignored: the row recomputes it from the allocations.
    """
    plan = copy.deepcopy(raw)
    plan.pop("unallocated_budget_usd", None)
    for metric in plan.get("decision_metrics") or []:
        if not isinstance(metric, dict):
            continue
        for part in ("primary", "secondary"):
            value = metric.get(part)
            if isinstance(value, dict):
                value.setdefault("value", None)
                if part == "secondary":
                    value.setdefault("meets_limit", None)
    for comp in plan.get("comparisons") or []:
        if isinstance(comp, dict) and comp.get("status") == "proposed":
            comp.setdefault("comparison_id", None)
    for rec in plan.get("creative_recommendations") or []:
        if isinstance(rec, dict):
            rec.setdefault("ad_variant_id", None)
    return plan


def parse_plan(raw: Any) -> Plan:
    if not isinstance(raw, dict):
        raise PlanInputError("plan must be a JSON object with the output-contract fields")
    try:
        return Plan.model_validate(_normalize(raw))
    except ValidationError as exc:
        problems = []
        for err in exc.errors()[:12]:
            where = ".".join(str(part) for part in err["loc"])
            problems.append(f"{where}: {err['msg']}")
        raise PlanInputError("the plan does not fit the output contract: " + "; ".join(problems)) from None


def check_plan(ctx: CaseContext, plan: Any) -> dict[str, Any]:
    from agent.reconcile import review

    return review(parse_plan(plan), ctx).as_result()


def submit_plan(ctx: CaseContext, plan: Any) -> dict[str, Any]:
    parse_plan(plan)
    return {"status": "received"}


PLAN_TOOLS = {"check_plan": check_plan, "submit_plan": submit_plan}
