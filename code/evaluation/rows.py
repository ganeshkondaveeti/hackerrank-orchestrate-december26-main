"""Read an output CSV without using the agent's models or validator."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

from evaluation.findings import Finding


HEADER = (
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
)
JSON_COLUMNS = (
    "allocations_json",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
)


@dataclass
class OutputRow:
    case_id: str
    allocations: list
    unallocated: float | None
    metrics: list
    creatives: list
    comparisons: list
    evidence: list
    rationale: str
    issues: list[Finding] = field(default_factory=list)


@dataclass
class OutputFile:
    rows: list[OutputRow]
    file_findings: list[Finding]
    header: list[str]


def load_output(path: Path) -> OutputFile:
    raw = Path(path).read_bytes()
    file_findings: list[Finding] = []
    if raw.startswith(b"\xef\xbb\xbf"):
        file_findings.append(Finding("EV-C11", "FAIL", "file starts with a UTF-8 BOM", "contract"))
    if b"\r\n" in raw or b"\r" in raw:
        file_findings.append(Finding("EV-C11", "FAIL", "line endings are not LF", "contract"))
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        file_findings.append(Finding("EV-C11", "FAIL", "file is not UTF-8", "contract"))
        return OutputFile([], file_findings, [])
    reader = csv.reader(text.splitlines())
    try:
        header = next(reader)
    except StopIteration:
        file_findings.append(Finding("EV-C01", "FAIL", "the file has no header", "contract"))
        return OutputFile([], file_findings, [])
    if tuple(header) != HEADER:
        file_findings.append(Finding(
            "EV-C01", "FAIL",
            f"header is {header}, expected {list(HEADER)}",
            "contract",
        ))
    # When the header is wrong, still read columns by position so the other checks can run.
    width = len(HEADER)
    rows: list[OutputRow] = []
    seen: dict[str, int] = {}
    for line_no, cells in enumerate(reader, start=2):
        if len(cells) != width:
            rows.append(OutputRow(
                case_id=cells[0] if cells else f"line-{line_no}",
                allocations=[], unallocated=None, metrics=[], creatives=[], comparisons=[],
                evidence=[], rationale="",
                issues=[Finding("EV-C03", "FAIL", f"line {line_no} has {len(cells)} columns", "contract")],
            ))
            continue
        record = dict(zip(HEADER, cells, strict=True))
        case_id = record["case_id"].strip()
        seen[case_id] = seen.get(case_id, 0) + 1
        issues: list[Finding] = []
        parsed: dict[str, list] = {}
        for column in JSON_COLUMNS:
            value, problem = _json_array(record[column])
            if problem:
                issues.append(Finding("EV-C03", "FAIL", f"{column}: {problem}", "contract"))
                parsed[column] = []
            else:
                parsed[column] = value
        unallocated, problem = _number(record["unallocated_budget_usd"])
        if problem or unallocated is None or unallocated < 0:
            issues.append(Finding(
                "EV-C07", "FAIL",
                f"unallocated_budget_usd {record['unallocated_budget_usd']!r} is not a number >= 0",
                "contract",
            ))
        rows.append(OutputRow(
            case_id=case_id,
            allocations=parsed["allocations_json"],
            unallocated=unallocated,
            metrics=parsed["decision_metrics_json"],
            creatives=parsed["creative_recommendations_json"],
            comparisons=parsed["comparisons_json"],
            evidence=parsed["evidence_refs_json"],
            rationale=record["rationale"],
            issues=issues,
        ))
    for case_id, count in seen.items():
        if count > 1:
            for row in rows:
                if row.case_id == case_id:
                    row.issues.append(Finding(
                        "EV-C02", "FAIL", f"{case_id} appears {count} times", "contract",
                    ))
    return OutputFile(rows, file_findings, header)


def _json_array(text: str) -> tuple[list, str | None]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return [], "does not parse as JSON"
    if not isinstance(value, list):
        return [], "is not a JSON array"
    if any(not isinstance(item, dict) for item in value):
        return [], "array items must be objects"
    return value, None


def _number(text: str) -> tuple[float | None, str | None]:
    try:
        return float(text), None
    except (TypeError, ValueError):
        return None, "not a number"
