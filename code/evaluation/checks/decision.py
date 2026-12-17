"""Decision checks (EV-D). Caps and statuses come from the recomputed candidate table."""

from __future__ import annotations

import math

from evaluation.catalog import Catalog, Request
from evaluation.checks.recompute import Candidate, strictly_better
from evaluation.findings import Finding
from evaluation.numbers import money_close, whole_dollars
from evaluation.rows import OutputRow


def check_decision(
    catalog: Catalog,
    request: Request,
    row: OutputRow,
    table: list[Candidate],
    trace: dict | None,
    *,
    tie_tolerance: float = 0.01,
) -> list[Finding]:
    findings: list[Finding] = []
    by_pair = {item.pair: item for item in table}
    facts = (trace or {}).get("facts") or {}
    allocations = _allocations(row)
    total = sum(amount for _pair, amount in allocations)
    if total > request.budget_usd + 0.005:
        findings.append(Finding(
            "EV-D04", "FAIL",
            f"allocations add up to {total:g}, above the {request.budget_usd:g} budget",
            "decision",
        ))
    if row.unallocated is not None and not money_close(row.unallocated, request.budget_usd - total):
        findings.append(Finding(
            "EV-D05", "FAIL",
            f"unallocated {row.unallocated:g} != budget minus allocations {request.budget_usd - total:g}",
            "decision",
        ))
    pairs = [pair for pair, _amount in allocations]
    if len(pairs) != len(set(pairs)):
        findings.append(Finding("EV-D07", "FAIL", "a funded pair appears more than once", "decision"))
    scope_totals: dict[str, float] = {}
    for (ad_id, scope_id), amount in allocations:
        scope_totals[scope_id] = scope_totals.get(scope_id, 0.0) + amount
        _one(catalog, request, by_pair, ad_id, scope_id, amount, scope_totals, row, findings)
    _directives(catalog, request, row, by_pair, allocations, facts, findings)
    gaps = dominance_gaps(request, row, table, allocations, tie_tolerance)
    if gaps:
        shown = "; ".join(gaps[:4])
        findings.append(Finding("EV-D12", "WARN", f"objective gap: {shown}", "decision"))
    if request.objective == "net_value":
        for (ad_id, scope_id), _amount in allocations:
            cand = by_pair.get((ad_id, scope_id))
            if cand and cand.net_value_usd is not None and cand.net_value_usd <= 0:
                findings.append(Finding(
                    "EV-D13", "WARN",
                    f"{ad_id} in {scope_id} is funded with net value {cand.net_value_usd:g}",
                    "decision",
                ))
    if not allocations and any(item.fundable for item in table):
        findings.append(Finding("EV-D14", "WARN", "nothing is funded while a supported pair remains", "decision"))
    flags = set((trace or {}).get("flags") or [])
    if "last_resort_cut" in flags:
        findings.append(Finding("EV-D15", "WARN", "the safety net cut the plan", "decision"))
    if flags & {"no_plan_submitted", "safe_row", "fallback"}:
        findings.append(Finding("EV-D16", "FAIL", "the row is a fallback: the agent never submitted a plan", "decision"))
    return findings


def dominance_gaps(
    request: Request,
    row: OutputRow,
    table: list[Candidate],
    allocations: list[tuple[tuple[str, str], float]] | None = None,
    tie_tolerance: float = 0.01,
) -> list[str]:
    """Fundable pairs left behind, or left under their cap while money remains."""
    if allocations is None:
        allocations = _allocations(row)
    funded = {pair: amount for pair, amount in allocations}
    unallocated = float(row.unallocated or 0)
    scope_totals: dict[str, float] = {}
    for (ad_id, scope_id), amount in allocations:
        scope_totals[scope_id] = scope_totals.get(scope_id, 0.0) + amount
    gaps: list[str] = []
    fundable = [item for item in table if item.fundable and item.rank_value is not None]
    funded_items = [item for item in fundable if funded.get(item.pair, 0) > 0]
    for item in fundable:
        amount = funded.get(item.pair, 0.0)
        own_cap = _own_cap(item, request.budget_usd)
        under = own_cap is None or amount + 1 <= own_cap
        if amount <= 0 or under:
            # Money can move to this pair from a worse pair in the same scope, or from any worse
            # pair when this pair's scope cap still has room. A full shared cap blocks the rest.
            scope_room = (None if item.scope_cap_usd is None
                          else item.scope_cap_usd - scope_totals.get(item.scope_id, 0.0))
            worse = [
                other for other in funded_items
                if other.pair != item.pair and strictly_better(item, other, tie_tolerance)
                and (other.scope_id == item.scope_id or scope_room is None or scope_room >= 1)
            ]
            if worse and (amount <= 0 or under):
                gaps.append(
                    f"{item.ad_id}/{item.scope_id} is ahead of funded {worse[0].ad_id}/{worse[0].scope_id}"
                )
                continue
        others = scope_totals.get(item.scope_id, 0.0) - amount
        room = _room(item, amount, others, unallocated)
        if room >= 1 and unallocated >= 1:
            gaps.append(f"{item.ad_id}/{item.scope_id} has ${room:g} of room while ${unallocated:g} is unallocated")
    return gaps


def _allocations(row: OutputRow) -> list[tuple[tuple[str, str], float]]:
    out = []
    for item in row.allocations:
        amount = item.get("allocation_usd")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            continue
        pair = (item.get("ad_variant_id"), (item.get("scope") or {}).get("scope_id"))
        out.append((pair, float(amount)))
    return out


def _one(catalog, request, by_pair, ad_id, scope_id, amount, scope_totals, row, findings: list[Finding]) -> None:
    scope = catalog._scope_rows.get(scope_id)
    if scope is None or scope.get("case_id") != request.case_id:
        findings.append(Finding("EV-D01", "FAIL", f"{scope_id} is not a scope of this case", "decision"))
    elif scope.get("eligible") != 1:
        findings.append(Finding("EV-D01", "FAIL", f"{scope_id} is not eligible", "decision"))
    ad = catalog.ad(ad_id)
    if ad is None or ad.get("ad_source") != "campaign" or ad.get("campaign_id") != request.campaign_id:
        findings.append(Finding("EV-D02", "FAIL", f"{ad_id} is not a campaign ad of this campaign", "decision"))
    if not whole_dollars(amount) or not math.isclose(amount, round(amount), abs_tol=1e-9):
        findings.append(Finding("EV-D06", "FAIL", f"{ad_id} in {scope_id} allocates {amount}, not a whole number of dollars", "decision"))
    elif amount == 0:
        findings.append(Finding("EV-D06", "WARN", f"{ad_id} in {scope_id} allocates 0; leave the pair out", "decision"))
    elif amount < 0:
        findings.append(Finding("EV-D06", "FAIL", f"{ad_id} in {scope_id} allocates a negative amount", "decision"))
    cand = by_pair.get((ad_id, scope_id))
    if cand is None:
        findings.append(Finding("EV-D08", "FAIL", f"{ad_id} in {scope_id} has no visible delivery", "decision"))
        return
    if cand.hard_stop and amount > 0:
        findings.append(Finding("EV-D03", "FAIL", f"{ad_id} in {scope_id} is a hard stop and is funded", "decision"))
    if cand.ad_limit_usd is not None and amount > cand.ad_limit_usd + 0.005:
        findings.append(Finding(
            "EV-D03", "FAIL",
            f"{ad_id} in {scope_id} allocates {amount:g}, above the ad limit {cand.ad_limit_usd:g}",
            "decision",
        ))
    if cand.capacity_cap_usd is not None and amount > cand.capacity_cap_usd + 0.005:
        findings.append(Finding(
            "EV-D03", "FAIL",
            f"{ad_id} in {scope_id} allocates {amount:g}, above the capacity cap {cand.capacity_cap_usd:g}",
            "decision",
        ))
    if cand.scope_cap_usd is not None and scope_totals.get(scope_id, 0) > cand.scope_cap_usd + 0.005:
        findings.append(Finding(
            "EV-D03", "FAIL",
            f"{scope_id} allocations add up to {scope_totals[scope_id]:g}, above the shared cap {cand.scope_cap_usd:g}",
            "decision",
        ))
    if cand.primary_status != "confirmed":
        findings.append(Finding("EV-D08", "FAIL", f"{ad_id} in {scope_id} primary is {cand.primary_status}", "decision"))
    if cand.secondary_status != "confirmed" or not cand.meets_limit:
        findings.append(Finding(
            "EV-D09", "FAIL",
            f"{ad_id} in {scope_id} secondary is {cand.secondary_status}, meets_limit {cand.meets_limit}",
            "decision",
        ))
    _future_citation(catalog, request, row, cand, findings)


def _future_citation(catalog, request, row, cand: Candidate, findings: list[Finding]) -> None:
    delivery_ids = set(cand.delivery_ids)
    for item in row.evidence:
        source_id = item.get("source_id")
        if not isinstance(source_id, str):
            continue
        record = catalog.outcome(source_id) or catalog.secondary(source_id) or catalog.limit(source_id)
        if not record or record.get("delivery_id") not in delivery_ids and record.get("scope_id") != cand.scope_id:
            continue
        reported = record.get("reported_on")
        if reported and str(reported) > request.as_of.isoformat():
            findings.append(Finding(
                "EV-D10", "FAIL",
                f"funded {cand.ad_id} in {cand.scope_id} cites {source_id}, reported after the cutoff",
                "decision",
            ))
            return


def _directives(catalog, request, row, by_pair, allocations, facts, findings: list[Finding]) -> None:
    directives = facts.get("directives") or {}
    if not directives and not facts.get("block_quotes"):
        return
    ads = {pair[0] for pair, amount in allocations if amount > 0}
    if directives.get("single_lead") and len(ads) > 1:
        findings.append(Finding("EV-D11", "FAIL", f"the request allows one lead ad and {len(ads)} are funded", "decision"))
    maximum = directives.get("max_placements")
    if maximum is not None and len(allocations) > int(maximum):
        findings.append(Finding("EV-D11", "FAIL", f"the request allows {maximum} placements and the plan has {len(allocations)}", "decision"))
    markets = [str(name).lower() for name in directives.get("named_markets") or []]
    markets_on_scopes(catalog, allocations, markets, findings)
    reserve = directives.get("reserve_usd")
    if reserve is not None and row.unallocated is not None and row.unallocated + 0.005 < float(reserve):
        findings.append(Finding("EV-D11", "FAIL", f"the request reserves {reserve:g} and {row.unallocated:g} is left", "decision"))
    if directives.get("single_block"):
        _block(allocations, facts.get("block_quotes") or [], findings)
    if directives.get("fill_to_cap"):
        _fill(request, by_pair, allocations, float(reserve or 0), findings)


def markets_on_scopes(catalog: Catalog, allocations, markets: list[str], findings: list[Finding]) -> None:
    if not markets:
        return
    for (ad_id, scope_id), amount in allocations:
        if amount <= 0:
            continue
        scope = catalog._scope_rows.get(scope_id) or {}
        label = " ".join(str(scope.get(key) or "") for key in ("region", "country", "audience")).lower()
        if not any(market in label for market in markets):
            findings.append(Finding(
                "EV-D11", "FAIL",
                f"{ad_id} in {scope_id} is outside the named markets {markets}",
                "decision",
            ))


def _block(allocations, quotes, findings: list[Finding]) -> None:
    if len(allocations) > 1:
        findings.append(Finding("EV-D11", "FAIL", "the request allows one complete block and the plan has several", "decision"))
    for (ad_id, scope_id), amount in allocations:
        matching = [
            float(quote["block_usd"]) for quote in quotes
            if quote.get("ad_id") == ad_id and quote.get("scope_id") in (None, scope_id, "")
        ]
        if quotes and not any(abs(quote - amount) <= 0.005 for quote in matching):
            findings.append(Finding(
                "EV-D11", "FAIL",
                f"{amount:g} is not a complete quoted block for {ad_id} (quoted {matching or 'none'})",
                "decision",
            ))


def _fill(request, by_pair, allocations, reserve, findings: list[Finding]) -> None:
    total = sum(amount for _pair, amount in allocations)
    left = request.budget_usd - total - reserve
    scope_totals: dict[str, float] = {}
    for (_ad, scope_id), amount in allocations:
        scope_totals[scope_id] = scope_totals.get(scope_id, 0.0) + amount
    for (ad_id, scope_id), amount in allocations:
        cand = by_pair.get((ad_id, scope_id))
        if cand is None:
            continue
        room = [amount + max(left, 0)]
        if cand.pair_cap_usd is not None:
            room.append(cand.pair_cap_usd)
        if cand.scope_cap_usd is not None:
            room.append(cand.scope_cap_usd - scope_totals[scope_id] + amount)
        target = math.floor(min(room) + 1e-9)
        if amount + 1 <= target:
            findings.append(Finding(
                "EV-D11", "FAIL",
                f"fill to cap: {ad_id} in {scope_id} gets {amount:g} with room for {target}",
                "decision",
            ))


def _own_cap(item: Candidate, budget: float) -> float | None:
    caps = [value for value in (item.pair_cap_usd, item.scope_cap_usd, budget) if value is not None]
    if item.hard_stop:
        return 0
    return min(caps) if caps else None


def _room(item: Candidate, amount: float, others: float, unallocated: float) -> float:
    caps = [amount + max(unallocated, 0)]
    if item.pair_cap_usd is not None:
        caps.append(item.pair_cap_usd)
    if item.scope_cap_usd is not None:
        caps.append(item.scope_cap_usd - others)
    if item.hard_stop:
        return 0
    return math.floor(min(caps) + 1e-9) - amount
