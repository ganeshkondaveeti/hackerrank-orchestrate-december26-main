"""Trace and process checks (EV-T)."""

from __future__ import annotations

import re

from evaluation.catalog import Request
from evaluation.findings import Finding
from evaluation.numbers import close
from evaluation.rows import OutputRow


_NUMBER_RE = re.compile(r"\$\s*(\d[\d,]*(?:\.\d+)?)|\b(\d{4}-\d{2}-\d{2})\b")
_ASKS_NEEDING_NUMBER = {"cushion_pp", "per_100_spend", "sensitivity"}
_ASKS_NEEDING_PAIR = {"explain_block", "pending_candidate"}


def check_trace(request: Request, row: OutputRow, trace: dict | None) -> list[Finding]:
    if trace is None:
        return [Finding("EV-T01", "FAIL", "no trace for this case", "trace")]
    findings: list[Finding] = []
    if not isinstance(trace, dict) or trace.get("case_id") not in (None, request.case_id):
        findings.append(Finding("EV-T01", "FAIL", "trace is missing or belongs to another case", "trace"))
        return findings
    events = list(trace.get("events") or [])
    _check_plan(events, findings)
    _reconciliation(row, events, findings)
    _turns(events, findings)
    _stops(trace, events, findings)
    _asks(request, row, trace, events, findings)
    _extraction(request, trace, findings)
    _fetched_tests(request, row, events, findings)
    _inspected(row, events, findings)
    return findings


def _check_plan(events: list[dict], findings: list[Finding]) -> None:
    submit_at = next((
        index for index, event in enumerate(events)
        if event.get("kind") == "tool_result" and event.get("name") == "submit_plan"
        and (event.get("result") or {}).get("status") == "accepted"
    ), None)
    reviews = []
    for index, event in enumerate(events):
        if event.get("kind") == "review":
            reviews.append((index, bool(event.get("ok"))))
        if event.get("kind") == "tool_result" and event.get("name") == "check_plan":
            status = str((event.get("result") or {}).get("status") or "")
            reviews.append((index, status in {"OK", "ok", "accepted"} and not event.get("is_error")))
    prior = [ok for index, ok in reviews if submit_at is None or index <= submit_at]
    if not prior:
        findings.append(Finding("EV-T02", "FAIL", "no check_plan review before submit_plan", "trace"))
    elif not prior[-1]:
        findings.append(Finding("EV-T02", "FAIL", "the last check_plan before submit_plan was not OK", "trace"))


def _reconciliation(row: OutputRow, events: list[dict], findings: list[Finding]) -> None:
    entries = []
    rounds = 0
    for event in events:
        if event.get("kind") == "review" and not event.get("ok"):
            rounds += 1
        if event.get("kind") != "tool_result":
            continue
        _collect_calcs(event.get("result"), entries)
    findings.append(Finding("EV-T03", "INFO", f"{rounds} correction round(s); {len(entries)} calculator results", "trace"))
    missing = []
    for metric in row.metrics:
        if not any(_same_metric(metric, entry) for entry in entries):
            pair = (metric.get("ad_variant_id"), (metric.get("scope") or {}).get("scope_id"))
            missing.append(pair)
    if missing and row.metrics:
        findings.append(Finding(
            "EV-T03", "FAIL",
            f"no calculator result matches {missing[:4]}",
            "trace",
        ))


def _collect_calcs(value, entries: list[dict]) -> None:
    if isinstance(value, dict):
        result_id = str(value.get("result_id") or "")
        if result_id.startswith("calc_") and isinstance(value.get("decision_entry"), dict):
            entries.append(value["decision_entry"])
        for child in value.values():
            _collect_calcs(child, entries)
    elif isinstance(value, list):
        for child in value:
            _collect_calcs(child, entries)


def _same_metric(metric: dict, entry: dict) -> bool:
    if metric.get("ad_variant_id") != entry.get("ad_variant_id"):
        return False
    if (metric.get("scope") or {}).get("scope_id") != (entry.get("scope") or {}).get("scope_id"):
        return False
    primary = metric.get("primary") or {}
    other = entry.get("primary") or {}
    if primary.get("status") != other.get("status"):
        return False
    if not close(primary.get("value"), other.get("value")):
        return False
    return True


def _turns(events: list[dict], findings: list[Finding]) -> None:
    forced = [event for event in events if event.get("kind") == "final_request"]
    if not forced:
        return
    findings.append(Finding(
        "EV-T04", "WARN",
        "the turn limit forced a submit-now turn",
        "trace",
    ))


def _stops(trace: dict, events: list[dict], findings: list[Finding]) -> None:
    reasons = []
    for call in trace.get("calls") or []:
        if call.get("stop_reason") in {"refusal", "max_tokens"}:
            reasons.append(call["stop_reason"])
    for event in events:
        if event.get("stop_reason") in {"refusal", "max_tokens"}:
            reasons.append(event["stop_reason"])
        if event.get("kind") == "tool_result" and event.get("is_error"):
            reasons.append(f"tool error {event.get('name')}")
    if reasons:
        findings.append(Finding("EV-T05", "INFO", f"stop notes: {reasons[:6]}", "trace"))


def _asks(request: Request, row: OutputRow, trace: dict, events: list[dict], findings: list[Finding]) -> None:
    facts = trace.get("facts") or {}
    blob = row.rationale or ""
    calc_ids = _calc_ids(events)
    for ask in facts.get("asks") or []:
        if not isinstance(ask, dict):
            continue
        kind = ask.get("kind")
        if kind == "opening_test" and not any(comp.get("status") == "proposed" for comp in row.comparisons):
            findings.append(Finding("EV-T06", "WARN", "the request asks for a test and the row has no proposed comparison", "trace"))
        elif kind == "creative_brief" and not row.creatives:
            findings.append(Finding("EV-T06", "WARN", "the request asks for a creative recommendation and the row has none", "trace"))
        elif kind in _ASKS_NEEDING_NUMBER:
            if not re.search(r"\d", blob) or not calc_ids:
                findings.append(Finding("EV-T06", "WARN", f"{kind} is not answered with a number backed by a calculator result", "trace"))
        elif kind in _ASKS_NEEDING_PAIR:
            named = " ".join(facts.get("named_ads") or []) + " " + " ".join(facts.get("named_scopes") or [])
            if named.strip() and not any(token and token in blob for token in named.split()):
                findings.append(Finding("EV-T06", "WARN", f"{kind} does not mention the named pair in the rationale", "trace"))


def _calc_ids(events: list[dict]) -> list[str]:
    found = []
    for event in events:
        if event.get("kind") == "tool_result":
            found.extend(re.findall(r"calc_\d+", str(event.get("result"))))
    return found


def _extraction(request: Request, trace: dict, findings: list[Finding]) -> None:
    facts = trace.get("facts") or {}
    notes = " ".join(str(note) for note in (trace.get("notes") or []))
    blob = str(facts) + " " + notes
    blob += f" {request.budget_usd:g} {request.secondary_limit_pct:g} {request.as_of.isoformat()} {request.decision_deadline.isoformat()}"
    missing = []
    for match in _NUMBER_RE.finditer(request.question):
        token = match.group(1) or match.group(2)
        plain = token.replace(",", "").replace(".0", "")
        if token not in blob and plain not in blob and token.lstrip("0") not in blob:
            missing.append(token)
    if missing:
        findings.append(Finding(
            "EV-T07", "WARN",
            f"question figures {missing[:8]} are not in the extracted facts and are not marked irrelevant",
            "trace",
        ))


def _fetched_tests(request: Request, row: OutputRow, events: list[dict], findings: list[Finding]) -> None:
    funded = {(alloc.get("scope") or {}).get("scope_id") for alloc in row.allocations}
    if not funded:
        return
    names = set()
    for event in events:
        for call in event.get("tool_calls") or []:
            if call.get("name") in {"get_ab_test", "analyze_ab_test"}:
                names.add(call.get("name"))
        if event.get("kind") == "tool_result" and event.get("name") in {"get_ab_test", "analyze_ab_test"}:
            names.add(event.get("name"))
    # The warning is recorded by EV-E08 when the comparison is missing. Here we only
    # flag a funded case whose trace never called the comparison tools while the row
    # itself contains an analyzed comparison that was not fetched.
    analyzed = [comp for comp in row.comparisons if comp.get("status") == "analyzed"]
    if analyzed and not names:
        findings.append(Finding(
            "EV-T08", "WARN",
            "an analyzed comparison is on the row and the trace never called get_ab_test or analyze_ab_test",
            "trace",
        ))


def _inspected(row: OutputRow, events: list[dict], findings: list[Finding]) -> None:
    inspected = set()
    for event in events:
        for call in event.get("tool_calls") or []:
            if call.get("name") == "inspect_media":
                inspected.add(str((call.get("input") or {}).get("ad_id") or (call.get("input") or {}).get("ad_variant_id") or ""))
        if event.get("kind") == "tool_result" and event.get("name") == "inspect_media":
            inspected.add(str((event.get("result") or {}).get("ad_id") or ""))
    for item in row.creatives:
        reference = str(item.get("reference") or "")
        ad_id = item.get("ad_variant_id")
        if not isinstance(ad_id, str):
            continue
        if re.search(r"\d{1,2}:\d{2}", reference) and ad_id not in inspected:
            findings.append(Finding(
                "EV-T09", "WARN",
                f"{ad_id} recommendation cites a visual detail and inspect_media was not called for it",
                "trace",
            ))
