"""Markdown reports for one evaluation run (evals.md section 12)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from evaluation.findings import CaseVerdict


def write_evaluation(path: Path, report, output: Path, requests: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_render(report, output, requests), encoding="utf-8", newline="\n")


def _render(report, output: Path, requests: Path) -> str:
    counts = report.counts
    lines = [
        f"# Evaluation: {report.mode}",
        "",
        f"Mode: {report.mode} · Output: {output.name} · Requests: {requests.name}",
        "",
        "## Summary",
        "",
        "| Verdict | Cases |",
        "| --- | --- |",
        f"| PASS | {counts.get('PASS', 0)} |",
        f"| WARN | {counts.get('WARN', 0)} |",
        f"| FAIL | {counts.get('FAIL', 0)} |",
        "",
        f"Cases matching the baseline exactly: {report.exact_baseline_share:.0%}.",
        "",
    ]
    if report.file_findings:
        lines.append("### File")
        lines.append("")
        for finding in report.file_findings:
            lines.append(f"- {finding.severity} {finding.line()}")
        lines.append("")
    lines.extend(_frequent(report.rows))
    lines.extend(_by_group(report.rows))
    lines.extend(_by_objective(report.rows))
    lines.append("---")
    lines.append("")
    for case in report.rows:
        lines.extend(_case(case))
    return "\n".join(lines).rstrip() + "\n"


def _frequent(rows: list[CaseVerdict]) -> list[str]:
    counter: Counter[tuple[str, str]] = Counter()
    examples: dict[tuple[str, str], list[str]] = {}
    for case in rows:
        seen = {(finding.code, finding.severity) for finding in case.findings if finding.severity != "N/A"}
        for key in seen:
            counter[key] += 1
            examples.setdefault(key, []).append(case.case_id)
    lines = ["### Most frequent findings", "", "| Code | Severity | Cases | Example cases |", "| --- | --- | --- | --- |"]
    for (code, severity), count in counter.most_common(15):
        sample = ", ".join(examples[(code, severity)][:5])
        lines.append(f"| {code} | {severity} | {count} | {sample} |")
    lines.append("")
    return lines


def _by_group(rows: list[CaseVerdict]) -> list[str]:
    groups = ("evidence", "reasoning", "decision", "contract", "trace")
    lines = ["### By check group", "", "| Group | PASS | WARN | FAIL |", "| --- | --- | --- | --- |"]
    for group in groups:
        levels = {"PASS": 0, "WARN": 0, "FAIL": 0}
        for case in rows:
            relevant = [finding.severity for finding in case.findings if finding.group == group and finding.severity in levels]
            if not relevant:
                levels["PASS"] += 1
            elif "FAIL" in relevant:
                levels["FAIL"] += 1
            elif "WARN" in relevant:
                levels["WARN"] += 1
            else:
                levels["PASS"] += 1
        lines.append(f"| {group} | {levels['PASS']} | {levels['WARN']} | {levels['FAIL']} |")
    lines.append("")
    return lines


def _by_objective(rows: list[CaseVerdict]) -> list[str]:
    lines = ["### By objective", "", "| Objective | Cases | PASS | WARN | FAIL |", "| --- | --- | --- | --- | --- |"]
    objectives = sorted({case.objective or "(unknown)" for case in rows})
    for objective in objectives:
        subset = [case for case in rows if (case.objective or "(unknown)") == objective]
        counts = Counter(case.verdict for case in subset)
        lines.append(
            f"| {objective} | {len(subset)} | {counts.get('PASS', 0)} | {counts.get('WARN', 0)} | {counts.get('FAIL', 0)} |"
        )
    lines.append("")
    return lines


def _case(case: CaseVerdict) -> list[str]:
    budget = _money(case.budget_usd)
    allocated = _money(case.allocated_usd)
    unallocated = _money(case.unallocated_usd)
    lines = [
        f"## {case.case_id} — {case.verdict}",
        "",
        f"Objective: {case.objective or '-'} · Budget: {budget} · Allocated: {allocated} · Unallocated: {unallocated}",
        "",
    ]
    for group, title in (
        ("evidence", "Evidence"), ("reasoning", "Reasoning"), ("decision", "Decision"),
        ("contract", "Contract"), ("trace", "Trace"),
    ):
        relevant = [finding for finding in case.findings if finding.group == group and finding.severity != "N/A"]
        if not relevant:
            lines.append(f"**{title}:** PASS")
            continue
        worst = "FAIL" if any(item.severity == "FAIL" for item in relevant) else (
            "WARN" if any(item.severity == "WARN" for item in relevant) else "INFO"
        )
        shown = "; ".join(item.line() for item in relevant if item.severity in {"FAIL", "WARN"})
        lines.append(f"**{title}:** {worst} — {shown}" if shown else f"**{title}:** {worst}")
    if case.judge:
        scores = case.judge.get("scores") or {}
        bits = []
        for name, payload in scores.items():
            if isinstance(payload, dict):
                bits.append(f"{name} {payload.get('score')}")
        note = case.judge.get("overall_note") or ""
        lines.append(f"**Judge:** {' · '.join(bits)}. {note}")
    elif case.judge_error:
        lines.append(f"**Judge:** error — {case.judge_error}")
    if case.baseline:
        if case.baseline.get("exact_match"):
            lines.append("**Baseline:** same pairs; amounts equal.")
        else:
            lines.append(
                "**Baseline:** "
                f"only agent {case.baseline.get('pairs_only_agent')}; "
                f"only baseline {case.baseline.get('pairs_only_baseline')}; "
                f"amount delta {case.baseline.get('amount_delta')}; "
                f"unallocated delta {case.baseline.get('unallocated_delta')}."
            )
    lines.append("")
    return lines


def _money(value: float | None) -> str:
    if value is None:
        return "-"
    return f"${value:g}"
