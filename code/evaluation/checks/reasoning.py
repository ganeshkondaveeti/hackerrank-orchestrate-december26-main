"""Reasoning checks (EV-R). Metric values are compared with the recomputed candidate table."""

from __future__ import annotations

import re
from itertools import combinations

from evaluation.catalog import Catalog, Request
from evaluation.checks.recompute import Candidate, candidates, project_block, stated_window_days
from evaluation.findings import Finding
from evaluation.numbers import close, dollar_numbers, figures, percent_numbers, plain_numbers, r2
from evaluation.rows import OutputRow


_PER_ARM = re.compile(
    r"\$(\d+(?:\.\d+)?)(?:\s+of media)?(?:\s+|-)(?:for each arm|per[-\s]?arm)",
    re.IGNORECASE,
)
_TS = re.compile(
    r"(\d{1,2}):(\d{2})(?:\.(\d+))?(?:\s*[-–—]\s*(\d{1,2}):(\d{2})(?:\.(\d+))?)?"
)
_CARD = re.compile(r"\bcard\s*#?\s*(\d+)\b", re.IGNORECASE)
_VISUAL_ELEMENT = re.compile(r"\b(frame|scene|shot|image|video|carousel|opening)\b", re.IGNORECASE)
# "Opening line" or "opening destination copy" names copy, not a picture: on a text ad, "opening"
# is a visual element only when no copy word goes with it.
_COPY_ELEMENT = re.compile(r"\b(line|copy|sentence|text|wording|caption|headline|destination|prompt|cta)\b", re.IGNORECASE)
# The one-time fee a question states next to the per-arm price, e.g. "plus a one-time $6 setup fee".
_FEE = re.compile(
    r"(?:one[-\s]time\s+\$(\d+(?:\.\d+)?)(?:\s+(?:setup|set-up|readout))?\s+fee"
    r"|\$(\d+(?:\.\d+)?)\s+(?:one[-\s]time\s+)?(?:setup|set-up|readout)\s+fee)",
    re.IGNORECASE,
)
# A test price in a signed ad-limit record the row cites (read here, independently of the agent).
_RECORD_PER_ARM = re.compile(r"\$(\d+(?:\.\d+)?)\s+(?:per\s+arm|for\s+each\s+arm)\b", re.IGNORECASE)
_RECORD_FEE = re.compile(
    r"\bsetup\s+(?:is|costs|of)\s+\$(\d+(?:\.\d+)?)|\$(\d+(?:\.\d+)?)\s+(?:one[-\s]time\s+)?setup\b",
    re.IGNORECASE,
)
_RECORD_NO_FEE = re.compile(r"\bno\s+setup\s+(?:charge|fee|cost)\b", re.IGNORECASE)
_RECORD_FLOOR = re.compile(r"\b(?:floor|minimum|at least)\b", re.IGNORECASE)
# The question asks for the test to be priced from a record it points to (a quote or note).
_PRICE_ASK = re.compile(r"\bprice\s+(?:the|it|this)\b|\bquotes?\b", re.IGNORECASE)


def check_reasoning(
    catalog: Catalog,
    request: Request,
    row: OutputRow,
    table: list[Candidate],
    trace: dict | None,
) -> list[Finding]:
    findings: list[Finding] = []
    by_pair = {item.pair: item for item in table}
    _metrics(request, row, by_pair, findings)
    _coverage(row, table, findings)
    _pooling(row, table, findings)
    _analyzed(catalog, request, row, findings)
    _proposed(request, row, findings)
    _feasibility(catalog, request, row, trace, findings)
    _rationale_numbers(catalog, request, row, table, trace, findings)
    _creative(catalog, request, row, trace, findings)
    _projection(request, row, table, trace, findings)
    return findings


def _metrics(request: Request, row: OutputRow, by_pair: dict[tuple[str, str], Candidate], findings: list[Finding]) -> None:
    for metric in row.metrics:
        pair = (metric.get("ad_variant_id"), (metric.get("scope") or {}).get("scope_id"))
        cand = by_pair.get(pair)
        label = f"{pair[0]} in {pair[1]}"
        if cand is None:
            findings.append(Finding("EV-R01", "FAIL", f"{label} is not a delivered pair in this case", "reasoning"))
            continue
        primary = metric.get("primary") or {}
        secondary = metric.get("secondary") or {}
        if not close(primary.get("value"), r2(cand.primary_value)):
            findings.append(Finding(
                "EV-R01", "FAIL",
                f"{label} primary value {primary.get('value')} != recomputed {r2(cand.primary_value)}",
                "reasoning",
            ))
        zero_denominator = (
            request.objective == "cost_per_outcome" and cand.primary_status == "confirmed"
            and cand.qualifying_outcomes == 0 and primary.get("status") == "unavailable"
            and primary.get("value") is None
        )  # output_json.md: unavailable covers a zero denominator; confirmed with a null ratio is also fine
        if primary.get("status") != cand.primary_status and not zero_denominator:
            confirmed_pending = {primary.get("status"), cand.primary_status} == {"confirmed", "pending"}
            findings.append(Finding(
                "EV-R01", "FAIL" if confirmed_pending else "WARN",
                f"{label} primary status {primary.get('status')} != recomputed {cand.primary_status}",
                "reasoning",
            ))
            if confirmed_pending or cand.primary_status == "pending" and primary.get("status") == "confirmed":
                findings.append(Finding(
                    "EV-R03", "FAIL",
                    f"{label} labels a pending primary as {primary.get('status')}",
                    "reasoning",
                ))
        _status_label("primary", label, primary.get("status"), cand.primary_status, findings)
        if secondary.get("name") != request.secondary_metric:
            findings.append(Finding("EV-R02", "FAIL", f"{label} secondary name does not match the request", "reasoning"))
        if secondary.get("operator") != request.secondary_operator:
            findings.append(Finding("EV-R02", "FAIL", f"{label} operator {secondary.get('operator')!r} != {request.secondary_operator}", "reasoning"))
        if not close(secondary.get("limit"), request.secondary_limit_pct):
            findings.append(Finding("EV-R02", "FAIL", f"{label} limit {secondary.get('limit')} != {request.secondary_limit_pct}", "reasoning"))
        if not close(secondary.get("value"), r2(cand.secondary_value)):
            findings.append(Finding(
                "EV-R02", "FAIL",
                f"{label} secondary value {secondary.get('value')} != recomputed {r2(cand.secondary_value)}",
                "reasoning",
            ))
        if secondary.get("meets_limit") != cand.meets_limit:
            findings.append(Finding(
                "EV-R02", "FAIL",
                f"{label} meets_limit {secondary.get('meets_limit')} != recomputed {cand.meets_limit}",
                "reasoning",
            ))
        if secondary.get("status") != cand.secondary_status:
            pending_relabel = cand.secondary_status == "pending" and secondary.get("status") == "confirmed"
            findings.append(Finding(
                "EV-R03", "FAIL" if pending_relabel else "WARN",
                f"{label} secondary status {secondary.get('status')} != recomputed {cand.secondary_status}",
                "reasoning",
            ))
        expected_unit = {"cost_per_outcome": "USD", "net_value": "USD", "max_confirmed_outcomes": "count"}.get(request.objective)
        if primary.get("name") != request.objective or primary.get("unit") != expected_unit:
            findings.append(Finding(
                "EV-R04", "WARN",
                f"{label} primary name/unit {primary.get('name')}/{primary.get('unit')} does not match {request.objective}/{expected_unit}",
                "reasoning",
            ))
        if secondary.get("unit") not in (None, "percent"):
            findings.append(Finding("EV-R04", "WARN", f"{label} secondary unit is {secondary.get('unit')!r}", "reasoning"))


def _status_label(which: str, label: str, reported: object, recomputed: str, findings: list[Finding]) -> None:
    if recomputed == "partial_window" and reported != "partial_window":
        findings.append(Finding(
            "EV-R03", "WARN",
            f"{label} {which} should be partial_window",
            "reasoning",
        ))


def _coverage(row: OutputRow, table: list[Candidate], findings: list[Finding]) -> None:
    expected = {item.pair for item in table if item.eligible}
    found: list[tuple[str, str]] = []
    for metric in row.metrics:
        pair = (metric.get("ad_variant_id"), (metric.get("scope") or {}).get("scope_id"))
        found.append(pair)
    duplicates = {pair for pair in found if found.count(pair) > 1}
    if duplicates:
        findings.append(Finding("EV-R05", "FAIL", f"duplicate metric entries {sorted(duplicates)}", "reasoning"))
    missing = expected - set(found)
    unexpected = set(found) - expected
    if missing or unexpected:
        findings.append(Finding(
            "EV-R05", "WARN",
            f"metric pairs differ from eligible deliveries; missing {sorted(missing)}, unexpected {sorted(unexpected)}",
            "reasoning",
        ))


def _pooling(row: OutputRow, table: list[Candidate], findings: list[Finding]) -> None:
    by_pair = {item.pair: item for item in table}
    for metric in row.metrics:
        pair = (metric.get("ad_variant_id"), (metric.get("scope") or {}).get("scope_id"))
        cand = by_pair.get(pair)
        status = (metric.get("primary") or {}).get("status")
        if cand and len(cand.definitions) > 1 and status == "confirmed":
            findings.append(Finding("EV-R06", "FAIL", f"{pair[0]} in {pair[1]} pools different measurement definitions", "reasoning"))
        if cand and len(cand.window_days) > 1 and (metric.get("secondary") or {}).get("status") == "confirmed":
            findings.append(Finding("EV-R06", "FAIL", f"{pair[0]} in {pair[1]} pools different secondary windows", "reasoning"))


def _analyzed(catalog: Catalog, request: Request, row: OutputRow, findings: list[Finding]) -> None:
    for comp in row.comparisons:
        if comp.get("status") != "analyzed":
            continue
        comparison_id = comp.get("comparison_id")
        arms = catalog.comparison_arms(comparison_id or "")
        visible = [arm for arm in arms if str(arm["reported_on"]) <= request.as_of.isoformat()]
        known = {arm["arm_id"] for arm in visible}
        if not visible:
            findings.append(Finding("EV-R07", "FAIL", f"{comparison_id} is not a visible comparison", "reasoning"))
            continue
        for arm_id in comp.get("arms") or []:
            if arm_id not in known:
                findings.append(Finding("EV-R07", "FAIL", f"arm {arm_id} is not a visible arm of {comparison_id}", "reasoning"))
        _arm_pool(catalog, request, visible, findings, comparison_id)
        finding = str(comp.get("finding") or "")
        if not _mentions_primary(finding, request) or not _mentions(finding, request.secondary_metric):
            findings.append(Finding(
                "EV-R07", "WARN",
                f"{comparison_id} finding does not mention both the primary and the secondary metric",
                "reasoning",
            ))
        _finding_numbers(catalog, request, visible, finding, comparison_id, findings)


def _arm_pool(catalog, request, arms, findings, comparison_id) -> None:
    for arm in arms:
        delivery = catalog.delivery(arm["delivery_id"])
        if delivery is None:
            continue
        # One arm can point at one delivery. Definitions are checked when several deliveries share an arm id.
    by_arm: dict[str, list] = {}
    for arm in arms:
        by_arm.setdefault(arm["arm_id"], []).append(arm)
    for arm_id, group in by_arm.items():
        deliveries = [catalog.delivery(arm["delivery_id"]) for arm in group]
        deliveries = [item for item in deliveries if item]
        table = candidates(catalog, request)
        defs = set()
        windows = set()
        for delivery in deliveries:
            for cand in table:
                if delivery["delivery_id"] in cand.delivery_ids:
                    defs.update(cand.definitions)
                    windows.update(cand.window_days)
        if len(defs) > 1 or len(windows) > 1:
            findings.append(Finding("EV-R06", "FAIL", f"{comparison_id} arm {arm_id} pools incompatible deliveries", "reasoning"))


def _finding_numbers(catalog, request, arms, finding, comparison_id, findings: list[Finding]) -> None:
    table = {item.pair: item for item in candidates(catalog, request)}
    arm_pairs = []
    for arm in arms:
        delivery = catalog.delivery(arm["delivery_id"])
        if delivery is not None and (delivery["ad_id"], delivery["scope_id"]) in table:
            arm_pairs.append(table[(delivery["ad_id"], delivery["scope_id"])])
    allowed = _arm_numbers(catalog, request, arms) + _derived(arm_pairs)
    allowed += [request.secondary_limit_pct, *plain_numbers(request.question)]
    stray = []
    for number in figures(finding):
        if not any(close(number, other) for other in allowed):
            stray.append(number)
    if stray:
        findings.append(Finding(
            "EV-R07", "WARN",
            f"{comparison_id} finding has numbers {stray} that do not match a recomputed arm value",
            "reasoning",
        ))


def _arm_numbers(catalog: Catalog, request: Request, arms) -> list[float]:
    table = {item.pair: item for item in candidates(catalog, request)}
    numbers: list[float] = []
    for arm in arms:
        delivery = catalog.delivery(arm["delivery_id"])
        if delivery is None:
            continue
        cand = table.get((delivery["ad_id"], delivery["scope_id"]))
        if cand is None:
            continue
        for value in (cand.primary_value, cand.secondary_value, cand.spend_usd, cand.qualifying_outcomes, cand.net_value_usd):
            if value is not None:
                numbers.append(float(value))
        if cand.numerator is not None:
            numbers.append(float(cand.numerator))
        if cand.denominator is not None:
            numbers.append(float(cand.denominator))
    return numbers


def _proposed(request: Request, row: OutputRow, findings: list[Finding]) -> None:
    for comp in row.comparisons:
        if comp.get("status") != "proposed":
            continue
        missing = [key for key in ("arms", "varied", "held_fixed", "decision_rule") if not comp.get(key)]
        if missing:
            findings.append(Finding("EV-R08", "WARN", f"proposed test is missing {missing}", "reasoning"))
            continue
        rule = str(comp.get("decision_rule") or "")
        if not _mentions_primary(rule, request) or not _mentions(rule, request.secondary_metric):
            findings.append(Finding(
                "EV-R08", "WARN",
                "decision_rule does not refer to both the primary and the secondary metric",
                "reasoning",
            ))


_PRIMARY_WORDS = {
    "cost_per_outcome": ("cost per", "per order", "cheaper", "cost", "$"),
    "net_value": ("net value", "net", "value per", "per dollar"),
    "max_confirmed_outcomes": ("outcomes", "per dollar", "per $", "more confirmed"),
}


def _mentions_primary(text: str, request: Request) -> bool:
    """The primary metric by its name, a common phrasing of the objective, or the success event."""
    if _mentions(text, request.objective) or _mentions(text, request.success_event):
        return True
    lowered = text.lower()
    return any(word in lowered for word in _PRIMARY_WORDS.get(request.objective, ()))


def _mentions(text: str, name: str) -> bool:
    lowered = text.lower().replace("_", " ")
    target = name.lower().replace("_", " ")
    if target in lowered or name.lower() in text.lower():
        return True
    tokens = [part for part in target.split() if len(part) > 4 and part not in ("count", "rate", "value")]
    return any(token in lowered for token in tokens)


def _feasibility(catalog, request, row, trace, findings: list[Finding]) -> None:
    price = _test_price(request, trace, findings, catalog, row)
    proposed = [comp for comp in row.comparisons if comp.get("status") == "proposed"]
    fields = ("estimated_cost_usd", "available_for_test_usd", "fits_budget")
    needed = _needed_by(trace)
    for comp in proposed:
        _fits_deadline(comp, trace, needed, findings)
    if price is None:
        for comp in proposed:
            present = [key for key in fields if key in comp]
            if present:
                findings.append(Finding(
                    "EV-R09", "FAIL",
                    f"feasibility fields {present} are present but the request states no test price",
                    "reasoning",
                ))
            elif _PRICE_ASK.search(request.question):
                findings.append(Finding(
                    "EV-R09", "WARN",
                    f"the request asks for the test to be priced, but the proposed test has no {list(fields)}",
                    "reasoning",
                ))
        return
    if price == "bad-extraction":
        findings.append(Finding("EV-R09", "N/A", "test arithmetic skipped because a stated price is not in the question", "reasoning"))
        return
    per_arm, fees, minimum, allowance = price
    allocated = sum(float(item.get("allocation_usd") or 0) for item in row.allocations)
    available = max(request.budget_usd - allocated, 0.0)
    for comp in proposed:
        present = [key for key in fields if key in comp]
        if len(present) < len(fields):
            findings.append(Finding("EV-R09", "FAIL", f"priced test is missing {[key for key in fields if key not in comp]}", "reasoning"))
            continue
        arms = len(comp.get("arms") or []) or 1
        cost = arms * per_arm + fees
        affordable = max(available - fees, 0.0) / arms
        fits = cost <= available + 1e-9
        if minimum is not None and (per_arm < minimum or affordable + 1e-9 < minimum):
            fits = False
        if allowance is not None and cost > allowance + 1e-9:
            fits = False
        if not close(comp.get("estimated_cost_usd"), cost):
            findings.append(Finding(
                "EV-R09", "FAIL",
                f"estimated_cost_usd {comp.get('estimated_cost_usd')} != {cost:g} ({arms} arms x {per_arm:g} + {fees:g})",
                "reasoning",
            ))
        if not close(comp.get("available_for_test_usd"), available):
            findings.append(Finding(
                "EV-R09", "FAIL",
                f"available_for_test_usd {comp.get('available_for_test_usd')} != {available:g}",
                "reasoning",
            ))
        if bool(comp.get("fits_budget")) != fits:
            findings.append(Finding("EV-R09", "FAIL", f"fits_budget {comp.get('fits_budget')} != recomputed {fits}", "reasoning"))


def _fits_deadline(comp: dict, trace: dict | None, needed, findings: list[Finding]) -> None:
    """output_json.md: fits_deadline belongs to a request that gives a deadline for the test result,
    whether or not it gives a price."""
    if "fits_deadline" not in comp:
        return
    if needed is None:
        findings.append(Finding("EV-R09", "FAIL", "fits_deadline is set but the request has no result-needed-by date", "reasoning"))
        return
    recomputed = _deadline(trace, needed, comp)
    if recomputed is None:
        findings.append(Finding("EV-R09", "FAIL", "fits_deadline cannot be recomputed without start, delivery and settle days", "reasoning"))
    elif bool(comp.get("fits_deadline")) != recomputed:
        findings.append(Finding("EV-R09", "FAIL", f"fits_deadline {comp.get('fits_deadline')} != recomputed {recomputed}", "reasoning"))
    stated_needed = comp.get("result_needed_by")
    if stated_needed is not None and str(stated_needed) != str(needed):
        findings.append(Finding("EV-R09", "FAIL", f"result_needed_by {stated_needed} != the request's {needed}", "reasoning"))


def _test_price(request: Request, trace: dict | None, findings: list[Finding], catalog=None, row=None):
    """The test price: from the question, else from a signed ad-limit record the row cites."""
    facts = (trace or {}).get("facts") or {}
    pricing = facts.get("test_pricing") or {}
    record = _record_price(catalog, request, row) if catalog is not None and row is not None else None
    if pricing.get("per_arm_usd") is not None:
        per_arm = float(pricing["per_arm_usd"])
        if not _literal(per_arm, request.question) and record is not None and close(record[0], per_arm):
            return record  # the price is in a cited record, not in the question
        if not _literal(per_arm, request.question):
            findings.append(Finding("EV-T07", "WARN", f"extracted per-arm price {per_arm:g} is not in the question", "trace"))
            return "bad-extraction"
        fees = float(pricing.get("one_time_fees_usd") or 0)
        minimum = pricing.get("min_per_arm_usd")
        minimum = None if minimum is None else float(minimum)
        return per_arm, fees, minimum, None
    match = _PER_ARM.search(request.question)
    if not match:
        return record
    per_arm = float(match.group(1))
    lowered = request.question.lower()
    minimum = per_arm if "minimum" in lowered or "at least" in lowered else None
    fee = _FEE.search(request.question)
    fees = float(fee.group(1) or fee.group(2)) if fee else 0.0
    return per_arm, fees, minimum, None


def _record_price(catalog, request: Request, row) -> tuple[float, float, float | None, None] | None:
    """One per-arm price and setup fee stated by the ad-limit records the row cites, reported by
    as_of. A per-arm figure with no word on the fee, or records that disagree, give nothing."""
    found: set[tuple[float, float, bool]] = set()
    for ref in row.evidence or []:
        source = ref.get("source_id") if isinstance(ref, dict) else None
        limit = catalog.limit(source) if isinstance(source, str) else None
        if not limit or str(limit.get("reported_on") or "") > request.as_of.isoformat():
            continue
        reason = str(limit.get("reason") or "")
        per_arm = _RECORD_PER_ARM.search(reason)
        if not per_arm:
            continue
        fee = _RECORD_FEE.search(reason)
        if fee:
            fee_usd = float(fee.group(1) or fee.group(2))
        elif _RECORD_NO_FEE.search(reason):
            fee_usd = 0.0
        else:
            continue
        found.add((float(per_arm.group(1)), fee_usd, bool(_RECORD_FLOOR.search(reason))))
    if len(found) != 1:
        return None
    per_arm_usd, fee_usd, floor = found.pop()
    return per_arm_usd, fee_usd, (per_arm_usd if floor else None), None


def _literal(number: float, text: str) -> bool:
    token = str(int(number)) if float(number).is_integer() else str(number)
    return token in text


def _needed_by(trace: dict | None):
    facts = (trace or {}).get("facts") or {}
    return facts.get("result_needed_by") or None


def _deadline(trace: dict | None, needed, comp: dict | None = None) -> bool | None:
    """Whether start + delivery + settle days lands on or before ``needed``. The timing comes from
    the trace facts, else from the test's own fields (a quote in a cited record gives the slot and
    days; the date it must beat is still the request's)."""
    facts = (trace or {}).get("facts") or {}
    comp = comp or {}
    start = facts.get("start_on") or comp.get("start_on")
    delivery_days = facts.get("delivery_days")
    settle_days = facts.get("settle_days")
    if delivery_days is None or settle_days is None:
        delivery_days, settle_days = comp.get("delivery_days"), comp.get("settle_days")
    if not start or delivery_days is None or settle_days is None:
        return None
    from datetime import date, timedelta
    ready = date.fromisoformat(str(start)) + timedelta(days=int(delivery_days) + int(settle_days))
    return ready <= date.fromisoformat(str(needed))


def _rationale_numbers(catalog, request, row, table, trace, findings: list[Finding]) -> None:
    allowed = supported_numbers(catalog, request, row, table, trace)
    stray = []
    for number in figures(row.rationale):
        if not any(close(number, other) for other in allowed):
            stray.append(number)
    if stray:
        findings.append(Finding(
            "EV-R10", "WARN",
            f"rationale figures {stray} match no recomputed value, request number or cited cap",
            "reasoning",
        ))


def supported_numbers(catalog, request, row, table, trace: dict | None = None) -> list[float]:
    """Every figure a rationale may quote: recomputed values, what follows from them, request numbers, caps,
    and the test feasibility figures recomputed as EV-R09 does."""
    allowed: list[float] = [
        request.budget_usd, request.secondary_limit_pct,
        float(row.unallocated) if row.unallocated is not None else 0.0,
    ]
    brief = catalog.briefs.get(request.campaign_id)
    if brief:
        allowed.extend([brief.total_budget_usd, brief.testing_allowance_usd])
    for cand in table:
        for value in (
            cand.primary_value, cand.secondary_value, cand.spend_usd, cand.qualifying_outcomes,
            cand.ad_limit_usd, cand.scope_cap_usd, cand.capacity_cap_usd, cand.net_value_usd,
            cand.numerator, cand.denominator,
        ):
            if value is not None:
                allowed.append(float(value))
    by_pair = {item.pair: item for item in table}
    for alloc in row.allocations:
        if alloc.get("allocation_usd") is not None:
            amount = float(alloc["allocation_usd"])
            allowed.append(amount)
            cand = by_pair.get((alloc.get("ad_variant_id"), (alloc.get("scope") or {}).get("scope_id")))
            if cand is not None and cand.pair_cap_usd is not None:
                allowed.append(cand.pair_cap_usd - amount)  # room left under the cap
    allowed += _derived(table) + plain_numbers(request.question)
    if request.outcome_value_usd is not None:
        unit = request.outcome_value_usd - (request.incentive_cost_usd or 0.0)
        allowed.append(unit)
        for cand in table:  # net value if one credited outcome more or less (a common ask)
            if cand.net_value_usd is not None:
                for delta in (-unit, unit):
                    allowed.append(cand.net_value_usd + delta)
                    if cand.spend_usd:
                        allowed.append((cand.net_value_usd + delta) / cand.spend_usd)
    allowed += funnel_rates(catalog, request, table)
    allowed += test_figures(request, row, trace, catalog)
    return allowed


def funnel_rates(catalog, request, table) -> list[float]:
    """Percent rates between any two reported event counts of one pair (for example qualifying
    orders out of checkout starts), from the latest snapshots at the cutoff, summed over the
    pair's deliveries. Recomputed from the outcome reports, not taken from the row."""
    counts: dict[str, dict[str, int]] = {}
    for snap in catalog.latest_outcomes(request.as_of):
        if snap.get("count") is not None:
            counts.setdefault(snap["delivery_id"], {})[snap["event"]] = int(snap["count"])
    out: list[float] = []
    for cand in table:
        totals: dict[str, int] = {}
        for delivery_id in cand.delivery_ids:
            for event, count in counts.get(delivery_id, {}).items():
                totals[event] = totals.get(event, 0) + count
        values = sorted(set(totals.values()))
        for part, whole in combinations(values, 2):
            if whole:
                out.append(part / whole * 100)
    return out


def test_figures(request, row, trace: dict | None, catalog=None) -> list[float]:
    """Feasibility figures for each proposed test, recomputed from the stated price as in EV-R09:
    cost, money available after the rollout, what each arm could afford, the room left after the
    test, and any shortfall against the cost or the per-arm minimum. The row's own fields are not
    trusted; a price the question does not state gives nothing."""
    price = _test_price(request, trace, [], catalog, row)  # EV-R09 reports extraction problems; do not repeat them
    if price is None or price == "bad-extraction":
        return []
    per_arm, fees, minimum, _allowance = price
    allocated = sum(float(item.get("allocation_usd") or 0) for item in row.allocations)
    available = max(request.budget_usd - allocated, 0.0)
    out: list[float] = [per_arm, available]
    if fees:
        out.append(fees)
    for comp in row.comparisons:
        if comp.get("status") != "proposed":
            continue
        arms = len(comp.get("arms") or []) or 1
        cost = arms * per_arm + fees
        affordable = max(available - fees, 0.0) / arms
        out += [cost, affordable, abs(available - cost)]
        if minimum is not None:
            per_arm_short = max(minimum - affordable, 0.0)
            out += [minimum, per_arm_short, per_arm_short * arms, abs(affordable - minimum) * arms]
    return out


def _creative(catalog: Catalog, request: Request, row: OutputRow, trace: dict | None, findings: list[Finding]) -> None:
    for item in row.creatives:
        ad_id = item.get("ad_variant_id")
        if not isinstance(ad_id, str):
            continue
        kind = catalog.media_kind(ad_id)
        text = " ".join(str(item.get(key) or "") for key in ("element", "proposed_change", "reference", "reason"))
        element = str(item.get("element") or "")
        visual_element = bool(_VISUAL_ELEMENT.search(element))
        if visual_element and not re.search(r"\b(frame|scene|shot|image|video|carousel)\b", element, re.IGNORECASE):
            visual_element = not _COPY_ELEMENT.search(element)  # "opening" alone: copy if a copy word goes with it
        timestamp = bool(_TS.search(str(item.get("reference") or "")))
        if timestamp and _source_is_other_video(catalog, item.get("source_id"), ad_id):
            timestamp = False  # the timestamp is in the cited source creative, not in this ad
        visual = timestamp or visual_element
        if kind in ("text", "missing") and visual:
            findings.append(Finding(
                "EV-R11", "FAIL",
                f"{ad_id} is {kind} media and the recommendation makes a visual claim",
                "reasoning",
            ))
            continue
        reference = str(item.get("reference") or "")
        span = _span_ms(reference)
        if span and kind == "video":
            start, end = span
            segments = _segments(catalog, request, ad_id)
            duration = max((seg["segment_end_ms"] for seg in segments), default=None)
            overlaps = any(start < seg["segment_end_ms"] and end > seg["segment_start_ms"] for seg in segments)
            frames = _frame_windows(trace, ad_id)
            overlaps_frame = any(start < stop and end > begin for begin, stop in frames)
            if duration is not None and end > duration and not overlaps and not overlaps_frame:
                findings.append(Finding("EV-R11", "WARN", f"{ad_id} reference {reference} is past the last reported segment", "reasoning"))
            elif segments and not overlaps and not overlaps_frame:
                findings.append(Finding("EV-R11", "WARN", f"{ad_id} reference {reference} does not overlap a segment or an inspected frame", "reasoning"))
        card = _CARD.search(text)
        if card and kind == "carousel" and int(card.group(1)) > catalog.card_count(ad_id):
            findings.append(Finding("EV-R11", "WARN", f"{ad_id} card {card.group(1)} is past the card count", "reasoning"))


def _span_ms(reference: str) -> tuple[int, int] | None:
    match = _TS.search(reference)
    if not match:
        return None
    start = _ms(match.group(1), match.group(2), match.group(3))
    if match.group(4):
        end = _ms(match.group(4), match.group(5), match.group(6))
    else:
        end = start + 1
    return start, max(end, start + 1)


def _ms(minutes: str, seconds: str, fraction: str | None) -> int:
    value = int(minutes) * 60 + int(seconds)
    if fraction:
        value += float(f"0.{fraction}")
    return int(round(value * 1000))


def _source_is_other_video(catalog: Catalog, source_id, ad_id: str) -> bool:
    """True when ``source_id`` is a video segment of a different ad: a recommendation may borrow
    wording from another creative's scene and cite where it came from."""
    if not isinstance(source_id, str):
        return False
    segment = catalog.segment(source_id)
    if segment is None:
        return False
    delivery = catalog.delivery(segment["delivery_id"])
    return bool(delivery) and delivery["ad_id"] != ad_id


def _segments(catalog: Catalog, request: Request, ad_id: str) -> list[dict]:
    delivery_ids = {
        delivery["delivery_id"]
        for delivery in catalog.visible_deliveries(request.case_id, request.as_of)
        if delivery["ad_id"] == ad_id
    }
    return [
        segment for segment in catalog._segment_rows.values()
        if segment["delivery_id"] in delivery_ids and str(segment["reported_on"]) <= request.as_of.isoformat()
    ]


def _frame_windows(trace: dict | None, ad_id: str) -> list[tuple[int, int]]:
    windows = []
    for event in (trace or {}).get("events") or []:
        if event.get("kind") != "tool_result" or event.get("name") != "inspect_media":
            continue
        blob = str(event.get("result"))
        if ad_id not in blob:
            continue
        for match in _TS.finditer(blob):
            span = _span_ms(match.group(0))
            if span:
                windows.append(span)
    return windows


def _projection(request, row, table, trace, findings: list[Finding]) -> None:
    facts = (trace or {}).get("facts") or {}
    quotes = facts.get("block_quotes") or []
    wants = bool(facts.get("projection_rule")) or any(
        (ask.get("kind") == "projection") for ask in (facts.get("asks") or []) if isinstance(ask, dict)
    )
    projected = [
        metric for metric in row.metrics
        if (metric.get("primary") or {}).get("status") == "projected"
    ]
    if not wants and not projected:
        return
    by_pair = {item.pair: item for item in table}
    if wants and quotes and not projected:
        findings.append(Finding("EV-R12", "WARN", "the request asks for a projection and the row has none", "reasoning"))
    for metric in projected:
        pair = (metric.get("ad_variant_id"), (metric.get("scope") or {}).get("scope_id"))
        cand = by_pair.get(pair)
        quote = next((
            float(item["block_usd"]) for item in quotes
            if item.get("ad_id") == pair[0] and item.get("scope_id") in (None, pair[1])
        ), None)
        if cand is None or quote is None:
            findings.append(Finding("EV-R12", "FAIL", f"projected value for {pair[0]} has no quoted block to check", "reasoning"))
            continue
        value, status = project_block(cand.spend_usd, cand.qualifying_outcomes, quote, cand.primary_status)
        reported = (metric.get("primary") or {}).get("value")
        if status != "projected" or not close(reported, value):
            findings.append(Finding(
                "EV-R12", "FAIL",
                f"projected {reported} != recomputed {value} ({status})",
                "reasoning",
            ))


def _derived(table: list[Candidate], max_subset: int = 10) -> list[float]:
    """Figures a plan may state that come from the recomputed pairs by plain arithmetic:
    totals and pooled cost over several pairs, outcomes per dollar and per $100, net value per
    dollar, a one-event sensitivity on the secondary or the outcomes, and the difference or
    relative change between two pairs."""
    out: list[float] = []
    rows = [c for c in table if c.spend_usd is not None and c.qualifying_outcomes is not None]
    for c in table:
        if c.net_per_dollar is not None:
            out.append(c.net_per_dollar)
        if c.spend_usd and c.qualifying_outcomes is not None:
            out += [c.qualifying_outcomes / c.spend_usd, c.qualifying_outcomes / c.spend_usd * 100]
        if c.spend_usd and c.qualifying_outcomes:
            out.append(c.spend_usd / (c.qualifying_outcomes - 1) if c.qualifying_outcomes > 1 else c.spend_usd)
        if c.numerator is not None and c.denominator:
            out += [(c.numerator + d) / c.denominator * 100 for d in (-1, 1)]
            out += [c.numerator / (c.denominator + d) * 100 for d in (-1, 1) if c.denominator + d > 0]
    if len(rows) <= max_subset:
        groups = [g for size in range(2, len(rows) + 1) for g in combinations(rows, size)]
    else:  # too many pairs for every subset: any two pairs, and each ad's or scope's pairs together
        groups = list(combinations(rows, 2))
        for key in ("ad_id", "scope_id"):
            by: dict[str, list[Candidate]] = {}
            for c in rows:
                by.setdefault(getattr(c, key), []).append(c)
            groups += [tuple(g) for g in by.values() if len(g) > 2]
    if groups:
        for group in groups:
                spend = sum(c.spend_usd for c in group)
                outcomes = sum(c.qualifying_outcomes for c in group)
                out += [spend, float(outcomes)]
                if outcomes:
                    out.append(spend / outcomes)
                if spend:
                    out += [outcomes / spend * 100]
    for field in ("primary_value", "qualifying_outcomes", "spend_usd", "secondary_value", "net_value_usd"):
        values = [getattr(c, field) for c in table if getattr(c, field) is not None]
        for a, b in combinations(values, 2):
            out.append(abs(a - b))
            for x, y in ((a, b), (b, a)):
                if y:
                    out.append((x - y) / y * 100)
    return out
