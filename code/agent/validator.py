"""Validate output rows and files against the contract and the business rules (§12).

- **Contract** (``EV-C``): each ``_json`` cell parses strictly into the output models.
  Numbers must be JSON numbers, statuses come from the allowed set, ``meets_limit`` matches the
  status, and comparison shapes follow the guide. Unknown extra fields are a warning.
- **Business rules:** ``check_plan`` with the case's visible IDs. Errors fail the row and
  warnings are reported. Directive and feasibility rules, and net value from a value term the
  request text states, need ``RequestFacts``; with none given, only the rules that need no
  extraction apply. ``load_trace_facts`` reads the facts each case's trace recorded.
- **File level:** exact header, UTF-8 without a BOM, LF endings, ``csv`` parsing, and every
  request case exactly once.

The evaluator re-implements the contract checks independently (``evaluation/checks/``).
"""

from __future__ import annotations

import csv
import io
import json
import math
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import TypeAdapter, ValidationError

from agent.data.asof import AsOfView
from agent.data.store import DataStore, load_requests
from agent.guardrails import check_plan
from agent.io.csv_writer import HEADER, HEADER_LINE, JSON_COLUMNS
from agent.models import (
    Allocation, Comparison, CreativeRecommendation, DecisionMetric, EvidenceRef, OutputRow, Plan,
    RequestFacts,
)

Level = Literal["FAIL", "WARN"]
RATIONALE_SOFT_MAX = 600

_ADAPTERS: dict[str, TypeAdapter] = {
    "allocations_json": TypeAdapter(list[Allocation]),
    "decision_metrics_json": TypeAdapter(list[DecisionMetric]),
    "creative_recommendations_json": TypeAdapter(list[CreativeRecommendation]),
    "comparisons_json": TypeAdapter(list[Comparison]),
    "evidence_refs_json": TypeAdapter(list[EvidenceRef]),
}


@dataclass(frozen=True)
class Issue:
    level: Level
    code: str
    message: str
    case_id: str | None = None

    def __str__(self) -> str:
        where = f"{self.case_id}: " if self.case_id else ""
        return f"{self.level} {self.code} {where}{self.message}"


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    rows: int = 0

    @property
    def ok(self) -> bool:
        return not any(i.level == "FAIL" for i in self.issues)

    def counts(self) -> Counter[str]:
        return Counter(i.level for i in self.issues)


def _code_for(error: dict[str, Any], column: str) -> str:
    kind = error["type"]
    if kind == "extra_forbidden":
        return "EV-C12"
    if kind == "missing":
        return "EV-C04"
    if kind in ("enum", "literal_error", "union_tag_invalid", "union_tag_not_found"):
        return "EV-C05"
    if column == "decision_metrics_json" and "meets_limit" in str(error.get("msg", "")):
        return "EV-C08"
    if column == "comparisons_json" and any(k in error["loc"] for k in ("comparison_id", "finding", "decision_rule")):
        return "EV-C09"
    return "EV-C06"


def _drop(obj: Any, loc: tuple[Any, ...]) -> None:
    """Remove the key at ``loc`` (a pydantic error location) from parsed JSON."""
    for i, part in enumerate(loc[:-1]):
        if isinstance(obj, list) and isinstance(part, int) and part < len(obj):
            obj = obj[part]
        elif isinstance(obj, dict) and part in obj:
            obj = obj[part]
        elif isinstance(obj, dict) and isinstance(part, str):
            continue  # a union tag in the location (e.g. "proposed")
        else:
            return
    if isinstance(obj, dict):
        obj.pop(loc[-1], None)


def parse_cells(cells: dict[str, str]) -> tuple[OutputRow | None, list[Issue]]:
    """Contract checks for one CSV row. Returns the parsed row when there is no FAIL."""
    case_id = (cells.get("case_id") or "").strip() or None
    issues: list[Issue] = []

    def add(level: Level, code: str, message: str) -> None:
        issues.append(Issue(level, code, message, case_id))

    if case_id is None:
        add("FAIL", "EV-C02", "case_id is empty")
    parsed: dict[str, list] = {}
    for column, adapter in _ADAPTERS.items():
        raw = cells.get(column)
        if raw is None:
            add("FAIL", "EV-C03", f"{column} is missing")
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            add("FAIL", "EV-C03", f"{column} is not JSON: {exc}")
            continue
        if not isinstance(data, list) or not all(isinstance(x, dict) for x in data):
            add("FAIL", "EV-C03", f"{column} must be a JSON array of objects ([] when empty)")
            continue
        try:
            parsed[column] = adapter.validate_json(raw, strict=True)
            continue
        except ValidationError as exc:
            errs = exc.errors()
        extras = [e for e in errs if e["type"] == "extra_forbidden"]
        others = [e for e in errs if e["type"] != "extra_forbidden"]
        for e in extras:
            add("WARN", "EV-C12", f"{column} has an unknown field at {'.'.join(map(str, e['loc']))}")
        if others:
            for e in others:
                add("FAIL", _code_for(e, column), f"{column} at {'.'.join(map(str, e['loc']))}: {e['msg']}")
            continue
        for e in extras:
            _drop(data, tuple(e["loc"]))
        try:
            parsed[column] = adapter.validate_json(json.dumps(data), strict=True)
        except ValidationError as exc:
            for e in exc.errors():
                add("FAIL", _code_for(e, column), f"{column} at {'.'.join(map(str, e['loc']))}: {e['msg']}")

    unallocated: float | None = None
    raw_u = (cells.get("unallocated_budget_usd") or "").strip()
    try:
        unallocated = float(raw_u)
        if not math.isfinite(unallocated) or unallocated < 0:
            raise ValueError
    except ValueError:
        add("FAIL", "EV-C07", f"unallocated_budget_usd must be a number >= 0, got {raw_u!r}")
        unallocated = None

    rationale = cells.get("rationale") or ""
    if not rationale.strip():
        add("FAIL", "EV-C10", "rationale is empty")
    elif len(rationale) > RATIONALE_SOFT_MAX:
        add("WARN", "EV-C10", f"rationale is {len(rationale)} characters (soft limit {RATIONALE_SOFT_MAX})")

    if any(i.level == "FAIL" for i in issues):
        return None, issues
    row = OutputRow(case_id=case_id, unallocated_budget_usd=unallocated, rationale=rationale,
                    **{JSON_COLUMNS[c]: v for c, v in parsed.items()})
    return row, issues


def business_issues(row: OutputRow, store: DataStore, facts: RequestFacts | None = None) -> list[Issue]:
    req = store.requests.get(row.case_id)
    if req is None:
        return [Issue("FAIL", "EV-C02", "case_id is not in the request files", row.case_id)]
    view = AsOfView(store, req)
    plan = Plan(allocations=row.allocations, decision_metrics=row.decision_metrics,
                creative_recommendations=row.creative_recommendations, comparisons=row.comparisons,
                evidence_refs=row.evidence_refs, rationale=row.rationale,
                unallocated_budget_usd=row.unallocated_budget_usd)
    return [Issue("WARN" if v.severity == "warning" else "FAIL", v.code, v.message, row.case_id)
            for v in check_plan(plan, view, facts, known_ids=view.visible_ids())]


def validate_cells(cells: dict[str, str], store: DataStore | None = None,
                   facts: RequestFacts | None = None) -> list[Issue]:
    row, issues = parse_cells(cells)
    if row is not None and store is not None:
        issues += business_issues(row, store, facts)
    return issues


def load_trace_facts(traces: Path) -> dict[str, RequestFacts]:
    """The request facts recorded in each ``<case_id>.json`` trace, keyed by case ID.

    A trace with no ``facts`` object, or one that does not parse, is left out: that case is then
    checked with the rules that need no extraction.
    """
    found: dict[str, RequestFacts] = {}
    for path in sorted(Path(traces).glob("*.json")):
        try:
            trace = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        facts = trace.get("facts") if isinstance(trace, dict) else None
        if not isinstance(facts, dict):
            continue
        try:
            found[path.stem] = RequestFacts.model_validate(facts)
        except ValidationError:
            continue
    return found


def validate_file(path: Path, requests_csv: Path | None = None, store: DataStore | None = None,
                  facts: Mapping[str, RequestFacts] | None = None) -> Report:
    """Validate a whole output file. With ``requests_csv``, also check case coverage.

    ``facts`` maps a case ID to the request facts its run extracted (``load_trace_facts``).
    """
    report = Report()

    def fail(code: str, message: str) -> Report:
        report.issues.append(Issue("FAIL", code, message))
        return report

    path = Path(path)
    if not path.is_file():
        return fail("EV-C11", f"file not found: {path}")
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("EV-C11", "file starts with a UTF-8 BOM")
        raw = raw[3:]
    if b"\r" in raw:
        fail("EV-C11", "file has CR characters; use LF line endings only")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return fail("EV-C11", f"file is not UTF-8: {exc}")
    first_line = text.split("\n", 1)[0].rstrip("\r")
    if first_line != HEADER_LINE:
        return fail("EV-C01", f"header is {first_line!r}, expected {HEADER_LINE!r}")
    try:
        rows = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error as exc:
        return fail("EV-C11", f"csv parse error: {exc}")

    case_ids: list[str] = []
    for n, values in enumerate(rows[1:], start=2):
        if not values:
            continue
        if len(values) != len(HEADER):
            fail("EV-C11", f"line {n} has {len(values)} fields, expected {len(HEADER)}")
            continue
        cells = dict(zip(HEADER, values))
        case_ids.append(cells["case_id"])
        report.issues += validate_cells(cells, store, (facts or {}).get(cells["case_id"]))
        report.rows += 1

    for cid, n in Counter(case_ids).items():
        if n > 1:
            fail("EV-C02", f"{cid} appears {n} times")
    if requests_csv is not None:
        expected = [r.case_id for r in load_requests(Path(requests_csv), "scored")]
        missing = sorted(set(expected) - set(case_ids))
        unknown = sorted(set(case_ids) - set(expected))
        if missing:
            fail("EV-C02", f"{len(missing)} request cases are missing, e.g. {missing[:5]}")
        if unknown:
            fail("EV-C02", f"{len(unknown)} rows are not in the request file, e.g. {unknown[:5]}")
        if len(case_ids) != len(expected):
            fail("EV-RUN-01", f"{len(case_ids)} rows for {len(expected)} requests")
    return report
