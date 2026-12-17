"""Evidence checks (EV-E). Facts come from the catalog, not from the agent's calculator."""

from __future__ import annotations

import re
from datetime import date

from evaluation.catalog import Catalog, Request
from evaluation.checks.recompute import Candidate
from evaluation.findings import Finding
from evaluation.rows import OutputRow


_PREFIXES = (
    ("outcome-report_", "outcome"),
    ("secondary-report_", "secondary"),
    ("video-segment_", "segment"),
    ("ad-limit_", "limit"),
    ("ab-test_", "ab"),
    ("delivery_", "delivery"),
    ("campaign_", "campaign"),
    ("scope_", "scope"),
    ("case_", "case"),
    ("arm_", "arm"),
    ("ad_", "ad"),
)
_ID_RE = re.compile(
    r"\b(?:outcome-report|secondary-report|video-segment|ad-limit|ab-test|delivery|campaign|scope|case|arm|ad)_[A-Za-z0-9]+\b"
)


def classify(source_id: str) -> str | None:
    for prefix, kind in _PREFIXES:
        if source_id.startswith(prefix):
            return kind
    return None


def check_evidence(
    catalog: Catalog,
    request: Request,
    row: OutputRow,
    table: list[Candidate],
    trace: dict | None,
    *,
    skip_trace: bool,
) -> list[Finding]:
    findings: list[Finding] = []
    if not skip_trace:
        _brief(request, trace, findings)
    cited = _cited(row)
    by_pair = {item.pair: item for item in table}
    returned = _returned_ids(trace) if trace else set()
    for source_id, where in cited:
        kind = classify(source_id)
        record = _lookup(catalog, source_id, kind)
        if record is None or kind is None:
            findings.append(Finding("EV-E02", "FAIL", f"{where} cites {source_id}, which does not exist", "evidence"))
            continue
        if not _belongs(catalog, request, source_id, kind, record):
            findings.append(Finding("EV-E03", "FAIL", f"{source_id} is not a record of this case", "evidence"))
        elif not _visible(record, kind, request.as_of):
            findings.append(Finding(
                "EV-E04", "FAIL",
                f"{source_id} was reported after {request.as_of.isoformat()}",
                "evidence",
            ))
        if not skip_trace and source_id != request.case_id and source_id not in returned:
            findings.append(Finding("EV-E05", "FAIL", f"{source_id} was not returned by a tool in this trace", "evidence"))
        if kind in ("outcome", "secondary"):
            _superseded(catalog, request, row, source_id, kind, record, findings)
    for item in row.evidence:
        if not str(item.get("detail") or "").strip():
            findings.append(Finding("EV-E12", "WARN", f"evidence {item.get('source_id')} has an empty detail", "evidence"))
    _funded_backing(row, by_pair, findings)
    _limit_cited(row, by_pair, findings)
    _comparisons_used(catalog, request, row, findings)
    _creative_source(row, findings)
    _peers(catalog, request, cited, findings)
    return findings


def _cited(row: OutputRow) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for item in row.evidence:
        source_id = item.get("source_id")
        if isinstance(source_id, str) and source_id:
            found.append((source_id, "evidence"))
    for item in row.creatives:
        source_id = item.get("source_id")
        if isinstance(source_id, str) and source_id:
            found.append((source_id, "creative recommendation"))
    return found


def _lookup(catalog: Catalog, source_id: str, kind: str | None) -> dict | None:
    if kind == "outcome":
        return catalog.outcome(source_id)
    if kind == "secondary":
        return catalog.secondary(source_id)
    if kind == "segment":
        return catalog.segment(source_id)
    if kind == "limit":
        return catalog.limit(source_id)
    if kind == "delivery":
        return catalog.delivery(source_id)
    if kind == "scope":
        return catalog._scope_rows.get(source_id)
    if kind == "ad":
        return catalog.ad(source_id)
    if kind == "case":
        return {"case_id": source_id} if source_id in catalog.requests else None
    if kind == "campaign":
        return {"campaign_id": source_id} if source_id in catalog.briefs or any(
            ad["campaign_id"] == source_id for ad in catalog._ad_rows.values()
        ) else None
    if kind == "ab":
        arms = catalog.comparison_arms(source_id)
        return {"comparison_id": source_id, "arms": arms} if arms else None
    if kind == "arm":
        arm = catalog.arm(source_id)
        return dict(arm) if arm is not None else None
    return None


def _belongs(catalog: Catalog, request: Request, source_id: str, kind: str, record: dict) -> bool:
    client = {scope["scope_id"] for scope in catalog.scopes_for(request.case_id)}
    peer_ads = catalog.peer_ad_ids(request.campaign_id)
    if kind == "case":
        return source_id == request.case_id
    if kind == "campaign":
        return source_id == request.campaign_id
    if kind == "scope":
        if record.get("case_id") == request.case_id:
            return True
        return _scope_of_peer(catalog, record["scope_id"], peer_ads)
    if kind == "ad":
        return record.get("campaign_id") == request.campaign_id
    if kind == "delivery":
        return record.get("scope_id") in client or record.get("ad_id") in peer_ads
    if kind in ("outcome", "secondary", "segment"):
        delivery = catalog.delivery(record["delivery_id"])
        return bool(delivery and _belongs(catalog, request, delivery["delivery_id"], "delivery", delivery))
    if kind == "limit":
        return record.get("scope_id") in client
    if kind == "ab":
        return any(_delivery_in_client(catalog, arm["delivery_id"], client) for arm in record.get("arms", ()))
    if kind == "arm":
        return _delivery_in_client(catalog, record.get("delivery_id"), client) or _belongs(
            catalog, request, record.get("comparison_id", ""), "ab",
            _lookup(catalog, record.get("comparison_id", ""), "ab") or {},
        )
    return False


def _scope_of_peer(catalog: Catalog, scope_id: str, peer_ads: set[str]) -> bool:
    return any(
        delivery["scope_id"] == scope_id and delivery["ad_id"] in peer_ads
        for delivery in catalog._delivery_rows.values()
    )


def _delivery_in_client(catalog: Catalog, delivery_id: str | None, client: set[str]) -> bool:
    delivery = catalog.delivery(delivery_id or "")
    return bool(delivery and delivery["scope_id"] in client)


def _visible(record: dict, kind: str, as_of: date) -> bool:
    if kind == "delivery":
        return str(record.get("delivery_date")) <= as_of.isoformat()
    if kind in ("outcome", "secondary", "segment", "limit", "arm"):
        return str(record.get("reported_on")) <= as_of.isoformat()
    if kind == "ab":
        arms = record.get("arms") or []
        return any(str(arm["reported_on"]) <= as_of.isoformat() for arm in arms)
    return True


def _superseded(catalog, request, row, source_id, kind, record, findings: list[Finding]) -> None:
    delivery_id = record.get("delivery_id")
    if not delivery_id:
        return
    if kind == "outcome" and record.get("event") != request.success_event:
        return
    if kind == "secondary" and record.get("metric") != request.secondary_metric:
        return
    latest = catalog.latest_outcomes(request.as_of) if kind == "outcome" else catalog.latest_secondary(request.as_of)
    key = "event" if kind == "outcome" else "metric"
    current = [
        snap for snap in latest
        if snap["delivery_id"] == delivery_id and snap.get(key) == record.get(key)
    ]
    if not current or current[0]["report_id"] == source_id:
        return
    old_value = _snapshot_value(kind, record)
    current_value = _snapshot_value(kind, current[0])
    if old_value is None or old_value == current_value:
        return
    for metric in row.metrics:
        reported = metric.get("primary" if kind == "outcome" else "secondary", {}).get("value")
        if reported is not None and abs(float(reported) - float(old_value)) <= 0.01:
            if abs(float(reported) - float(current_value)) > 0.01:
                findings.append(Finding(
                    "EV-E11", "WARN",
                    f"{source_id} is an older snapshot and the reported value matches it rather than the latest",
                    "evidence",
                ))
                return


def _snapshot_value(kind: str, record: dict) -> float | None:
    if kind == "outcome":
        count = record.get("count")
        return None if count is None else float(count)
    numerator, denominator = record.get("numerator"), record.get("denominator")
    if numerator is None or not denominator:
        return None
    return 100.0 * float(numerator) / float(denominator)


def _funded_backing(row: OutputRow, by_pair: dict, findings: list[Finding]) -> None:
    cited = {source_id for source_id, _where in _cited(row)}
    for alloc in row.allocations:
        pair = (alloc.get("ad_variant_id"), (alloc.get("scope") or {}).get("scope_id"))
        cand = by_pair.get(pair)
        if cand is None:
            continue
        outcome_ids = set(cand.outcome_report_ids)
        secondary_ids = set(cand.secondary_report_ids)
        if outcome_ids and not (cited & outcome_ids):
            findings.append(Finding(
                "EV-E06", "FAIL",
                f"{pair[0]} in {pair[1]} is funded without an outcome report citation",
                "evidence",
            ))
        elif secondary_ids and not (cited & secondary_ids):
            findings.append(Finding(
                "EV-E06", "WARN",
                f"{pair[0]} in {pair[1]} is funded without its secondary report citation",
                "evidence",
            ))


def _limit_cited(row: OutputRow, by_pair: dict, findings: list[Finding]) -> None:
    cited = {source_id for source_id, _where in _cited(row)}
    scope_totals: dict[str, float] = {}
    for alloc in row.allocations:
        scope_id = (alloc.get("scope") or {}).get("scope_id")
        scope_totals[scope_id] = scope_totals.get(scope_id, 0) + float(alloc.get("allocation_usd") or 0)
    for alloc in row.allocations:
        pair = (alloc.get("ad_variant_id"), (alloc.get("scope") or {}).get("scope_id"))
        cand = by_pair.get(pair)
        if cand is None:
            continue
        if cand.current_limit_id and cand.current_limit_id not in cited:
            findings.append(Finding(
                "EV-E07", "WARN",
                f"{pair[0]} in {pair[1]} has current limit {cand.current_limit_id}, which is not cited",
                "evidence",
            ))
        amount = float(alloc.get("allocation_usd") or 0)
        scope_cap = cand.scope_cap_usd
        if scope_cap is not None and scope_totals.get(pair[1], 0) >= scope_cap - 0.005 and pair[1] not in cited:
            findings.append(Finding(
                "EV-E07", "WARN",
                f"the scope cap binds {pair[1]} and the scope is not cited",
                "evidence",
            ))


def _comparisons_used(catalog: Catalog, request: Request, row: OutputRow, findings: list[Finding]) -> None:
    funded_scopes = {(alloc.get("scope") or {}).get("scope_id") for alloc in row.allocations}
    analyzed = {
        comp.get("comparison_id")
        for comp in row.comparisons
        if comp.get("status") == "analyzed" and comp.get("comparison_id")
    }
    cited = {source_id for source_id, _where in _cited(row)}
    seen: set[str] = set()
    for delivery in catalog.visible_deliveries(request.case_id, request.as_of):
        if delivery["scope_id"] not in funded_scopes:
            continue
        for arm in catalog._arms_by_delivery.get(delivery["delivery_id"], ()):
            if str(arm["reported_on"]) > request.as_of.isoformat():
                continue
            comparison_id = arm["comparison_id"]
            if comparison_id in seen:
                continue
            seen.add(comparison_id)
            if comparison_id not in analyzed or comparison_id not in cited:
                findings.append(Finding(
                    "EV-E08", "WARN",
                    f"{comparison_id} is a completed test on funded scope {delivery['scope_id']} and is not used",
                    "evidence",
                ))


def _creative_source(row: OutputRow, findings: list[Finding]) -> None:
    cited = {source_id for source_id, _where in _cited(row)}
    for item in row.creatives:
        if not item.get("reference"):
            continue
        source_id = item.get("source_id")
        ad_id = item.get("ad_variant_id")
        if source_id or (isinstance(ad_id, str) and ad_id in cited):
            continue
        findings.append(Finding(
            "EV-E09", "WARN",
            "a creative recommendation quotes a reference without a source_id or an evidence ref for the ad",
            "evidence",
        ))


def _peers(catalog: Catalog, request: Request, cited: list[tuple[str, str]], findings: list[Finding]) -> None:
    peers = catalog.peer_ad_ids(request.campaign_id)
    named = []
    for source_id, _where in cited:
        kind = classify(source_id)
        if kind == "ad" and source_id in peers:
            named.append(source_id)
        if kind == "delivery":
            delivery = catalog.delivery(source_id)
            if delivery and delivery["ad_id"] in peers:
                named.append(source_id)
    if named:
        findings.append(Finding(
            "EV-E10", "INFO",
            f"peer records cited for the judge: {sorted(set(named))}",
            "evidence",
        ))


def _brief(request: Request, trace: dict | None, findings: list[Finding]) -> None:
    if not trace:
        findings.append(Finding("EV-E01", "FAIL", "no trace, so the brief retrieval cannot be checked", "evidence"))
        return
    overview = str(trace.get("overview") or "")
    called = False
    for event in trace.get("events") or []:
        for call in event.get("tool_calls") or []:
            if call.get("name") in ("get_brief", "read_brief") and request.campaign_id in str(call.get("input")):
                called = True
    if request.campaign_id in overview or called:
        return
    findings.append(Finding("EV-E01", "FAIL", f"the brief for {request.campaign_id} was not retrieved", "evidence"))


def _returned_ids(trace: dict | None) -> set[str]:
    if not trace:
        return set()
    blob = str(trace.get("overview") or "")
    for event in trace.get("events") or []:
        if event.get("kind") == "tool_result":
            blob += "\n" + str(event.get("result"))
    return set(_ID_RE.findall(blob))
