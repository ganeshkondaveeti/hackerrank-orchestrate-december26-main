"""``check_plan``: the hard rules every plan must meet (architecture §9).

The guardrails recompute each funded pair's metrics and caps with ``agent.calc`` instead of
trusting the numbers in the plan. They say what is wrong and never suggest what to fund.

Errors block submission. Warnings (``severity="warning"``) are shown to the agent, which must
fix the plan or justify it in the rationale.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any, Literal

from agent import calc
from agent.data.asof import AsOfView
from agent.models import (
    FEASIBILITY_FIELDS, PRICE_FIELDS, TIMING_FIELDS, AnalyzedComparison, Plan, ProposedComparison, RequestFacts, Status,
)

MONEY_EPS = 0.005

CODES = (
    "INELIGIBLE_SCOPE", "NOT_CAMPAIGN_AD", "OVER_SCOPE_CAP", "OVER_AD_LIMIT", "HARD_STOP",
    "OVER_BUDGET", "UNALLOCATED_MISMATCH", "PRIMARY_NOT_CONFIRMED", "SECONDARY_FAILS",
    "SECONDARY_NOT_CONFIRMED", "UNKNOWN_SOURCE_ID", "MISSING_FEASIBILITY",
    "UNEXPECTED_FITS_DEADLINE", "NON_INTEGER_AMOUNT", "NON_POSITIVE_AMOUNT", "DUPLICATE_PAIR",
    "DIRECTIVE_BREACH", "UNEXPECTED_FEASIBILITY", "NEGATIVE_NET_VALUE", "METRICS_COVERAGE",
)
WARNING_CODES = frozenset({"NEGATIVE_NET_VALUE", "METRICS_COVERAGE"})


@dataclass(frozen=True)
class Violation:
    code: str
    message: str
    ad_id: str | None = None
    scope_id: str | None = None
    binding_value: Any = None

    @property
    def severity(self) -> Literal["error", "warning"]:
        return "warning" if self.code in WARNING_CODES else "error"

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "severity": self.severity}


def errors(violations: Iterable[Violation]) -> list[Violation]:
    return [v for v in violations if v.severity == "error"]


def check_plan(plan: Plan, view: AsOfView, facts: RequestFacts | None = None,
               known_ids: Iterable[str] | None = None) -> list[Violation]:
    """Every §9 rule. ``known_ids`` is the set of IDs a citation may use: by default the IDs
    the tools have returned to the agent (``view.seen_ids``) plus the request's own IDs. The
    validator passes ``view.visible_ids()`` instead.

    ``facts=None`` means the request facts are unknown (the validator on a bare file): the
    directive and feasibility rules, which depend on them, are skipped. Pass
    ``RequestFacts()`` to apply them to a request with no directives and no test prices."""
    facts_known = facts is not None
    facts = facts or RequestFacts()
    req = view.request
    allowed = set(view.seen_ids if known_ids is None else known_ids) | {req.case_id, req.campaign_id}
    out: list[Violation] = []
    with view.unrecorded():
        out += _check_sources(plan, view, allowed)
        funded = _check_allocations(plan, view, facts, out)
        _check_scope_totals(plan, view, out)
        _check_budget(plan, view, out)
        if facts_known:
            _check_directives(plan, view, facts, funded, out)
            _check_feasibility(plan, facts, out)
        _check_coverage(plan, view, out)
    return out


# --- citations -----------------------------------------------------------------------------


def _check_sources(plan: Plan, view: AsOfView, allowed: set[str]) -> list[Violation]:
    out = []
    cited = [(r.source_id, "evidence_refs") for r in plan.evidence_refs]
    cited += [(c.source_id, "creative_recommendations") for c in plan.creative_recommendations if c.source_id]
    for sid, where in cited:
        if sid not in allowed:
            out.append(Violation("UNKNOWN_SOURCE_ID", f"{where} cites {sid!r}, which no tool returned for this case",
                                 binding_value=sid))
    for comp in plan.comparisons:
        if not isinstance(comp, AnalyzedComparison):
            continue
        arms = view.ab_arms(comp.comparison_id)
        if not arms:
            out.append(Violation("UNKNOWN_SOURCE_ID",
                                 f"analyzed comparison {comp.comparison_id!r} is not a visible comparison of this case",
                                 binding_value=comp.comparison_id))
            continue
        if comp.comparison_id not in allowed:
            out.append(Violation("UNKNOWN_SOURCE_ID", f"comparison {comp.comparison_id!r} was never returned by a tool",
                                 binding_value=comp.comparison_id))
        real = {a.arm_id for a in arms}
        for arm in comp.arms:
            if arm not in real:
                out.append(Violation("UNKNOWN_SOURCE_ID",
                                     f"arm {arm!r} is not an arm of {comp.comparison_id!r} (arms: {sorted(real)})",
                                     binding_value=arm))
    return out


# --- allocations ---------------------------------------------------------------------------


def _check_allocations(plan: Plan, view: AsOfView, facts: RequestFacts,
                       out: list[Violation]) -> dict[tuple[str, str], calc.PairMetrics]:
    req = view.request
    funded: dict[tuple[str, str], calc.PairMetrics] = {}
    seen: set[tuple[str, str]] = set()
    for a in plan.allocations:
        ad, scope_id, amount = a.ad_variant_id, a.scope.scope_id, a.allocation_usd
        pair = (ad, scope_id)
        if pair in seen:
            out.append(Violation("DUPLICATE_PAIR", f"{ad} in {scope_id} appears more than once", ad, scope_id))
            continue
        seen.add(pair)
        if amount <= 0:
            out.append(Violation("NON_POSITIVE_AMOUNT", f"allocation of {amount} must be a positive amount; leave the pair out instead",
                                 ad, scope_id, amount))
        elif not float(amount).is_integer():
            out.append(Violation("NON_INTEGER_AMOUNT", f"allocation of {amount} is not whole dollars; round down",
                                 ad, scope_id, amount))

        creative = view.store.creatives.get(ad)
        if creative is None or creative.campaign_id != req.campaign_id or creative.ad_source != "campaign":
            kind = "a peer ad" if creative is not None and creative.ad_source == "peer" else "not an ad of this campaign"
            out.append(Violation("NOT_CAMPAIGN_AD", f"{ad} is {kind} and cannot be funded", ad, scope_id))
            continue
        if not view.is_client_scope(scope_id):
            out.append(Violation("INELIGIBLE_SCOPE", f"{scope_id} is not a scope of this case", ad, scope_id))
            continue
        scope = view.store.scopes[scope_id]
        if not scope.eligible:
            out.append(Violation("INELIGIBLE_SCOPE", f"{scope_id} is not eligible for this case", ad, scope_id))
            continue

        pm = calc.pair_metrics(view, facts, scope_id, ad)
        funded[pair] = pm
        caps = pm.caps
        if caps.scope_cap_usd == 0:
            out.append(Violation("HARD_STOP", f"{scope_id} has a scope cap of $0", ad, scope_id, 0))
        lim = caps.current_limit
        if lim is not None and lim.hard_stop:
            what = "$0" if lim.max_spend_usd == 0 else "0 remaining capacity"
            out.append(Violation("HARD_STOP", f"current limit {lim.limit_id} is {what}: {lim.reason}", ad, scope_id, 0))
        elif lim is not None and lim.max_spend_usd is not None and amount > lim.max_spend_usd + MONEY_EPS:
            out.append(Violation("OVER_AD_LIMIT", f"${amount:g} is above current limit {lim.limit_id} of ${lim.max_spend_usd:g}",
                                 ad, scope_id, lim.max_spend_usd))
        if caps.capacity_cap_usd and amount > caps.capacity_cap_usd + MONEY_EPS:
            out.append(Violation("OVER_AD_LIMIT",
                                 f"${amount:g} is above the capacity cap of ${caps.capacity_cap_usd:g} "
                                 f"({lim.remaining_capacity if lim else '?'} units at the settled cost per outcome)",
                                 ad, scope_id, caps.capacity_cap_usd))

        if not pm.deliveries:
            out.append(Violation("PRIMARY_NOT_CONFIRMED", f"{ad} has no visible delivery in {scope_id}", ad, scope_id))
        else:
            ov = pm.objective_value
            if ov.status != Status.CONFIRMED:
                why = f" ({ov.note})" if ov.note else ""
                out.append(Violation("PRIMARY_NOT_CONFIRMED", f"{req.objective} is {ov.status.value}{why}",
                                     ad, scope_id, ov.status.value))
            sec = pm.secondary
            if sec.status != Status.CONFIRMED:
                out.append(Violation("SECONDARY_NOT_CONFIRMED", f"{sec.metric} is {sec.status.value}",
                                     ad, scope_id, sec.status.value))
            elif sec.meets_limit is False:
                out.append(Violation("SECONDARY_FAILS",
                                     f"{sec.metric} is {calc.r2(sec.rate_pct)}%, which misses {sec.operator} {calc.number(sec.limit)}%",
                                     ad, scope_id, calc.r2(sec.rate_pct)))
            if req.objective == "net_value":
                nv = pm.net_value
                if nv.value is not None and nv.value <= 0:
                    out.append(Violation("NEGATIVE_NET_VALUE",
                                         f"net value is ${calc.r2(nv.value)}; drop the pair or justify it",
                                         ad, scope_id, calc.r2(nv.value)))
    return funded


def _check_scope_totals(plan: Plan, view: AsOfView, out: list[Violation]) -> None:
    totals: dict[str, float] = defaultdict(float)
    for a in plan.allocations:
        totals[a.scope.scope_id] += a.allocation_usd
    for scope_id, total in totals.items():
        scope = view.store.scopes.get(scope_id)
        if scope is None or not view.is_client_scope(scope_id) or not scope.max_spend_usd:
            continue  # foreign scopes and $0 caps are reported elsewhere
        if total > scope.max_spend_usd + MONEY_EPS:
            out.append(Violation("OVER_SCOPE_CAP",
                                 f"allocations in {scope_id} add up to ${total:g}, above its shared cap of ${scope.max_spend_usd:g}",
                                 scope_id=scope_id, binding_value=scope.max_spend_usd))


def _check_budget(plan: Plan, view: AsOfView, out: list[Violation]) -> None:
    budget = view.request.budget_usd
    total = sum(a.allocation_usd for a in plan.allocations)
    if total > budget + MONEY_EPS:
        out.append(Violation("OVER_BUDGET", f"allocations add up to ${total:g}, above the ${budget:g} budget",
                             binding_value=budget))
    if plan.unallocated_budget_usd is not None and abs(plan.unallocated_budget_usd - (budget - total)) > MONEY_EPS:
        out.append(Violation("UNALLOCATED_MISMATCH",
                             f"unallocated_budget_usd is {plan.unallocated_budget_usd:g}, but budget minus allocations "
                             f"is {budget - total:g} (test costs are not subtracted)",
                             binding_value=round(budget - total, 2)))


# --- directives ----------------------------------------------------------------------------


def _check_directives(plan: Plan, view: AsOfView, facts: RequestFacts,
                      funded: dict[tuple[str, str], calc.PairMetrics], out: list[Violation]) -> None:
    d = facts.directives
    allocs = plan.allocations
    budget = view.request.budget_usd
    total = sum(a.allocation_usd for a in allocs)

    ads = {a.ad_variant_id for a in allocs}
    if d.single_lead and len(ads) > 1:
        out.append(Violation("DIRECTIVE_BREACH", f"the request asks for a single lead ad, but {len(ads)} ads are funded: "
                             f"{sorted(ads)}", binding_value=1))
    if d.max_placements is not None and len(allocs) > d.max_placements:
        out.append(Violation("DIRECTIVE_BREACH", f"the request allows at most {d.max_placements} placements, "
                             f"the plan has {len(allocs)}", binding_value=d.max_placements))
    if d.reserve_usd is not None and budget - total < d.reserve_usd - MONEY_EPS:
        out.append(Violation("DIRECTIVE_BREACH", f"the request reserves ${d.reserve_usd:g}, but only "
                             f"${budget - total:g} is left unallocated", binding_value=d.reserve_usd))
    if d.single_block:
        if len(allocs) > 1:
            out.append(Violation("DIRECTIVE_BREACH", "the request allows one complete block, but the plan books "
                                 f"{len(allocs)} allocations", binding_value=1))
        for a in allocs:
            quotes = [q for q in facts.block_quotes
                      if q.ad_id == a.ad_variant_id and q.scope_id in (None, a.scope.scope_id)]
            if facts.block_quotes and not any(abs(q.block_usd - a.allocation_usd) <= MONEY_EPS for q in quotes):
                amounts = sorted({q.block_usd for q in quotes})
                out.append(Violation("DIRECTIVE_BREACH",
                                     f"${a.allocation_usd:g} is not a complete quoted block for {a.ad_variant_id} "
                                     f"(quoted: {amounts or 'none'}); no partial blocks",
                                     a.ad_variant_id, a.scope.scope_id, amounts))
    if d.fill_to_cap:
        reserve = d.reserve_usd or 0.0
        left = budget - total - reserve
        scope_totals: Counter[str] = Counter()
        for a in allocs:
            scope_totals[a.scope.scope_id] += a.allocation_usd
        for a in allocs:
            pm = funded.get((a.ad_variant_id, a.scope.scope_id))
            if pm is None:
                continue
            room = [a.allocation_usd + left]
            if pm.caps.pair_cap_usd is not None:
                room.append(pm.caps.pair_cap_usd)
            if pm.caps.scope_cap_usd is not None:
                room.append(pm.caps.scope_cap_usd - scope_totals[a.scope.scope_id] + a.allocation_usd)
            target = int(min(room))
            if a.allocation_usd + 1 <= target:
                out.append(Violation("DIRECTIVE_BREACH",
                                     f"the request asks to fill to the cap, but {a.ad_variant_id} in {a.scope.scope_id} "
                                     f"gets ${a.allocation_usd:g} with room for ${target}",
                                     a.ad_variant_id, a.scope.scope_id, target))


# --- proposed tests ------------------------------------------------------------------------


def _check_feasibility(plan: Plan, facts: RequestFacts, out: list[Violation]) -> None:
    priced = facts.test_pricing is not None
    for comp in plan.comparisons:
        if not isinstance(comp, ProposedComparison):
            continue
        present = [f for f in FEASIBILITY_FIELDS if getattr(comp, f) is not None]
        label = " vs ".join(comp.arms) or "proposed test"
        if priced and len(present) < len(FEASIBILITY_FIELDS):
            missing = [f for f in FEASIBILITY_FIELDS if f not in present]
            out.append(Violation("MISSING_FEASIBILITY", f"the request prices the test, but {label!r} lacks {missing}",
                                 binding_value=missing))
        if not priced and present:
            out.append(Violation("UNEXPECTED_FEASIBILITY",
                                 f"the request gives no test prices, so leave out {present} on {label!r}",
                                 binding_value=present))
        dated = facts.result_needed_by is not None
        stray = [f for f in TIMING_FIELDS if getattr(comp, f) is not None
                 and not priced and (f in PRICE_FIELDS or not dated)]
        if stray:
            out.append(Violation("UNEXPECTED_FEASIBILITY",
                                 f"the request gives no test prices{'' if dated else ' or result-needed-by date'}, "
                                 f"so leave out {stray} on {label!r}; never invent test inputs",
                                 binding_value=stray))
        if comp.fits_deadline is not None and facts.result_needed_by is None:
            out.append(Violation("UNEXPECTED_FITS_DEADLINE",
                                 f"the request gives no result-needed-by date, so leave out fits_deadline on {label!r}"))
        if comp.fits_deadline is None and facts.result_needed_by is not None:
            out.append(Violation("MISSING_FEASIBILITY",
                                 f"the request needs the result by {facts.result_needed_by}, but {label!r} lacks fits_deadline",
                                 binding_value=["fits_deadline"]))


# --- coverage (a convention from the samples, so a warning) --------------------------------


def _check_coverage(plan: Plan, view: AsOfView, out: list[Violation]) -> None:
    expected = {(d.ad_id, d.scope_id) for d in view.deliveries()
                if view.store.scopes[d.scope_id].eligible}
    listed = [(m.ad_variant_id, m.scope.scope_id) for m in plan.decision_metrics]
    for pair in sorted(expected - set(listed)):
        out.append(Violation("METRICS_COVERAGE", f"decision_metrics has no entry for delivered pair {pair[0]} in {pair[1]}",
                             *pair))
    for pair in sorted(set(listed) - expected):
        out.append(Violation("METRICS_COVERAGE",
                             f"decision_metrics lists {pair[0]} in {pair[1]}, which is not a delivered pair in an eligible scope",
                             *pair))
    for pair, n in Counter(listed).items():
        if n > 1:
            out.append(Violation("METRICS_COVERAGE", f"decision_metrics lists {pair[0]} in {pair[1]} {n} times", *pair))
