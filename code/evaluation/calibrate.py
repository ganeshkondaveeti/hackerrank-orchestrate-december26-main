"""Compare agent sample rows with the worked plans (evals.md section 8).

Cases with no ``final_row`` in the trace are listed as not run. Gold is never
substituted for a missing agent row. ``code/notes/split.json`` is a P8 input; until
it exists every sample is reported and the held-out targets are not applied.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from evaluation.main import evaluate_rows
from evaluation.numbers import close, money_close
from evaluation.report import write_evaluation
from evaluation.rows import OutputRow, load_output


@dataclass
class CaseScore:
    case_id: str
    ran: bool
    pair_f1: float | None = None
    amount_mae: float | None = None
    unallocated_delta: float | None = None
    metric_value_agreement: float | None = None
    status_agreement: float | None = None
    coverage_jaccard: float | None = None
    evidence_recall: float | None = None
    note: str = ""


@dataclass
class Calibration:
    split: str
    split_note: str
    scores: list[CaseScore] = field(default_factory=list)
    contract_pass_share: float | None = None
    deterministic_fail: int | None = None
    pair_f1: float | None = None
    amount_mae: float | None = None
    exact_amount_rate: float | None = None
    unallocated_within_5: float | None = None
    metric_value_agreement: float | None = None
    status_agreement: float | None = None
    coverage_jaccard: float | None = None
    evidence_recall: float | None = None
    evidence_precision: float | None = None
    analyzed_recall: float | None = None
    proposed_presence: float | None = None
    feasibility_agreement: float | None = None
    creative_overlap: float | None = None
    compared: int = 0
    not_run: int = 0


def run_calibrate(
    dataset: Path,
    traces: Path,
    *,
    split: str = "all",
    report_path: Path | None = None,
    sample_report: Path | None = None,
) -> Calibration:
    requests = dataset / "sample_marketing_requests.csv"
    gold = {row.case_id: row for row in load_output(dataset / "sample_output.csv").rows}
    selected, note = _select(dataset, list(gold), split)
    agent, missing = _agent_rows(traces, selected)
    result = _score(gold, agent, selected, split, note)
    if agent:
        report = evaluate_rows(
            list(agent.values()), requests, dataset=dataset, traces=traces, mode="sample", cover=False,
        )
        fails = [case for case in report.rows if any(item.code.startswith("EV-C") and item.severity == "FAIL" for item in case.findings)]
        result.contract_pass_share = 1 - len(fails) / len(report.rows)
        result.deterministic_fail = sum(1 for case in report.rows if case.verdict == "FAIL")
        if sample_report is not None:
            write_evaluation(sample_report, report, Path("agent traces"), requests)
            _append_not_run(sample_report, missing)
    elif sample_report is not None:
        sample_report.parent.mkdir(parents=True, exist_ok=True)
        sample_report.write_text(_empty_sample(missing), encoding="utf-8", newline="\n")
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(render(result), encoding="utf-8", newline="\n")
    return result


def render(result: Calibration) -> str:
    lines = [
        "# Sample calibration",
        "",
        f"Split: {result.split}. {result.split_note}",
        "",
        f"Compared: {result.compared}. No agent row: {result.not_run}.",
        "",
        "## Totals",
        "",
        "| Metric | Actual | Held-out target |",
        "| --- | --- | --- |",
        f"| Rows with no contract FAIL | {_pct(result.contract_pass_share)} | 100% |",
        f"| Deterministic FAIL cases | {result.deterministic_fail if result.deterministic_fail is not None else 'n/a'} | 0 |",
        f"| Allocation pair F1 | {_num(result.pair_f1)} | ≥ 0.85 |",
        f"| Amount MAE (USD) | {_num(result.amount_mae)} | reported |",
        f"| Exact amount rate | {_pct(result.exact_amount_rate)} | reported |",
        f"| Unallocated within $5 | {_pct(result.unallocated_within_5)} | ≥ 85% |",
        f"| Metric value agreement | {_pct(result.metric_value_agreement)} | ≥ 95% |",
        f"| Status agreement | {_pct(result.status_agreement)} | ≥ 95% |",
        f"| Metric coverage Jaccard | {_num(result.coverage_jaccard)} | ≥ 0.95 |",
        f"| Evidence ID recall | {_num(result.evidence_recall)} | ≥ 0.7 |",
        f"| Evidence ID precision | {_num(result.evidence_precision)} | reported |",
        f"| Analyzed comparison recall | {_pct(result.analyzed_recall)} | 100% |",
        f"| Proposed test presence | {_pct(result.proposed_presence)} | reported |",
        f"| Feasibility agreement | {_pct(result.feasibility_agreement)} | reported |",
        f"| Creative overlap | {_pct(result.creative_overlap)} | reported |",
        f"| Mean judge score | not run | ≥ 4.0 / 5 |",
        "",
        "Targets apply to the held-out split. This file reports the cases that have an agent row.",
        "",
        "## Not run",
        "",
    ]
    skipped = [item.case_id for item in result.scores if not item.ran]
    lines.append("\n".join(f"- {case_id}" for case_id in skipped) if skipped else "None.")
    lines.extend(["", "## Per case", "", "| Case | Pair F1 | Amount MAE | Unallocated Δ | Value agreement | Evidence recall |", "| --- | --- | --- | --- | --- | --- |"])
    for item in result.scores:
        if not item.ran:
            lines.append(f"| {item.case_id} | no agent row | | | | |")
            continue
        lines.append(
            f"| {item.case_id} | {_num(item.pair_f1)} | {_num(item.amount_mae)} | {_num(item.unallocated_delta)} | "
            f"{_pct(item.metric_value_agreement)} | {_num(item.evidence_recall)} |"
        )
    worst = sorted(
        (item for item in result.scores if item.ran),
        key=lambda item: (item.pair_f1 if item.pair_f1 is not None else 1, -(item.amount_mae or 0)),
    )[:5]
    lines.extend(["", "## Largest differences", ""])
    if not worst:
        lines.append("No agent rows to compare.")
    for item in worst:
        lines.append(
            f"- {item.case_id}: pair F1 {_num(item.pair_f1)}, amount MAE {_num(item.amount_mae)}, "
            f"unallocated Δ {_num(item.unallocated_delta)}. {item.note}"
        )
    lines.append("")
    return "\n".join(lines)


def _select(dataset: Path, case_ids: list[str], split: str) -> tuple[list[str], str]:
    path = dataset.parent / "code" / "notes" / "split.json"
    if not path.is_file():
        return case_ids, "code/notes/split.json is not written yet, so every sample is included."
    payload = json.loads(path.read_text(encoding="utf-8"))
    if split == "all":
        chosen = list(payload.get("tuning") or []) + list(payload.get("held_out") or [])
    else:
        chosen = list(payload.get(split) or [])
    known = set(case_ids)
    return [case_id for case_id in chosen if case_id in known], f"IDs taken from {path.name}."


def _agent_rows(traces: Path, case_ids: list[str]) -> tuple[dict[str, OutputRow], list[str]]:
    found: dict[str, OutputRow] = {}
    missing: list[str] = []
    for case_id in case_ids:
        path = traces / f"{case_id}.json"
        row = None
        if path.is_file():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                payload = {}
            final = payload.get("final_row") if isinstance(payload, dict) else None
            if isinstance(final, dict) and final.get("case_id"):
                row = _from_final(final)
        if row is None:
            missing.append(case_id)
        else:
            found[case_id] = row
    return found, missing


def _from_final(final: dict) -> OutputRow:
    def column(name: str) -> list:
        value = final.get(name)
        if isinstance(value, str):
            value = json.loads(value) if value else []
        return list(value or [])

    raw = final.get("unallocated_budget_usd")
    unallocated = None if raw in (None, "") else float(raw)
    return OutputRow(
        case_id=str(final["case_id"]),
        allocations=column("allocations_json"),
        unallocated=unallocated,
        metrics=column("decision_metrics_json"),
        creatives=column("creative_recommendations_json"),
        comparisons=column("comparisons_json"),
        evidence=column("evidence_refs_json"),
        rationale=str(final.get("rationale") or ""),
    )


def _score(gold: dict[str, OutputRow], agent: dict[str, OutputRow], order: list[str], split: str, note: str) -> Calibration:
    result = Calibration(split=split, split_note=note, not_run=sum(1 for case_id in order if case_id not in agent))
    tp = fp = fn = 0
    amount_abs: list[float] = []
    amount_exact = amount_n = 0
    unallocated_close = 0
    value_hit = value_n = 0
    status_hit = status_n = 0
    jaccard_sum = 0.0
    recall_sum = precision_sum = 0.0
    analyzed_hit = analyzed_n = 0
    proposed_hit = proposed_n = 0
    feasibility_hit = feasibility_n = 0
    creative_hit = creative_n = 0
    for case_id in order:
        if case_id not in agent:
            result.scores.append(CaseScore(case_id=case_id, ran=False, note="no agent row"))
            continue
        agent_row = agent[case_id]
        gold_row = gold[case_id]
        result.compared += 1
        g_pairs = _pairs(gold_row)
        a_pairs = _pairs(agent_row)
        if not g_pairs and not a_pairs:
            case_tp, case_fp, case_fn = 1, 0, 0
        else:
            case_tp = len(g_pairs & a_pairs)
            case_fp = len(a_pairs - g_pairs)
            case_fn = len(g_pairs - a_pairs)
        tp += case_tp
        fp += case_fp
        fn += case_fn
        pair_f1 = _f1(case_tp, case_fp, case_fn)
        shared_amounts = []
        g_amount = _amounts(gold_row)
        a_amount = _amounts(agent_row)
        for pair in g_pairs & a_pairs:
            delta = abs(a_amount[pair] - g_amount[pair])
            shared_amounts.append(delta)
            amount_abs.append(delta)
            amount_n += 1
            if money_close(a_amount[pair], g_amount[pair]):
                amount_exact += 1
        mae = None if not shared_amounts else sum(shared_amounts) / len(shared_amounts)
        delta_u = None
        if gold_row.unallocated is not None and agent_row.unallocated is not None:
            delta_u = abs(agent_row.unallocated - gold_row.unallocated)
            if delta_u <= 5:
                unallocated_close += 1
        g_metrics = _metrics(gold_row)
        a_metrics = _metrics(agent_row)
        shared_metrics = set(g_metrics) & set(a_metrics)
        case_value_hit = case_value_n = case_status_hit = case_status_n = 0
        for pair in shared_metrics:
            for index in (0, 1):
                case_value_n += 1
                if close(g_metrics[pair][index], a_metrics[pair][index]):
                    case_value_hit += 1
            case_status_n += 1
            if g_metrics[pair][2:] == a_metrics[pair][2:]:
                case_status_hit += 1
        value_hit += case_value_hit
        value_n += case_value_n
        status_hit += case_status_hit
        status_n += case_status_n
        jaccard = _jaccard(set(g_metrics), set(a_metrics))
        jaccard_sum += jaccard
        g_ids = _evidence(gold_row)
        a_ids = _evidence(agent_row)
        recall = 1.0 if not g_ids else len(g_ids & a_ids) / len(g_ids)
        precision = 1.0 if not a_ids else len(g_ids & a_ids) / len(a_ids)
        recall_sum += recall
        precision_sum += precision
        g_tests = _analyzed(gold_row)
        a_tests = _analyzed(agent_row)
        analyzed_n += len(g_tests)
        analyzed_hit += len(g_tests & a_tests)
        if any(comp.get("status") == "proposed" for comp in gold_row.comparisons):
            proposed_n += 1
            if any(comp.get("status") == "proposed" for comp in agent_row.comparisons):
                proposed_hit += 1
        feasibility_n += _feasibility(gold_row, agent_row, hit := [])
        feasibility_hit += len(hit)
        for creative in gold_row.creatives:
            ad_id = creative.get("ad_variant_id")
            if not ad_id:
                continue
            creative_n += 1
            if any(item.get("ad_variant_id") == ad_id for item in agent_row.creatives):
                creative_hit += 1
        gaps = []
        if case_fn or case_fp:
            gaps.append(f"pairs only gold {case_fn}, only agent {case_fp}")
        result.scores.append(CaseScore(
            case_id=case_id, ran=True, pair_f1=pair_f1, amount_mae=mae, unallocated_delta=delta_u,
            metric_value_agreement=None if not case_value_n else case_value_hit / case_value_n,
            status_agreement=None if not case_status_n else case_status_hit / case_status_n,
            coverage_jaccard=jaccard, evidence_recall=recall, note="; ".join(gaps),
        ))
    result.pair_f1 = _f1(tp, fp, fn)
    result.amount_mae = None if not amount_abs else sum(amount_abs) / len(amount_abs)
    result.exact_amount_rate = None if not amount_n else amount_exact / amount_n
    result.unallocated_within_5 = None if not result.compared else unallocated_close / result.compared
    result.metric_value_agreement = None if not value_n else value_hit / value_n
    result.status_agreement = None if not status_n else status_hit / status_n
    result.coverage_jaccard = None if not result.compared else jaccard_sum / result.compared
    result.evidence_recall = None if not result.compared else recall_sum / result.compared
    result.evidence_precision = None if not result.compared else precision_sum / result.compared
    result.analyzed_recall = None if not analyzed_n else analyzed_hit / analyzed_n
    result.proposed_presence = None if not proposed_n else proposed_hit / proposed_n
    result.feasibility_agreement = None if not feasibility_n else feasibility_hit / feasibility_n
    result.creative_overlap = None if not creative_n else creative_hit / creative_n
    return result


def _feasibility(gold: OutputRow, agent: OutputRow, hits: list[bool]) -> int:
    gold_priced = [comp for comp in gold.comparisons if "estimated_cost_usd" in comp]
    agent_priced = [comp for comp in agent.comparisons if "estimated_cost_usd" in comp]
    for index, comp in enumerate(gold_priced):
        other = agent_priced[index] if index < len(agent_priced) else None
        ok = other is not None and money_close(comp.get("estimated_cost_usd"), other.get("estimated_cost_usd")) and money_close(
            comp.get("available_for_test_usd"), other.get("available_for_test_usd"),
        ) and bool(comp.get("fits_budget")) == bool(other.get("fits_budget"))
        if ok:
            hits.append(True)
    return len(gold_priced)


def _pairs(row: OutputRow) -> set[tuple[str, str]]:
    found = set()
    for item in row.allocations:
        amount = item.get("allocation_usd")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
            continue
        scope = (item.get("scope") or {}).get("scope_id")
        if item.get("ad_variant_id") and scope:
            found.add((item["ad_variant_id"], scope))
    return found


def _amounts(row: OutputRow) -> dict[tuple[str, str], float]:
    out = {}
    for item in row.allocations:
        scope = (item.get("scope") or {}).get("scope_id")
        if item.get("ad_variant_id") and scope:
            out[(item["ad_variant_id"], scope)] = float(item.get("allocation_usd") or 0)
    return out


def _metrics(row: OutputRow) -> dict[tuple[str, str], tuple]:
    out = {}
    for item in row.metrics:
        scope = (item.get("scope") or {}).get("scope_id")
        pair = (item.get("ad_variant_id"), scope)
        primary = item.get("primary") or {}
        secondary = item.get("secondary") or {}
        out[pair] = (
            primary.get("value"), secondary.get("value"),
            primary.get("status"), secondary.get("status"), secondary.get("meets_limit"),
        )
    return out


def _evidence(row: OutputRow) -> set[str]:
    return {item.get("source_id") for item in row.evidence if isinstance(item.get("source_id"), str)}


def _analyzed(row: OutputRow) -> set[tuple]:
    found = set()
    for comp in row.comparisons:
        if comp.get("status") != "analyzed" or not comp.get("comparison_id"):
            continue
        found.add((comp["comparison_id"], tuple(comp.get("arms") or [])))
    return found


def _jaccard(left: set, right: set) -> float:
    if not left and not right:
        return 1.0
    return len(left & right) / len(left | right)


def _f1(tp: int, fp: int, fn: int) -> float:
    if tp == 0 and fp == 0 and fn == 0:
        return 1.0
    denom = 2 * tp + fp + fn
    return 0.0 if denom == 0 else (2 * tp) / denom


def _append_not_run(path: Path, missing: list[str]) -> None:
    lines = ["", "## No agent row", "", "These sample cases have no final_row in the trace, so they were not scored.", ""]
    lines.extend(f"- {case_id}" for case_id in missing)
    lines.append("")
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))


def _empty_sample(missing: list[str]) -> str:
    lines = ["# Evaluation: sample", "", "No agent rows were found.", "", "## No agent row", ""]
    lines.extend(f"- {case_id}" for case_id in missing)
    lines.append("")
    return "\n".join(lines)


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _num(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"
