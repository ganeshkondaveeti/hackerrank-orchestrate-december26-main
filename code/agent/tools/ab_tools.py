"""Comparison tools: completed A/B tests (architecture §10.1, implementation-plan P6).

``get_ab_test`` returns the visible arms with their deliveries and the raw assignment,
changed-element and held-fixed text. ``analyze_ab_test`` adds, for each arm, pooled metrics
from the calculator (each with its own ``calc_`` result ID) and a structured reading of the
design from the ``ab_text`` model: what varied, what was held fixed, whether the test
isolates a single element and whether assignment was randomized. The model only reads the
text; every number comes from the calculator. Design readings are cached per comparison
text for the run (and on disk by the response cache), since the text is the same in every
case that can see the test.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from agent.data.store import id_key
from agent.llm.client import LLM, LLMError
from agent.llm.prompts import load_prompt
from agent.models import AbArm
from agent.tools.calc_tools import compute_metrics
from agent.tools.common import ToolFn, async_tool, error, tool

if TYPE_CHECKING:
    from agent.context import CaseContext

ROLE = "ab_text"
ARM_METRICS = ["primary", "cost_per_outcome", "confirmed_outcomes", "secondary", "ctr"]


class AbDesign(BaseModel):
    """The ``ab_text`` model's reading of a test's free text."""

    varied: list[str] = []
    held_fixed: list[str] = []
    isolates_single_element: bool | None = None
    reason: str = ""
    randomized: bool | None = None
    assignment_note: str = ""


@dataclass
class AbReader:
    """Design readings for one run, shared by every case."""

    llm: LLM | None
    _cache: dict[str, AbDesign] = field(default_factory=dict)
    _locks: dict[str, asyncio.Lock] = field(default_factory=lambda: defaultdict(asyncio.Lock))
    calls: int = 0

    async def design(self, arms: list[AbArm], case_id: str | None = None) -> AbDesign:
        text = _design_text(arms)
        if text in self._cache:
            return self._cache[text]
        async with self._locks[text]:
            if text in self._cache:
                return self._cache[text]
            if self.llm is None:
                raise LLMError("no model is configured for reading test designs")
            self.calls += 1
            messages = [{"role": "user", "content": [{"type": "text", "text": text}]}]
            design, _ = await self.llm.parse(ROLE, load_prompt("ab_text.md"), messages, AbDesign, case_id=case_id)
            self._cache[text] = design
            return design


def _design_text(arms: list[AbArm]) -> str:
    """The arms' free text, in arm order. Same text, same reading."""
    lines = []
    for arm_id, rows in _by_arm(arms).items():
        first = rows[0]
        lines.append(f"{arm_id}:\n- assignment: {first.assignment_method}\n- changed element: "
                     f"{first.changed_element}\n- held fixed: {first.held_fixed}")
    return "\n\n".join(lines)


def _by_arm(arms: list[AbArm]) -> dict[str, list[AbArm]]:
    out: dict[str, list[AbArm]] = {}
    for a in sorted(arms, key=lambda a: (id_key(a.arm_id), id_key(a.delivery_id))):
        out.setdefault(a.arm_id, []).append(a)
    return out


def _arm_rows(ctx: CaseContext, arms: list[AbArm]) -> list[dict[str, Any]]:
    view = ctx.view
    rows = []
    for arm_id, items in _by_arm(arms).items():
        deliveries = []
        for a in items:
            d = view.delivery(a.delivery_id)
            ad = view.store.creatives[d.ad_id]
            deliveries.append({"delivery_id": d.delivery_id, "ad_id": d.ad_id, "scope_id": d.scope_id,
                               "delivery_date": d.delivery_date, "spend_usd": d.spend_usd,
                               "media_type": ad.media_type.value,
                               "client_scope": view.is_client_scope(d.scope_id)})
        first = items[0]
        rows.append({"arm_id": arm_id, "deliveries": deliveries, "reported_on": first.reported_on,
                     "assignment_method": first.assignment_method,
                     "changed_element": first.changed_element, "held_fixed": first.held_fixed})
    return rows


@tool
def get_ab_test(ctx: CaseContext, comparison_id: str | None = None, delivery_id: str | None = None) -> dict[str, Any]:
    """Visible arms of one test, or of every test a delivery was part of, or a list of all tests."""
    view = ctx.view
    if comparison_id is None and delivery_id is None:
        arms = view.ab_arms()
        tests: dict[str, list[AbArm]] = {}
        for a in arms:
            tests.setdefault(a.comparison_id, []).append(a)
        return {"as_of": view.as_of, "comparisons": [
            {"comparison_id": cid, "arms": sorted({a.arm_id for a in rows}, key=id_key),
             "delivery_ids": [a.delivery_id for a in rows]}
            for cid, rows in sorted(tests.items(), key=lambda kv: id_key(kv[0]))]}
    if delivery_id is not None:
        ids = sorted({a.comparison_id for a in view.ab_arms(delivery_id=delivery_id)}, key=id_key)
        if comparison_id is not None:
            ids = [c for c in ids if c == comparison_id]
    else:
        ids = [comparison_id]
    out = []
    for cid in ids:
        arms = ctx.view.ab_arms(comparison_id=cid)
        if arms:
            out.append({"comparison_id": cid, "arms": _arm_rows(ctx, arms)})
    if not out:
        return error("not_visible", "no visible test matches; tests reported after as_of are hidden")
    return {"as_of": view.as_of, "comparisons": out}


def _brief_metrics(result: Mapping[str, Any]) -> dict[str, Any]:
    """The arm numbers a finding needs, each traceable to the calc result."""
    if "error" in result:
        return {"error": result["error"]}
    keep: dict[str, Any] = {}
    for m in result["metrics"]:
        entry = {k: m[k] for k in ("value", "unit", "status") if k in m}
        if m.get("role") == "primary":
            keep["primary"] = {"name": m["name"], **entry}
        elif "operator" in m:
            keep["secondary"] = {"name": m["name"], **entry, **{
                k: m.get(k) for k in ("numerator", "denominator", "operator", "limit", "meets_limit",
                                      "window_days")}}
        elif m["name"] in ("cost_per_outcome", "confirmed_outcomes", "ctr"):
            keep[m["name"]] = entry
    return {"result_id": result["result_id"], **keep, "cohort_status": result["cohort"]["status"],
            "notes": result.get("notes", [])}


@async_tool
async def analyze_ab_test(ctx: CaseContext, comparison_id: str) -> dict[str, Any]:
    """Per-arm pooled metrics from the calculator, and the structured design from ``ab_text``."""
    arms = ctx.view.ab_arms(comparison_id=comparison_id)
    if not arms:
        return error("not_visible", f"test {comparison_id!r} has no arm visible at the cutoff in this case")
    rows = _arm_rows(ctx, arms)
    notes: list[str] = []
    if len(rows) < 2:
        notes.append("Only one arm is visible at the cutoff: there is nothing to compare yet.")
    for row in rows:
        dids = [d["delivery_id"] for d in row["deliveries"]]
        pooled = compute_metrics(ctx, delivery_ids=dids, metrics=ARM_METRICS)
        row["metrics"] = _brief_metrics(pooled)
        if len(dids) > 1:
            row["per_delivery"] = [
                {"delivery_id": did, **_brief_metrics(compute_metrics(ctx, delivery_ids=[did], metrics=ARM_METRICS))}
                for did in dids]
    reader: AbReader | None = getattr(ctx, "ab_reader", None)
    design: dict[str, Any] | None = None
    try:
        if reader is None:
            raise LLMError("no model is configured for reading test designs")
        design = (await reader.design(arms, case_id=ctx.request.case_id)).model_dump(mode="json")
    except LLMError as exc:
        notes.append(f"Design reading unavailable ({exc}); read varied and held_fixed from the arm text.")
    req = ctx.request
    output = {"comparison_id": comparison_id, "objective": req.objective,
              "secondary": {"metric": req.secondary_metric, "operator": req.secondary_operator,
                            "limit_pct": req.secondary_limit_pct},
              "arms": rows, "design": design, "notes": notes}
    return ctx.ledger.record("analyze_ab_test", {"comparison_id": comparison_id}, output).output


AB_TOOLS: Mapping[str, ToolFn] = {"get_ab_test": get_ab_test, "analyze_ab_test": analyze_ab_test}
