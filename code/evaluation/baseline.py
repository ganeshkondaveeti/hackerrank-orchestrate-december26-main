"""Rule planner used only as a reference for the judge (evals.md section 7)."""

from __future__ import annotations

import math

from evaluation.catalog import Request
from evaluation.checks.recompute import Candidate
from evaluation.numbers import floor_dollars
from evaluation.rows import OutputRow


def plan(request: Request, table: list[Candidate], facts: dict | None = None) -> list[tuple[tuple[str, str], int]]:
    """Fund recomputed fundable pairs in objective order, whole dollars, shared scope caps."""
    facts = facts or {}
    directives = facts.get("directives") or {}
    quotes = facts.get("block_quotes") or []
    ranked = sorted(
        (item for item in table if item.fundable and item.rank_value is not None),
        key=lambda item: (
            -item.rank_value if item.higher_better else item.rank_value,
            -(item.qualifying_outcomes or 0),
            item.ad_id,
            item.scope_id,
        ),
    )
    reserve = float(directives.get("reserve_usd") or 0)
    remaining = request.budget_usd - reserve
    scope_used: dict[str, float] = {}
    chosen: list[tuple[tuple[str, str], int]] = []
    lead: str | None = None
    for item in ranked:
        if directives.get("single_lead") and lead not in (None, item.ad_id):
            continue
        if directives.get("max_placements") is not None and len(chosen) >= int(directives["max_placements"]):
            break
        others = scope_used.get(item.scope_id, 0.0)
        scope_room = None if item.scope_cap_usd is None else item.scope_cap_usd - others
        cap = item.binding_cap(scope_room=scope_room, budget=max(remaining, 0))
        if cap is None:
            amount = floor_dollars(max(remaining, 0))
        else:
            amount = floor_dollars(min(cap, max(remaining, 0)))
        if directives.get("single_block"):
            block = _block_amount(quotes, item)
            if block is None or amount < block:
                continue
            amount = int(block) if amount >= block else 0
        if amount <= 0:
            continue
        chosen.append((item.pair, amount))
        remaining -= amount
        scope_used[item.scope_id] = others + amount
        lead = lead or item.ad_id
    return chosen


def _block_amount(quotes: list[dict], item: Candidate) -> float | None:
    matching = [
        float(quote["block_usd"]) for quote in quotes
        if quote.get("ad_id") == item.ad_id and quote.get("scope_id") in (None, item.scope_id, "")
    ]
    return matching[0] if matching else None


def diff(request: Request, row: OutputRow, table: list[Candidate], facts: dict | None = None) -> dict:
    baseline = plan(request, table, facts)
    agent = {
        (item.get("ad_variant_id"), (item.get("scope") or {}).get("scope_id")): float(item.get("allocation_usd") or 0)
        for item in row.allocations
        if isinstance(item.get("allocation_usd"), (int, float)) and not isinstance(item.get("allocation_usd"), bool)
    }
    base = {pair: float(amount) for pair, amount in baseline}
    by_pair = {item.pair: item for item in table}
    only_agent = sorted(set(agent) - set(base))
    only_base = sorted(set(base) - set(agent))
    amount_delta = {
        f"{pair[0]}/{pair[1]}": agent[pair] - base[pair]
        for pair in set(agent) & set(base)
        if not math.isclose(agent[pair], base[pair], abs_tol=0.005)
    }
    agent_total = sum(agent.values())
    base_total = sum(base.values())
    agent_value = _implied(agent, by_pair, request.objective)
    base_value = _implied(base, by_pair, request.objective)
    return {
        "pairs_only_agent": [f"{pair[0]}/{pair[1]}" for pair in only_agent],
        "pairs_only_baseline": [f"{pair[0]}/{pair[1]}" for pair in only_base],
        "amount_delta": amount_delta,
        "unallocated_delta": (request.budget_usd - agent_total) - (request.budget_usd - base_total),
        "objective_delta": None if agent_value is None or base_value is None else agent_value - base_value,
        "exact_match": not only_agent and not only_base and not amount_delta,
    }


def _implied(amounts: dict, by_pair: dict[tuple[str, str], Candidate], objective: str) -> float | None:
    total = 0.0
    for pair, amount in amounts.items():
        cand = by_pair.get(pair)
        if cand is None or not cand.spend_usd:
            continue
        if objective == "net_value" and cand.net_value_usd is not None:
            total += cand.net_value_usd * amount / cand.spend_usd
        elif cand.qualifying_outcomes:
            total += cand.qualifying_outcomes * amount / cand.spend_usd
    return total
