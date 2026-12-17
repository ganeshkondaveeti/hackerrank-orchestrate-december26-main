"""Complete a plan's evidence with the records its numbers rest on (implementation-plan P8).

The agent cites what it chose to cite. The decision metrics, however, come from known records:
each pair's latest outcome and secondary snapshots, the deliveries that are still pending, and
for a funded pair its deliveries, its current ad limit, any announced next limit, and the scope whose cap it
shares. This step adds those IDs when the agent left them out, with a short factual detail. It
never removes or rewrites the agent's own references, and it only adds IDs the case can see at
the cutoff.
"""

from __future__ import annotations

from agent import calc
from agent.context import CaseContext
from agent.data.store import id_key
from agent.models import EvidenceRef, Plan, Status


def complete_evidence(plan: Plan, ctx: CaseContext) -> tuple[Plan, list[str]]:
    """The plan with the missing supporting references appended, and the IDs that were added."""
    view, req = ctx.view, ctx.request
    have = {ref.source_id for ref in plan.evidence_refs}
    visible = view.visible_ids()
    added: list[EvidenceRef] = []

    def cite(source_id: str | None, detail: str) -> None:
        if source_id and source_id not in have and source_id in visible:
            have.add(source_id)
            added.append(EvidenceRef(source_id=source_id, detail=detail))

    cite(req.case_id, "request: budget, objective and secondary limit")
    funded = {(a.ad_variant_id, a.scope.scope_id) for a in plan.allocations}
    pairs = [(m.ad_variant_id, m.scope.scope_id) for m in plan.decision_metrics]
    pairs += sorted(funded - set(pairs))
    with view.unrecorded():
        for ad_id, scope_id in pairs:
            if ad_id is None or not view.is_client_scope(scope_id):
                continue
            try:
                pm = calc.pair_metrics(view, ctx.facts, scope_id, ad_id)
            except LookupError:
                continue
            where = f"{ad_id} in {scope_id}"
            for rid in sorted(pm.primary.report_ids, key=id_key):
                cite(rid, f"{req.success_event} report for {where}")
            for rid in sorted(pm.secondary.report_ids, key=id_key):
                cite(rid, f"{req.secondary_metric} report for {where}")
            for did, _spend, status in pm.primary.unsettled:
                cite(did, f"{where}: {req.success_event} {status.value} on this delivery")
            for d in pm.deliveries:
                snap = view.secondary(d.delivery_id, req.secondary_metric)
                if snap.status != Status.CONFIRMED:
                    cite(d.delivery_id, f"{where}: {req.secondary_metric} {snap.status.value} on this delivery")
            caps = pm.caps
            if caps.hard_stop and caps.current_limit is not None:
                cite(caps.current_limit.limit_id, f"hard stop on {where}")
            if (ad_id, scope_id) in funded:
                for d in pm.deliveries:
                    cite(d.delivery_id, f"delivery behind the spend and outcomes of {where}")
                if caps.current_limit is not None:
                    cite(caps.current_limit.limit_id, f"current ad limit for {where}")
                for lim in caps.upcoming_limits:
                    cite(lim.limit_id, f"next limit for {where}, effective {lim.effective_on.isoformat()}")
                if caps.scope_cap_usd is not None:
                    cite(scope_id, f"shared scope cap for {scope_id}")
    for comp in plan.comparisons:
        cid = getattr(comp, "comparison_id", None)
        cite(cid, "completed A/B test behind the comparison")
    for rec in plan.creative_recommendations:
        cite(rec.source_id, f"source for the {rec.element} recommendation")
    if not added:
        return plan, []
    return plan.model_copy(update={"evidence_refs": [*plan.evidence_refs, *added]}), [r.source_id for r in added]
