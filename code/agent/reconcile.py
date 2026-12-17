"""Reconcile and validate a submitted plan (architecture §6D, implementation-plan P5).

1. **Numbers.** Every decision-metric entry must equal the ``decision_entry`` of a
   ``compute_metrics`` result for the same pair, and every feasibility figure on a proposed
   test must equal an ``estimate_test`` result whose ``rollout_total_usd`` is the plan's
   allocation total, within ±0.005 after rounding to 2 decimals. The matching result IDs are
   added to ``calc_result_ids`` (an uncited but matching result is accepted, so a model that
   forgets the list is not sent back for that alone). An ID that is not in the ledger fails.
2. **Rules.** ``check_plan`` errors (hard limits, directives, unknown source IDs, missing
   feasibility). Warnings are returned but do not block.
3. **Last resort.** ``last_resort_cut`` runs after the correction rounds. It drops or trims
   what breaks a hard limit and empties the allocations if a rule still fails. It never adds
   or picks an ad.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from agent import calc
from agent.context import CaseContext
from agent.guardrails import MONEY_EPS, Violation, check_plan
from agent.models import (
    FEASIBILITY_FIELDS, TIMING_FIELDS, AnalyzedComparison, DecisionMetric, Plan, ProposedComparison, Status,
)

_FEASIBILITY_KEYS = (
    "estimated_cost_usd", "available_for_test_usd", "fits_budget", "fits_deadline",
    "per_arm_affordable_usd", "shortfall_usd", "shortfall_per_arm_usd",
)


@dataclass
class Review:
    plan: Plan
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_result(self) -> dict[str, Any]:
        if self.ok:
            return {"status": "OK", "warnings": self.warnings}
        return {"status": "violations", "errors": self.errors, "warnings": self.warnings}


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    return round(float(value), 2)


def _same(expected: Any, actual: Any) -> bool:
    if isinstance(expected, bool) or isinstance(actual, bool) or expected is None or actual is None:
        return expected == actual
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return abs(_num(expected) - _num(actual)) <= MONEY_EPS  # type: ignore[operator]
    return str(expected) == str(actual)


def _pair_results(ctx: CaseContext) -> dict[tuple[str, str], list[tuple[str, dict[str, Any]]]]:
    pairs: dict[tuple[str, str], list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for result in ctx.ledger.results():
        entry = result.output.get("decision_entry")
        if result.kind == "compute_metrics" and entry:
            pairs[(entry["ad_variant_id"], entry["scope"]["scope_id"])].append((result.result_id, entry))
    return pairs


def _metric_mismatches(expected: dict[str, Any], metric: DecisionMetric) -> list[str]:
    actual = metric.model_dump(mode="json")
    out = []
    for part, keys in (("primary", ("name", "value", "unit", "status")),
                       ("secondary", ("name", "value", "status", "operator", "limit", "meets_limit"))):
        for key in keys:
            want, got = expected[part].get(key), actual[part].get(key)
            if not _same(want, got):
                out.append(f"{part}.{key} is {got!r}, expected {want!r}")
    for key in ("spend_usd", "qualifying_outcomes"):
        if key in actual and not _same(expected.get(key), actual[key]):
            out.append(f"{key} is {actual[key]!r}, expected {expected.get(key)!r}")
    return out


def _check_numbers(plan: Plan, ctx: CaseContext, cited: list[str],
                   canonical: dict[tuple[str, str], dict[str, Any]] | None = None) -> list[str]:
    errors = [f"calc_result_ids lists {rid!r}, which no calculator call returned"
              for rid in plan.calc_result_ids if rid not in ctx.ledger]
    pairs = _pair_results(ctx)
    for metric in plan.decision_metrics:
        pair = (metric.ad_variant_id, metric.scope.scope_id)
        found = pairs.get(pair)
        if not found:
            errors.append(f"decision_metrics {pair[0]} in {pair[1]}: no compute_metrics result for this pair; "
                          f"call compute_metrics(ad_id, scope_id) and copy its decision_entry")
            continue
        rid, expected = found[-1]
        problems = _metric_mismatches(expected, metric)
        if problems:
            errors.append(f"decision_metrics {pair[0]} in {pair[1]} does not match {rid}: " + "; ".join(problems))
        else:
            cited.append(rid)
            if canonical is not None:
                canonical[pair] = expected

    total = sum(a.allocation_usd for a in plan.allocations)
    estimates = [r for r in ctx.ledger.results() if r.kind == "estimate_test"]
    for comp in plan.comparisons:
        if not isinstance(comp, ProposedComparison):
            continue
        given = {k: getattr(comp, k) for k in _FEASIBILITY_KEYS if getattr(comp, k) is not None}
        if not given:
            continue
        label = " vs ".join(comp.arms) or "proposed test"
        if not estimates:
            errors.append(f"proposed test {label!r} reports {sorted(given)} but estimate_test was never called")
            continue
        matching = [r for r in estimates
                    if _same(r.inputs.get("rollout_total_usd"), total)
                    and all(_same(r.output.get(k), v) for k, v in given.items())]
        if matching:
            cited.append(matching[-1].result_id)
            continue
        same_rollout = [r for r in estimates if _same(r.inputs.get("rollout_total_usd"), total)]
        if same_rollout:
            # An estimate for this rollout exists (the ledger may have returned it again): point at it.
            hit = same_rollout[-1]
            want = {k: hit.output.get(k) for k in given}
            errors.append(f"proposed test {label!r}: for the plan's rollout of {total:g}, {hit.result_id} gives "
                          f"{want}; the plan says {given}. Copy {hit.result_id}'s figures")
            continue
        last = estimates[-1]
        errors.append(f"proposed test {label!r}: the last estimate_test ({last.result_id}) used "
                      f"rollout_total_usd={last.inputs.get('rollout_total_usd')}, but the plan allocates "
                      f"{total:g}; call estimate_test again with rollout_total_usd={total:g}")
    return errors


def _say(v: Violation) -> str:
    return f"{v.code}: {v.message}"


def review(plan: Plan, ctx: CaseContext) -> Review:
    """Numbers and rules. The returned plan carries the matched calculator result IDs."""
    cited: list[str] = []
    canonical: dict[tuple[str, str], dict[str, Any]] = {}
    errors = _check_numbers(plan, ctx, cited, canonical)
    ids = list(dict.fromkeys([*plan.calc_result_ids, *cited]))
    # A matched entry is replaced by the calculator's own, so a stray extra field the model
    # added (a numerator it worked out itself, say) never reaches the row.
    metrics = [DecisionMetric.model_validate(canonical[(m.ad_variant_id, m.scope.scope_id)])
               if (m.ad_variant_id, m.scope.scope_id) in canonical else m for m in plan.decision_metrics]
    plan = plan.model_copy(update={"calc_result_ids": ids, "decision_metrics": metrics})
    violations = check_plan(plan, ctx.view, ctx.facts)
    errors += [_say(v) for v in violations if v.severity == "error"]
    warnings = [_say(v) for v in violations if v.severity == "warning"]
    return Review(plan=plan, errors=errors, warnings=warnings)


# --- last resort ---------------------------------------------------------------------------


def last_resort_cut(plan: Plan, ctx: CaseContext) -> tuple[Plan, list[str]]:
    """Drop or trim whatever still breaks a hard limit. Never adds or chooses an ad."""
    view, req, notes = ctx.view, ctx.request, []
    with view.unrecorded():
        allowed = set(view.seen_ids) | {req.case_id, req.campaign_id}
        delivered = {(d.ad_id, d.scope_id) for d in view.deliveries()
                     if view.store.scopes[d.scope_id].eligible}

        metrics = []
        for m in plan.decision_metrics:
            pair = (m.ad_variant_id, m.scope.scope_id)
            if pair not in delivered or any((x.ad_variant_id, x.scope.scope_id) == pair for x in metrics):
                notes.append(f"cut: dropped decision metric for {pair[0]} in {pair[1]}")
                continue
            entry = calc.pair_metrics(view, ctx.facts, pair[1], pair[0]).decision_entry()
            metrics.append(DecisionMetric.model_validate(entry))

        refs = [r for r in plan.evidence_refs if r.source_id in allowed]
        if len(refs) < len(plan.evidence_refs):
            notes.append(f"cut: dropped {len(plan.evidence_refs) - len(refs)} evidence refs with unknown IDs")
        recs = [c if c.source_id is None or c.source_id in allowed else c.model_copy(update={"source_id": None})
                for c in plan.creative_recommendations]
        comps = []
        for comp in plan.comparisons:
            if isinstance(comp, AnalyzedComparison):
                real = {a.arm_id for a in view.ab_arms(comp.comparison_id)}
                if not real or comp.comparison_id not in allowed or not set(comp.arms) <= real:
                    notes.append(f"cut: dropped analyzed comparison {comp.comparison_id}")
                    continue
            comps.append(comp)

        allocs = _cut_allocations(plan, ctx, notes)

    cut = plan.model_copy(update={
        "allocations": allocs, "decision_metrics": metrics, "evidence_refs": refs,
        "creative_recommendations": recs, "comparisons": comps, "unallocated_budget_usd": None,
    })
    remaining = [v for v in check_plan(cut, view, ctx.facts) if v.severity == "error"]
    if remaining and cut.allocations:
        notes.append("cut: rules still failed (" + ", ".join(sorted({v.code for v in remaining}))
                     + "); allocations emptied")
        cut = cut.model_copy(update={"allocations": []})
    return _refresh_tests(cut, ctx, notes), notes


def _refresh_tests(plan: Plan, ctx: CaseContext, notes: list[str]) -> Plan:
    """After a cut changes the allocations, a proposed test's cost figures still describe the old
    rollout. Recompute them with the same ``estimate_test`` inputs and the new rollout total."""
    from agent.tools.calc_tools import estimate_test

    total = float(sum(a.allocation_usd for a in plan.allocations))
    runs = [r for r in ctx.ledger.results() if r.kind == "estimate_test"]
    comps, fresh_ids = [], []
    for comp in plan.comparisons:
        if not isinstance(comp, ProposedComparison) or comp.estimated_cost_usd is None:
            comps.append(comp)
            continue
        source = next((r for r in reversed(runs)
                       if r.output.get("estimated_cost_usd") == comp.estimated_cost_usd), None)
        if source is None or source.inputs.get("rollout_total_usd") == total:
            comps.append(comp)
            continue
        args = {k: v for k, v in source.inputs.items() if v is not None}
        args["rollout_total_usd"] = total
        fresh = estimate_test(ctx, **args)
        if "error" in fresh:
            comps.append(comp)
            continue
        # Only the figures: ``arms`` in the tool output is a count, in the comparison a list of names.
        update = {k: fresh.get(k) for k in (*FEASIBILITY_FIELDS, *TIMING_FIELDS)
                  if k in comp.model_fields and k in fresh and (getattr(comp, k) is not None or k in FEASIBILITY_FIELDS)}
        comps.append(comp.model_copy(update=update))
        fresh_ids.append(fresh["result_id"])
        notes.append(f"cut: test figures recomputed for a rollout of ${total:g} ({fresh['result_id']})")
    if not fresh_ids:
        return plan
    ids = list(dict.fromkeys([*plan.calc_result_ids, *fresh_ids]))
    return plan.model_copy(update={"comparisons": comps, "calc_result_ids": ids})


def _cut_allocations(plan: Plan, ctx: CaseContext, notes: list[str]) -> list:
    view, req = ctx.view, ctx.request
    kept, seen = [], set()
    for a in plan.allocations:
        ad, scope_id = a.ad_variant_id, a.scope.scope_id
        why = None
        creative = view.store.creatives.get(ad)
        if (ad, scope_id) in seen:
            why = "duplicate pair"
        elif creative is None or creative.campaign_id != req.campaign_id or creative.ad_source != "campaign":
            why = "not a campaign ad"
        elif not view.is_client_scope(scope_id) or not view.store.scopes[scope_id].eligible:
            why = "scope not eligible for this case"
        if why is None:
            pm = calc.pair_metrics(view, ctx.facts, scope_id, ad)
            sec = pm.secondary
            if pm.caps.hard_stop:
                why = "hard stop"
            elif not pm.deliveries or pm.objective_value.status != Status.CONFIRMED:
                why = "primary metric not confirmed"
            elif sec.status != Status.CONFIRMED or sec.meets_limit is not True:
                why = "secondary metric not confirmed or misses the limit"
        if why is not None:
            notes.append(f"cut: dropped {ad} in {scope_id} ({why})")
            continue
        seen.add((ad, scope_id))
        amount = float(math.floor(a.allocation_usd + 1e-9))
        for cap in (pm.caps.ad_limit_usd, pm.caps.capacity_cap_usd):
            if cap is not None and amount > cap:
                notes.append(f"cut: {ad} in {scope_id} trimmed from {amount:g} to {math.floor(cap)}")
                amount = float(math.floor(cap))
        if amount > 0:
            kept.append(a.model_copy(update={"allocation_usd": amount}))

    totals: dict[str, float] = defaultdict(float)
    for a in kept:
        totals[a.scope.scope_id] += a.allocation_usd
    for scope_id, total in totals.items():
        cap = view.store.scopes[scope_id].max_spend_usd
        if cap:
            kept = _trim_from_end(kept, total - cap, lambda x, s=scope_id: x.scope.scope_id == s,
                                  f"over the {scope_id} cap", notes)
    spent = sum(a.allocation_usd for a in kept)
    reserve = ctx.facts.directives.reserve_usd or 0.0
    over = spent - (req.budget_usd - reserve)
    if over > MONEY_EPS:
        kept = _trim_from_end(kept, over, lambda x: True, "over the budget less any reserve", notes)
    return kept


def _trim_from_end(allocs: list, excess: float, applies, why: str, notes: list[str]) -> list:
    out = list(allocs)
    for i in range(len(out) - 1, -1, -1):
        if excess <= MONEY_EPS:
            break
        if not applies(out[i]):
            continue
        cut = min(out[i].allocation_usd, float(math.ceil(excess - 1e-9)))
        notes.append(f"cut: {out[i].ad_variant_id} in {out[i].scope.scope_id} reduced by {cut:g} ({why})")
        excess -= cut
        out[i] = out[i].model_copy(update={"allocation_usd": out[i].allocation_usd - cut})
    return [a for a in out if a.allocation_usd > 0]
