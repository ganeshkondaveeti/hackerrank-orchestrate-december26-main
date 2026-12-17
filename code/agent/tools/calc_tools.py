"""Calculator tools (architecture §7, §8, §10.2).

Each tool takes a ``CaseContext`` and returns a JSON-safe dict with a ``result_id``
(``calc_01``, ``calc_02``, ...). The ``CalcLedger`` keeps every result for the case so that
reconciliation (P5) can check each number in the plan against the result it cites. Asking for
the same thing twice returns the same ``result_id``.

Values are reported rounded to 2 decimals in ``value`` and at full precision in ``exact``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from agent import calc
from agent.calc import CalcInputError, r2
from agent.models import Delivery, Status
from agent.tools.common import ToolFn, error, to_json, tool

if TYPE_CHECKING:
    from agent.context import CaseContext

METRICS = (
    "primary", "cost_per_outcome", "outcomes_per_dollar", "per_100_spend", "confirmed_outcomes",
    "net_value", "net_value_per_dollar", "secondary", "ctr", "funnel",
)


@dataclass(frozen=True)
class CalcResult:
    result_id: str
    kind: str
    inputs: dict[str, Any]
    output: dict[str, Any]


class CalcLedger:
    """Every calculator result of one case, by ``result_id``."""

    def __init__(self, prefix: str = "calc") -> None:
        self._prefix = prefix
        self._results: dict[str, CalcResult] = {}
        self._by_key: dict[str, str] = {}

    def record(self, kind: str, inputs: dict[str, Any], output: dict[str, Any]) -> CalcResult:
        key = json.dumps([kind, to_json(inputs)], sort_keys=True)
        if key in self._by_key:
            return self._results[self._by_key[key]]
        result_id = f"{self._prefix}_{len(self._results) + 1:02d}"
        result = CalcResult(result_id, kind, to_json(inputs), {"result_id": result_id, **to_json(output)})
        self._results[result_id] = result
        self._by_key[key] = result_id
        return result

    def get(self, result_id: str) -> CalcResult:
        return self._results[result_id]

    def __contains__(self, result_id: object) -> bool:
        return result_id in self._results

    def __len__(self) -> int:
        return len(self._results)

    def results(self) -> list[CalcResult]:
        return list(self._results.values())


def _metric(name: str, v: calc.Value, unit: str, sources: tuple[str, ...], **extra: Any) -> dict[str, Any]:
    out = {"name": name, "value": r2(v.value), "exact": v.value, "unit": unit,
           "status": v.status.value, "sources": sorted(set(sources))}
    if v.note:
        out["note"] = v.note
    out.update({k: val for k, val in extra.items() if val is not None})
    return out


def _select(ctx: CaseContext, ad_id: str | None, scope_id: str | None,
            delivery_ids: list[str] | None) -> list[Delivery]:
    view = ctx.view
    if delivery_ids:
        if ad_id or scope_id:
            raise CalcInputError("give delivery_ids, or ad_id and/or scope_id, not both")
        rows = [view.delivery(d) for d in dict.fromkeys(delivery_ids)]
    elif ad_id or scope_id:
        rows = view.deliveries(scope_id=scope_id, ad_id=ad_id)
    else:
        raise CalcInputError("give ad_id and/or scope_id, or delivery_ids")
    if not rows:
        raise CalcInputError("no visible deliveries match the selection")
    return rows


def _secondary_metric(sec: calc.SecondaryCohort, delivery_ids: tuple[str, ...]) -> dict[str, Any]:
    v = calc.Value(sec.rate_pct, sec.status, "; ".join(sec.notes) or None)
    return _metric(sec.metric, v, calc.SECONDARY_UNIT, (*sec.report_ids, *delivery_ids),
                   numerator=sec.numerator, denominator=sec.denominator,
                   window_days=list(sec.window_days) or None, operator=sec.operator,
                   limit=calc.number(sec.limit), meets_limit=sec.meets_limit,
                   cushion_pp=r2(sec.cushion_pp), tolerance_numerator=sec.tolerance_numerator)


def _caps(caps: calc.PairCaps, case_id: str) -> dict[str, Any]:
    lim = caps.current_limit
    return {
        "eligible": caps.eligible,
        "scope_cap_usd": caps.scope_cap_usd,
        "current_ad_limit": None if lim is None else {
            "limit_id": lim.limit_id, "max_spend_usd": lim.max_spend_usd,
            "remaining_capacity": lim.remaining_capacity, "effective_on": lim.effective_on,
            "reason": lim.reason},
        "capacity_cap_usd": caps.capacity_cap_usd,
        "pair_cap_usd": caps.pair_cap_usd,
        "binding": caps.binding,
        "hard_stop": caps.hard_stop,
        "upcoming_limits": [{"limit_id": u.limit_id, "max_spend_usd": u.max_spend_usd,
                             "remaining_capacity": u.remaining_capacity, "effective_on": u.effective_on,
                             "reason": u.reason} for u in caps.upcoming_limits],
        "notes": list(caps.notes),
        "sources": sorted({case_id, caps.scope_id, *([lim.limit_id] if lim else []),
                           *(u.limit_id for u in caps.upcoming_limits)}),
    }


@tool
def compute_metrics(ctx: CaseContext, ad_id: str | None = None, scope_id: str | None = None,
                    delivery_ids: list[str] | None = None, metrics: list[str] | None = None) -> dict[str, Any]:
    """Exact metrics for an (ad, scope) pair, an ad, a scope, or a list of deliveries.

    For a pair (``ad_id`` and ``scope_id``) the result also carries ``caps`` and a ready
    ``decision_entry`` in the output-contract shape.
    """
    view, req = ctx.view, ctx.request
    wanted = list(dict.fromkeys(metrics or METRICS))
    unknown = [m for m in wanted if m not in METRICS]
    if unknown:
        return error("bad_input", f"unknown metrics {unknown}; choose from {list(METRICS)}")
    rows = _select(ctx, ad_id, scope_id, delivery_ids)
    dids = tuple(d.delivery_id for d in rows)
    ads = sorted({d.ad_id for d in rows})
    cohort = calc.primary_cohort(view, rows, req.success_event)
    sec = calc.secondary_cohort(view, rows, req.secondary_metric, req.secondary_operator, req.secondary_limit_pct)
    basis = calc.value_basis(view, ctx.facts, ads)
    psrc = (*cohort.report_ids, *cohort.settled_delivery_ids, *(u[0] for u in cohort.unsettled))
    vsrc = (*psrc, req.case_id) if basis.source == "request" else psrc

    out_metrics = []
    for name in wanted:
        if name == "primary":
            v = calc.objective_value(req.objective, cohort, basis)
            out_metrics.append(_metric(req.objective, v, calc.PRIMARY_UNITS[req.objective], vsrc, role="primary"))
        elif name == "cost_per_outcome":
            out_metrics.append(_metric(name, calc.cost_per_outcome(cohort), "USD", psrc))
        elif name == "outcomes_per_dollar":
            out_metrics.append(_metric(name, calc.outcomes_per_dollar(cohort), "outcomes per USD", psrc))
        elif name == "per_100_spend":
            out_metrics.append(_metric(name, calc.outcomes_per_dollar(cohort, scale=100), "outcomes per 100 USD", psrc))
        elif name == "confirmed_outcomes":
            out_metrics.append(_metric(name, calc.confirmed_outcomes(cohort), "count", psrc))
        elif name == "net_value":
            out_metrics.append(_metric(name, calc.net_value(cohort, basis), "USD", vsrc,
                                       value_per_outcome_usd=basis.value_usd, incentive_usd=basis.incentive_usd,
                                       value_source=basis.source))
        elif name == "net_value_per_dollar":
            out_metrics.append(_metric(name, calc.net_value_per_dollar(cohort, basis), "USD per USD", vsrc))
        elif name == "secondary":
            out_metrics.append(_secondary_metric(sec, dids))
        elif name == "ctr":
            out_metrics.append(_metric(name, calc.ctr(rows), "percent", dids,
                                       clicks=sum(d.clicks for d in rows),
                                       impressions=sum(d.impressions for d in rows)))
        elif name == "funnel":
            steps = calc.funnel(view, rows)
            out_metrics.append({"name": "funnel", "steps": [
                {"event": s.event, "stage": s.stage, "count": s.count, "status": s.status.value,
                 "step_rate_pct": r2(s.step_rate_pct), "sources": list(s.report_ids)} for s in steps]})

    output: dict[str, Any] = {
        "selection": {"ad_id": ad_id, "scope_id": scope_id, "delivery_ids": list(dids)},
        "objective": req.objective,
        "cohort": {"status": cohort.status.value, "settled_spend_usd": cohort.settled_spend,
                   "settled_outcomes": cohort.settled_outcomes,
                   "settled_delivery_ids": list(cohort.settled_delivery_ids),
                   "unsettled": [{"delivery_id": d, "spend_usd": sp, "status": st.value}
                                 for d, sp, st in cohort.unsettled],
                   "pooled": cohort.pooled},
        "metrics": out_metrics,
        "notes": [*cohort.notes, *sec.notes],
    }
    if ad_id and scope_id and not delivery_ids:
        pm = calc.PairMetrics(ad_id=ad_id, scope_id=scope_id, deliveries=tuple(rows), primary=cohort,
                              secondary=sec, basis=basis, caps=calc.pair_caps(view, scope_id, ad_id, cohort),
                              objective=req.objective)
        output["caps"] = _caps(pm.caps, req.case_id)
        output["decision_entry"] = pm.decision_entry()
        rv = pm.rank_value
        output["rank_value"] = {"value": r2(rv.value), "exact": rv.value, "status": rv.status.value,
                                "order": "lower is better" if req.objective == "cost_per_outcome" else "higher is better"}
    inputs = {"ad_id": ad_id, "scope_id": scope_id, "delivery_ids": list(dids), "metrics": wanted}
    return ctx.ledger.record("compute_metrics", inputs, output).output


@tool
def sensitivity(ctx: CaseContext, ad_id: str, scope_id: str, change: str, delta: int) -> dict[str, Any]:
    """Recompute a pair's numbers after a hypothetical change (EC-REQ-08).

    ``change = "secondary_numerator"``: the secondary rate with ``delta`` more (or fewer)
    numerator events and the same denominator, e.g. "one more uninstall".
    ``change = "outcomes"``: the primary metrics with ``delta`` more (or fewer) qualifying
    outcomes and the same spend, e.g. "if one credited order were reversed" (``delta = -1``).
    """
    view, req = ctx.view, ctx.request
    rows = _select(ctx, ad_id, scope_id, None)
    cohort = calc.primary_cohort(view, rows, req.success_event)
    sec = calc.secondary_cohort(view, rows, req.secondary_metric, req.secondary_operator, req.secondary_limit_pct)
    basis = calc.value_basis(view, ctx.facts, [ad_id])
    dids = tuple(d.delivery_id for d in rows)
    if change == "secondary_numerator":
        if sec.numerator is None:
            raise CalcInputError(f"the secondary rate is {sec.status.value}, not confirmed")
        after = sec.with_numerator(sec.numerator + delta)
        output = {"change": change, "delta": delta,
                  "before": _secondary_metric(sec, dids), "after": _secondary_metric(after, dids)}
    elif change == "outcomes":
        if cohort.status != Status.CONFIRMED:
            raise CalcInputError(f"the primary outcomes are {cohort.status.value}, not confirmed")
        psrc = (*cohort.report_ids, *cohort.settled_delivery_ids)

        def snapshot(d: int) -> list[dict[str, Any]]:
            return [
                _metric("cost_per_outcome", calc.cost_per_outcome(cohort, d), "USD", psrc),
                _metric("outcomes_per_dollar", calc.outcomes_per_dollar(cohort, outcome_delta=d), "outcomes per USD", psrc),
                _metric("confirmed_outcomes", calc.confirmed_outcomes(cohort, d), "count", psrc),
                _metric("net_value", calc.net_value(cohort, basis, d), "USD", psrc),
            ]
        before, after = snapshot(0), snapshot(delta)
        diff = {b["name"]: (None if b["exact"] is None or a["exact"] is None else r2(a["exact"] - b["exact"]))
                for b, a in zip(before, after)}
        output = {"change": change, "delta": delta, "before": before, "after": after, "difference": diff}
    else:
        return error("bad_input", "change must be 'secondary_numerator' or 'outcomes'")
    return ctx.ledger.record("sensitivity", {"ad_id": ad_id, "scope_id": scope_id, "change": change,
                                             "delta": delta}, output).output


@tool
def project_block(ctx: CaseContext, ad_id: str, block_usd: float, scope_id: str | None = None) -> dict[str, Any]:
    """Projected qualifying outcomes for a quoted block (EC-REQ-15):
    ``floor(block_usd ÷ the ad's settled historical spend × its settled outcomes)``,
    status ``projected``. The secondary rate is the settled historical one."""
    view, req = ctx.view, ctx.request
    rows = _select(ctx, ad_id, scope_id, None)
    cohort = calc.primary_cohort(view, rows, req.success_event)
    sec = calc.secondary_cohort(view, rows, req.secondary_metric, req.secondary_operator, req.secondary_limit_pct)
    v = calc.project_block(cohort, block_usd)
    dids = tuple(d.delivery_id for d in rows)
    output = {
        "projection": _metric("projected_outcomes", v, "count", (*cohort.report_ids, *dids),
                              block_usd=block_usd, historical_spend_usd=cohort.settled_spend,
                              historical_outcomes=cohort.settled_outcomes),
        "secondary": _secondary_metric(sec, dids),
    }
    return ctx.ledger.record("project_block", {"ad_id": ad_id, "scope_id": scope_id, "block_usd": block_usd},
                             output).output


@tool
def estimate_test(ctx: CaseContext, arms: int, rollout_total_usd: float, per_arm_usd: float | None = None,
                  one_time_fees_usd: float = 0.0, min_per_arm_usd: float | None = None,
                  start_on: str | None = None, delivery_days: int | None = None,
                  settle_days: int | None = None, needed_by: str | None = None) -> dict[str, Any]:
    """Cost and feasibility of a proposed test (§10.2). ``rollout_total_usd`` is the sum of
    the plan's allocations. Dates are ``YYYY-MM-DD``; ``start_on`` defaults to the cutoff when
    a ``needed_by`` date is given."""
    from datetime import date as _date

    def parse(value: str | None, name: str) -> _date | None:
        if value is None:
            return None
        try:
            return _date.fromisoformat(value)
        except ValueError:
            raise CalcInputError(f"{name} must be YYYY-MM-DD, got {value!r}") from None

    req = ctx.request
    start = parse(start_on, "start_on")
    needed = parse(needed_by, "needed_by")
    if needed is not None and start is None:
        start = ctx.view.as_of
    est = calc.estimate_test(
        arms=arms, budget_usd=req.budget_usd, rollout_total_usd=rollout_total_usd, per_arm_usd=per_arm_usd,
        one_time_fees_usd=one_time_fees_usd, min_per_arm_usd=min_per_arm_usd,
        testing_allowance_usd=ctx.view.store.briefs[req.campaign_id].testing_allowance_usd,
        start_on=start, delivery_days=delivery_days, settle_days=settle_days, needed_by=needed)
    output = {k: v for k, v in vars(est).items() if v is not None}
    output["sources"] = [req.case_id, req.campaign_id]
    inputs = {"arms": arms, "rollout_total_usd": rollout_total_usd, "per_arm_usd": per_arm_usd,
              "one_time_fees_usd": one_time_fees_usd, "min_per_arm_usd": min_per_arm_usd,
              "start_on": start, "delivery_days": delivery_days, "settle_days": settle_days, "needed_by": needed}
    return ctx.ledger.record("estimate_test", inputs, output).output


@tool
def compute_all_pairs(ctx: CaseContext) -> dict[str, Any]:
    """``compute_metrics`` for every delivered (ad, scope) pair in an eligible client scope, in
    one call. Each entry keeps its own ``result_id`` from the ledger, so a plan cites it as if
    the pair had been computed alone. The list is compact: the decision entry, the caps that
    bind, the rank value and whether the pair can be funded under the hard rules. It does not
    rank or choose."""
    view = ctx.view
    pairs = sorted({(d.ad_id, d.scope_id) for d in view.deliveries() if view.store.scopes[d.scope_id].eligible},
                   key=lambda p: (p[1], p[0]))
    entries = []
    for ad_id, scope_id in pairs:
        full = compute_metrics(ctx, ad_id=ad_id, scope_id=scope_id)
        caps = full["caps"]
        entry = full["decision_entry"]
        blockers = []
        if caps["hard_stop"]:
            blockers.append("hard stop")
        if entry["primary"]["status"] != Status.CONFIRMED.value:
            blockers.append(f"primary {entry['primary']['status']}")
        sec = entry["secondary"]
        if sec["status"] != Status.CONFIRMED.value:
            blockers.append(f"secondary {sec['status']}")
        elif sec["meets_limit"] is False:
            blockers.append("secondary misses the limit")
        prim = entry["primary"]
        if (ctx.request.objective == "net_value" and prim["status"] == Status.CONFIRMED.value
                and prim["value"] is not None and prim["value"] <= 0):
            blockers.append("net value at or below zero")
        entries.append({
            "result_id": full["result_id"], "ad_id": ad_id, "scope_id": scope_id,
            "decision_entry": entry, "rank_value": full["rank_value"],
            "pair_cap_usd": caps["pair_cap_usd"], "scope_cap_usd": caps["scope_cap_usd"],
            "binding": caps["binding"], "upcoming_limits": caps["upcoming_limits"],
            "fundable": not blockers, "blockers": blockers, "notes": full["notes"],
        })
    return {
        "objective": ctx.request.objective, "budget_usd": ctx.request.budget_usd,
        "how_to_read": ("pair_cap_usd is the most new money this plan may give the pair. Past spend in "
                        "decision_entry is history: do not subtract it from pair_cap_usd. To fill a pair "
                        "to its cap, allocate pair_cap_usd (or less if scope_cap_usd, shared by every ad "
                        "in the scope, or the budget runs out first)."),
        "pairs": entries,
    }


CALC_TOOLS: dict[str, ToolFn] = {
    fn.__name__: fn for fn in (compute_metrics, compute_all_pairs, sensitivity, project_block, estimate_test)
}
