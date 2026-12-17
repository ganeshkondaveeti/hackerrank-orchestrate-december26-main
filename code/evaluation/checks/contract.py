"""Output-contract checks (EV-C), reimplemented without the agent's validator."""

from __future__ import annotations

from evaluation.findings import Finding
from evaluation.rows import OutputRow


_STATUSES = {"confirmed", "pending", "unavailable", "partial_window", "projected"}
_COMPARISON_STATUSES = {"analyzed", "proposed"}
_OPERATORS = {"<=", ">="}
_KNOWN_EXTRA = {
    "reference", "reason", "source_id", "numerator", "denominator", "spend_usd",
    "qualifying_outcomes", "estimated_cost_usd", "available_for_test_usd", "fits_budget",
    "fits_deadline", "sample_size", "n", "impressions", "clicks", "delivery_days",
    "settle_days", "start_on", "result_ready_on", "result_needed_by", "window_days",
    "shortfall_usd", "per_arm_usd", "one_time_fees_usd", "min_per_arm_usd",
    "testing_allowance_usd", "per_arm_affordable_usd", "shortfall_per_arm_usd",
    "decision_rule", "finding",
}
_NUMBER_KEYS = {
    "allocation_usd", "value", "limit", "numerator", "denominator", "spend_usd",
    "qualifying_outcomes", "estimated_cost_usd", "available_for_test_usd",
}


def check_contract(row: OutputRow, known_ids: set[str]) -> list[Finding]:
    findings = list(row.issues)
    if row.case_id not in known_ids:
        findings.append(Finding("EV-C02", "FAIL", f"{row.case_id} is not in the request file", "contract"))
    _objects(row, findings)
    rationale = (row.rationale or "").strip()
    if not rationale:
        findings.append(Finding("EV-C10", "FAIL", "rationale is empty", "contract"))
    elif len(row.rationale) > 600:
        findings.append(Finding("EV-C10", "WARN", f"rationale is {len(row.rationale)} characters", "contract"))
    return findings


def _objects(row: OutputRow, findings: list[Finding]) -> None:
    for item in row.allocations:
        _require(item, ("ad_variant_id", "scope", "allocation_usd"), "allocation", findings)
        _scope(item.get("scope"), "allocation", findings)
        _numbers(item, findings)
    for item in row.metrics:
        _require(item, ("ad_variant_id", "scope", "primary", "secondary"), "metric", findings)
        _scope(item.get("scope"), "metric", findings)
        _metric_value(item.get("primary"), "primary", findings, secondary=False)
        _metric_value(item.get("secondary"), "secondary", findings, secondary=True)
        _numbers(item, findings)
        _extras(item, findings)
    for item in row.creatives:
        _require(item, ("ad_variant_id", "element", "proposed_change"), "creative", findings)
        if not str(item.get("element") or "").strip() or not str(item.get("proposed_change") or "").strip():
            findings.append(Finding("EV-C04", "FAIL", "creative element and proposed_change must be non-empty", "contract"))
        _extras(item, findings)
    for item in row.comparisons:
        _comparison(item, findings)
        _extras(item, findings)
    for item in row.evidence:
        _require(item, ("source_id", "detail"), "evidence", findings)
        _extras(item, findings)


def _comparison(item: dict, findings: list[Finding]) -> None:
    status = item.get("status")
    if status not in _COMPARISON_STATUSES:
        findings.append(Finding("EV-C05", "FAIL", f"comparison status {status!r} is not analyzed or proposed", "contract"))
        return
    for key in ("arms", "varied", "held_fixed"):
        if not isinstance(item.get(key), list) or any(not isinstance(part, str) for part in item.get(key, [])):
            findings.append(Finding("EV-C06", "FAIL", f"comparison {key} must be a list of strings", "contract"))
    if status == "analyzed":
        if not item.get("comparison_id"):
            findings.append(Finding("EV-C09", "FAIL", "an analyzed comparison needs a comparison_id", "contract"))
        if not str(item.get("finding") or "").strip():
            findings.append(Finding("EV-C09", "FAIL", "an analyzed comparison needs a finding", "contract"))
    else:
        if item.get("comparison_id") is not None:
            findings.append(Finding("EV-C09", "FAIL", "a proposed comparison must have comparison_id null", "contract"))
        if not str(item.get("decision_rule") or "").strip():
            findings.append(Finding("EV-C04", "FAIL", "a proposed comparison needs a decision_rule", "contract"))
    _numbers(item, findings)
    if "fits_budget" in item and not isinstance(item["fits_budget"], bool):
        findings.append(Finding("EV-C06", "FAIL", "fits_budget must be a boolean", "contract"))
    if "fits_deadline" in item and not isinstance(item["fits_deadline"], bool):
        findings.append(Finding("EV-C06", "FAIL", "fits_deadline must be a boolean", "contract"))


def _metric_value(value: object, label: str, findings: list[Finding], *, secondary: bool) -> None:
    if not isinstance(value, dict):
        findings.append(Finding("EV-C04", "FAIL", f"{label} metric is missing", "contract"))
        return
    required = ("name", "value", "unit", "status")
    if secondary:
        required = (*required, "operator", "limit", "meets_limit")
    _require(value, required, label, findings)
    status = value.get("status")
    if status not in _STATUSES:
        findings.append(Finding("EV-C05", "FAIL", f"{label} status {status!r} is not a known status", "contract"))
    if secondary and value.get("operator") not in _OPERATORS:
        findings.append(Finding("EV-C05", "FAIL", f"operator {value.get('operator')!r} is not <= or >=", "contract"))
    if "value" in value and value["value"] is not None and isinstance(value["value"], bool) or (
        "value" in value and value["value"] is not None and not isinstance(value["value"], (int, float))
    ):
        findings.append(Finding("EV-C06", "FAIL", f"{label} value must be a number or null", "contract"))
    if secondary:
        meets_limit = value.get("meets_limit")
        if meets_limit not in (True, False, None):
            findings.append(Finding("EV-C06", "FAIL", "meets_limit must be true, false or null", "contract"))
        elif status == "confirmed" and not isinstance(meets_limit, bool):
            findings.append(Finding("EV-C08", "FAIL", "meets_limit must be true or false when the secondary is confirmed", "contract"))
        elif status not in (None, "confirmed") and status in _STATUSES and meets_limit is not None:
            findings.append(Finding("EV-C08", "FAIL", f"meets_limit must be null when the secondary is {status}", "contract"))
    _numbers(value, findings)
    _extras(value, findings)


def _require(item: object, keys: tuple[str, ...], label: str, findings: list[Finding]) -> None:
    if not isinstance(item, dict):
        findings.append(Finding("EV-C04", "FAIL", f"{label} is not an object", "contract"))
        return
    missing = [key for key in keys if key not in item]
    if missing:
        findings.append(Finding("EV-C04", "FAIL", f"{label} is missing {missing}", "contract"))


def _scope(value: object, label: str, findings: list[Finding]) -> None:
    if not isinstance(value, dict) or not value.get("scope_id"):
        findings.append(Finding("EV-C04", "FAIL", f"{label} scope.scope_id is missing", "contract"))


def _numbers(item: dict, findings: list[Finding]) -> None:
    for key, value in item.items():
        if key in _NUMBER_KEYS and value is not None and not isinstance(value, (int, float)):
            findings.append(Finding("EV-C06", "FAIL", f"{key} is a {type(value).__name__}, not a number", "contract"))
        if key in _NUMBER_KEYS and isinstance(value, bool):
            findings.append(Finding("EV-C06", "FAIL", f"{key} is a boolean, not a number", "contract"))


def _extras(item: dict, findings: list[Finding]) -> None:
    unknown = sorted(key for key in item if key not in _structural(item) and key not in _KNOWN_EXTRA)
    if unknown:
        findings.append(Finding("EV-C12", "WARN", f"unexpected fields {unknown}", "contract"))


def _structural(item: dict) -> set[str]:
    return {
        "ad_variant_id", "scope", "allocation_usd", "primary", "secondary", "element",
        "proposed_change", "status", "comparison_id", "arms", "varied", "held_fixed",
        "finding", "decision_rule", "source_id", "detail", "name", "value", "unit",
        "operator", "limit", "meets_limit",
    }
