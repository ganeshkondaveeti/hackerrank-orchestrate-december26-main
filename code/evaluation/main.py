"""Evaluate an output file. Modes: scored, sample, gold."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from evaluation.baseline import diff
from evaluation.catalog import Catalog
from evaluation.checks.contract import check_contract
from evaluation.checks.decision import check_decision, dominance_gaps
from evaluation.checks.evidence import check_evidence
from evaluation.checks.reasoning import check_reasoning
from evaluation.checks.recompute import candidates
from evaluation.checks.trace import check_trace
from evaluation.findings import CaseVerdict, Finding, verdict_of
from evaluation.report import write_evaluation
from evaluation.rows import OutputFile, OutputRow, load_output


# Gold rows have no agent trace, so process checks that need one are skipped.
_GOLD_SKIP = {
    "EV-T01", "EV-T02", "EV-T03", "EV-T04", "EV-T05", "EV-T06", "EV-T07", "EV-T08", "EV-T09",
    "EV-E01", "EV-E05",
}

CODE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = CODE_DIR.parent / "dataset"


@dataclass
class EvalReport:
    mode: str
    rows: list[CaseVerdict]
    file_findings: list[Finding] = field(default_factory=list)
    exact_baseline_share: float = 0.0

    @property
    def counts(self) -> dict[str, int]:
        out = {"PASS": 0, "WARN": 0, "FAIL": 0}
        for row in self.rows:
            out[row.verdict] = out.get(row.verdict, 0) + 1
        return out

    @property
    def ok(self) -> bool:
        return not any(row.verdict == "FAIL" for row in self.rows) and not any(
            item.severity == "FAIL" for item in self.file_findings
        )


def evaluate(
    output: Path,
    requests: Path,
    *,
    dataset: Path | None = None,
    traces: Path | None = None,
    mode: str = "scored",
    tie_tolerance: float = 0.01,
    judge: bool = False,
    judge_run_id: str | None = None,
    cover: bool = True,
) -> EvalReport:
    dataset = dataset or DEFAULT_DATASET
    traces = traces or (CODE_DIR / "traces")
    catalog = Catalog(dataset, requests)
    loaded = load_output(output)
    try:
        return _evaluate(
            catalog, loaded, traces, mode, tie_tolerance, judge, judge_run_id, None, cover,
        )
    finally:
        catalog.close()


def evaluate_rows(
    rows: list[OutputRow],
    requests: Path,
    *,
    dataset: Path | None = None,
    traces: Path | None = None,
    mode: str = "gold",
    file_findings: list[Finding] | None = None,
    traces_by_case: dict[str, dict] | None = None,
    tie_tolerance: float = 0.01,
    judge: bool = False,
    cover: bool = True,
    catalog: Catalog | None = None,
) -> EvalReport:
    """Evaluate rows already in memory. ``traces_by_case`` overrides files on disk.

    ``cover`` adds a FAIL row for every request that has no output row. Mutation
    checks turn it off so a single altered row is not padded with the other cases.
    Pass ``catalog`` to reuse an open read-only catalog; the caller keeps it open.
    """
    dataset = dataset or DEFAULT_DATASET
    traces = traces or (CODE_DIR / "traces")
    own_catalog = catalog is None
    catalog = catalog or Catalog(dataset, requests)
    loaded = OutputFile(rows, list(file_findings or []), [])
    try:
        return _evaluate(
            catalog, loaded, traces, mode, tie_tolerance, judge, None, traces_by_case, cover,
        )
    finally:
        if own_catalog:
            catalog.close()


def _evaluate(
    catalog: Catalog,
    loaded: OutputFile,
    traces: Path,
    mode: str,
    tie_tolerance: float,
    judge: bool,
    judge_run_id: str | None,
    traces_by_case: dict[str, dict] | None = None,
    cover: bool = True,
) -> EvalReport:
    known = set(catalog.requests)
    present = {row.case_id for row in loaded.rows}
    extra_rows = []
    if cover:
        for case_id in known - present:
            extra_rows.append(OutputRow(
                case_id=case_id, allocations=[], unallocated=None, metrics=[], creatives=[],
                comparisons=[], evidence=[], rationale="",
                issues=[Finding("EV-C02", "FAIL", f"{case_id} is missing from the output", "contract")],
            ))
    verdicts: list[CaseVerdict] = []
    judge_client = None
    if judge:
        from evaluation.judge import Judge
        judge_client = Judge(run_id=judge_run_id)
    for row in [*loaded.rows, *extra_rows]:
        verdicts.append(_one(
            catalog, row, traces, mode, tie_tolerance, loaded.file_findings, known,
            traces_by_case, judge_client if row.case_id in present else None,  # no row, nothing to judge
        ))
    matched = [item for item in verdicts if item.baseline and item.baseline.get("exact_match")]
    share = len(matched) / len(verdicts) if verdicts else 0.0
    verdicts.sort(key=lambda item: item.case_id)
    return EvalReport(mode, verdicts, loaded.file_findings, share)


def _one(
    catalog: Catalog,
    row: OutputRow,
    traces: Path,
    mode: str,
    tie_tolerance: float,
    file_findings: list[Finding],
    known: set[str],
    traces_by_case: dict[str, dict] | None,
    judge_client,
) -> CaseVerdict:
    request = catalog.requests.get(row.case_id)
    findings = list(file_findings) + check_contract(row, known)
    if request is None:
        return CaseVerdict(row.case_id, verdict_of(findings), findings)
    # Gold rows have no agent trace. Do not read one that happens to be on disk:
    # the worked plan was not produced from that extraction.
    trace = None if mode == "gold" else _trace(traces, row.case_id, traces_by_case)
    stated = None
    value_override = None
    if trace and isinstance(trace.get("facts"), dict):
        facts = trace["facts"]
        if facts.get("stated_secondary_window_days") is not None:
            stated = int(facts["stated_secondary_window_days"])
        terms = [term for term in facts.get("value_terms") or [] if term.get("ad_id")]
        if request.outcome_value_usd is None and len({term.get("ad_id") for term in terms}) == 1:
            visible = [
                term for term in terms
                if _on_or_before(term.get("published_on"), request.as_of)
                and _on_or_before(term.get("effective_on"), request.as_of)
            ]
            if visible:
                value_override = float(visible[-1]["value_usd"])
        elif request.outcome_value_usd is None and terms:
            value_override = _per_ad_values(terms, request) or None
    table = candidates(
        catalog, request, stated_window=stated,
        value_usd=request.outcome_value_usd if value_override is None else value_override,
    )
    skip_trace = mode == "gold"
    findings.extend(check_evidence(catalog, request, row, table, trace, skip_trace=skip_trace))
    findings.extend(check_reasoning(catalog, request, row, table, trace))
    findings.extend(check_decision(catalog, request, row, table, trace, tie_tolerance=tie_tolerance))
    if not skip_trace:
        findings.extend(check_trace(request, row, trace))
    else:
        findings = [item for item in findings if item.code not in _GOLD_SKIP]
    baseline = diff(request, row, table, (trace or {}).get("facts") if trace else None)
    judge_payload = None
    judge_warn = False
    judge_error = None
    if judge_client is not None and request is not None:
        try:
            judge_payload = judge_client.judge_case(
                catalog, request, row, table, findings, baseline, trace,
                dominance_gaps(request, row, table, tie_tolerance=tie_tolerance),
            )
            judge_warn = bool(judge_payload.get("raises_warn"))
        except Exception as exc:  # a judge failure must not hide the deterministic verdict
            judge_error = str(exc)
    allocated = sum(
        float(item["allocation_usd"]) for item in row.allocations
        if isinstance(item.get("allocation_usd"), (int, float)) and not isinstance(item.get("allocation_usd"), bool)
    )
    return CaseVerdict(
        case_id=row.case_id,
        verdict=verdict_of(findings, judge_warn=judge_warn),
        findings=findings,
        judge=judge_payload,
        judge_warn=judge_warn,
        judge_error=judge_error,
        baseline=baseline,
        objective=request.objective,
        budget_usd=request.budget_usd,
        allocated_usd=allocated,
        unallocated_usd=row.unallocated,
    )


def _trace(traces: Path, case_id: str, overrides: dict[str, dict] | None) -> dict | None:
    if overrides is not None and case_id in overrides:
        return overrides[case_id]
    path = traces / f"{case_id}.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"case_id": case_id, "broken": True}


def _on_or_before(value, as_of) -> bool:
    if not value:
        return True
    return str(value) <= as_of.isoformat()


def _per_ad_values(terms: list[dict], request) -> dict[str, float]:
    """The value per qualifying outcome the request states for each ad, latest visible term first.

    The extraction is only trusted where the request text bears it out: a term counts only when its
    amount and its ad ID both appear in the question, and it is published and effective by as_of.
    """
    found: dict[str, tuple[str, float]] = {}
    for term in terms:
        ad_id, value = term.get("ad_id"), term.get("value_usd")
        if value is None or not (_on_or_before(term.get("published_on"), request.as_of)
                                 and _on_or_before(term.get("effective_on"), request.as_of)):
            continue
        amount = f"{float(value):g}"
        if ad_id not in request.question or not re.search(rf"\$\s?{re.escape(amount)}(?:\.0+)?\b", request.question):
            continue
        stamp = str(term.get("effective_on") or term.get("published_on") or "")
        if ad_id not in found or stamp >= found[ad_id][0]:
            found[ad_id] = (stamp, float(value))
    return {ad_id: value for ad_id, (_stamp, value) in found.items()}


def run_eval(
    output: Path,
    *,
    mode: str,
    dataset: Path,
    traces: Path,
    requests: Path | None,
    report_path: Path | None,
    judge: bool,
    tie_tolerance: float,
    judge_run_id: str | None = None,
) -> int:
    if requests is None:
        name = "sample_marketing_requests.csv" if mode in {"sample", "gold"} else "marketing_requests.csv"
        requests = dataset / name
    if mode == "gold" and not output.is_file():
        output = dataset / "sample_output.csv"
    report = evaluate(
        output, requests, dataset=dataset, traces=traces, mode=mode,
        tie_tolerance=tie_tolerance, judge=judge, judge_run_id=judge_run_id,
    )
    destination = report_path
    if destination is None:
        folder = CODE_DIR / "evaluation"
        destination = folder / ("sample_evaluation.md" if mode == "sample" else "evaluation.md")
        if mode == "gold":
            destination = folder / "gold_evaluation.md"
    write_evaluation(destination, report, output, requests)
    counts = report.counts
    print(f"{destination}: {counts.get('PASS', 0)} PASS, {counts.get('WARN', 0)} WARN, {counts.get('FAIL', 0)} FAIL")
    return 0 if report.ok else 1
