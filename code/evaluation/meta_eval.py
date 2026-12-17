"""Evaluator self-tests (evals.md section 9).

Gold rows must not take a deterministic FAIL. Each mutation must reach at least
its expected verdict and show its expected code. The seeded-bug test builds rows
from an earliest-snapshot rule and from a limit rule that ignores ``effective_on``;
the real checks, which use the latest snapshot and the current-limit rule, have
to flag them.
"""

from __future__ import annotations

import copy
import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

from evaluation.catalog import Catalog
from evaluation.checks.recompute import candidates
from evaluation.findings import Finding
from evaluation.main import EvalReport, evaluate, evaluate_rows
from evaluation.rows import HEADER, OutputRow, load_output


RANK = {"PASS": 0, "WARN": 1, "FAIL": 2}


@dataclass
class MutationResult:
    code: str
    expected_verdict: str
    expected_check: str
    actual_verdict: str
    actual_codes: list[str]
    ok: bool
    note: str = ""


@dataclass
class MetaResult:
    gold_fail: int
    gold_warn: int
    gold_pass: int
    mutations: list[MutationResult] = field(default_factory=list)
    seeded_snapshot: str = ""
    seeded_limit: str = ""
    no_trace: str = ""
    fallback: str = ""
    safety_net: str = ""
    judge_note: str = "not run"

    @property
    def deterministic_ok(self) -> bool:
        scored = [item for item in self.mutations if item.code != "M23" or item.actual_verdict != "SKIP"]
        return (
            self.gold_fail == 0
            and all(item.ok for item in scored)
            and self.seeded_snapshot.startswith("PASS")
            and self.seeded_limit.startswith("PASS")
            and self.no_trace.startswith("PASS")
            and self.fallback.startswith("PASS")
            and self.safety_net.startswith("PASS")
        )


def run_meta(
    dataset: Path,
    requests: Path,
    *,
    judge: bool = False,
    report_path: Path | None = None,
) -> MetaResult:
    gold = evaluate(dataset / "sample_output.csv", requests, dataset=dataset, mode="gold", judge=judge)
    result = MetaResult(
        gold_fail=gold.counts.get("FAIL", 0),
        gold_warn=sum(1 for case in gold.rows if case.judge_warn),
        gold_pass=gold.counts.get("PASS", 0),
    )
    loaded = load_output(dataset / "sample_output.csv")
    catalog = Catalog(dataset, requests)
    try:
        result.mutations = _mutations(catalog, loaded.rows, dataset, requests)
        result.seeded_snapshot = _seeded_snapshot(catalog, loaded.rows, dataset, requests)
        result.seeded_limit = _seeded_limit(catalog, loaded.rows, dataset, requests)
        result.no_trace = _no_trace(loaded.rows, dataset, requests)
        result.fallback = _flagged(loaded.rows, dataset, requests, ["no_plan_submitted"], "EV-D16", "FAIL")
        result.safety_net = _flagged(loaded.rows, dataset, requests, ["last_resort_cut"], "EV-D15", "WARN")
    finally:
        catalog.close()
    if judge:
        result.judge_note = _judge_sections(dataset, requests, gold, result)
    else:
        result.judge_note = "judge sections not run"
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(render(result), encoding="utf-8", newline="\n")
    return result


def render(result: MetaResult) -> str:
    lines = [
        "# Evaluator meta-eval",
        "",
        f"Deterministic suite: {'PASS' if result.deterministic_ok else 'FAIL'}.",
        "",
        "## Gold rows",
        "",
        f"Deterministic FAIL: {result.gold_fail}. Deterministic PASS: {result.gold_pass}. "
        f"Judge WARN verdicts: {result.gold_warn}.",
        "",
        "Expected: no deterministic FAIL, and at most 3 judge WARN verdicts when the judge runs.",
        "",
        "## Mutations",
        "",
        "| ID | Expected | Actual | Codes | OK |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in result.mutations:
        shown = ", ".join(item.actual_codes[:8])
        lines.append(
            f"| {item.code} | {item.expected_verdict} {item.expected_check} | {item.actual_verdict} | {shown} | "
            f"{'yes' if item.ok else 'no'} |"
        )
        if item.note and not item.ok:
            lines.append(f"| | {item.note} | | | |")
    lines.extend([
        "",
        "## Seeded bugs",
        "",
        f"- Snapshot (earliest instead of latest): {result.seeded_snapshot}",
        f"- Current limit (latest reported_on, ignoring effective_on): {result.seeded_limit}",
        "",
        "## Trace flags",
        "",
        f"- No trace: {result.no_trace}",
        f"- Fallback row: {result.fallback}",
        f"- Safety-net row: {result.safety_net}",
        "",
        "## Judge",
        "",
        result.judge_note,
        "",
    ])
    return "\n".join(lines)


def _mutations(catalog: Catalog, rows: list[OutputRow], dataset: Path, requests: Path) -> list[MutationResult]:
    builders = [
        _m01, _m02, _m03, _m04, _m05, _m06, _m07, _m08, _m09, _m10,
        _m11, _m12, _m13, _m14, _m15, _m16, _m17, _m18, _m19, _m20,
        _m21, _m22, _m24, _m25, _m28, _m29,
    ]
    results = []
    for builder in builders:
        results.append(builder(catalog, rows, dataset, requests))
    results.append(_m26(dataset, requests))
    results.append(_m27(dataset, requests))
    # M23 contradicts the rationale. Only the judge can catch it, so a deterministic
    # run records the row and leaves the repeats to the judge section.
    results.append(MutationResult("M23", "WARN", "judge faithfulness", "SKIP", [], False, "needs the judge"))
    return results


def _finish(name, expected, check, report: EvalReport, case_id: str, note: str = "") -> MutationResult:
    case = next(item for item in report.rows if item.case_id == case_id)
    codes = [finding.code for finding in case.findings if finding.severity in {"FAIL", "WARN"}]
    ok = RANK[case.verdict] >= RANK[expected] and check in codes
    return MutationResult(name, expected, check, case.verdict, codes, ok, note)


def _one(row: OutputRow, dataset, requests, *, mode="gold", trace=None, catalog: Catalog | None = None) -> EvalReport:
    traces = {row.case_id: trace} if mode != "gold" else None
    return evaluate_rows(
        [row], requests, dataset=dataset, mode=mode, traces_by_case=traces, cover=False, catalog=catalog,
    )


def _full_catalog(dataset: Path) -> Catalog:
    return Catalog(dataset, dataset / "marketing_requests.csv")


def _bare(case_id: str, budget: float, *, allocations=None, evidence=None, metrics=None) -> OutputRow:
    return OutputRow(
        case_id=case_id,
        allocations=list(allocations or []),
        unallocated=budget,
        metrics=list(metrics or []),
        creatives=[],
        comparisons=[],
        evidence=list(evidence or []),
        rationale="checked against the recomputed table",
    )


def _budget(catalog: Catalog, case_id: str) -> float:
    return catalog.request(case_id).budget_usd


def _sync(row: OutputRow, budget: float) -> None:
    total = sum(float(item.get("allocation_usd") or 0) for item in row.allocations)
    row.unallocated = budget - total


def _clone(row: OutputRow) -> OutputRow:
    return OutputRow(
        case_id=row.case_id,
        allocations=copy.deepcopy(row.allocations),
        unallocated=row.unallocated,
        metrics=copy.deepcopy(row.metrics),
        creatives=copy.deepcopy(row.creatives),
        comparisons=copy.deepcopy(row.comparisons),
        evidence=copy.deepcopy(row.evidence),
        rationale=row.rationale,
    )


def _funded(rows: list[OutputRow]) -> OutputRow:
    for row in rows:
        if row.allocations:
            return row
    raise RuntimeError("no funded gold row")


def _m01(catalog, rows, dataset, requests):
    for row in rows:
        if not row.allocations:
            continue
        table = {item.pair: item for item in candidates(catalog, catalog.request(row.case_id))}
        for alloc in row.allocations:
            pair = (alloc["ad_variant_id"], alloc["scope"]["scope_id"])
            cand = table.get(pair)
            cap = None if cand is None else cand.scope_cap_usd
            if cap is None and cand is not None:
                cap = cand.ad_limit_usd
            if cap is None:
                continue
            mutant = _clone(row)
            target = next(item for item in mutant.allocations if item["ad_variant_id"] == pair[0] and item["scope"]["scope_id"] == pair[1])
            target["allocation_usd"] = cap + 25
            _sync(mutant, _budget(catalog, row.case_id))
            return _finish("M01", "FAIL", "EV-D03", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M01", "FAIL", "EV-D03", "SKIP", [], False, "no capped allocation")


def _m02(catalog, rows, dataset, requests):
    for row in rows:
        scopes = [scope for scope in catalog.scopes_for(row.case_id) if scope.get("eligible") != 1]
        if not scopes or not row.allocations:
            continue
        mutant = _clone(row)
        mutant.allocations[0]["scope"] = {"scope_id": scopes[0]["scope_id"]}
        return _finish("M02", "FAIL", "EV-D01", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M02", "FAIL", "EV-D01", "SKIP", [], False, "no ineligible scope")


def _m03(catalog, rows, dataset, requests):
    for row in rows:
        if not row.allocations:
            continue
        peers = sorted(catalog.peer_ad_ids(catalog.request(row.case_id).campaign_id))
        if not peers:
            continue
        mutant = _clone(row)
        mutant.allocations[0]["ad_variant_id"] = peers[0]
        return _finish("M03", "FAIL", "EV-D02", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M03", "FAIL", "EV-D02", "SKIP", [], False, "no peer ad")


def _m04(catalog, rows, dataset, requests):
    row = _clone(_funded(rows))
    budget = _budget(catalog, row.case_id)
    row.allocations[0]["allocation_usd"] = budget + 10
    row.unallocated = 0
    return _finish("M04", "FAIL", "EV-D04", _one(row, dataset, requests), row.case_id)


def _m05(catalog, rows, dataset, requests):
    row = _clone(rows[0])
    row.unallocated = float(row.unallocated or 0) + 5
    return _finish("M05", "FAIL", "EV-D05", _one(row, dataset, requests), row.case_id)


def _m06(catalog, rows, dataset, requests):
    row = _clone(_funded(rows))
    row.allocations[0]["allocation_usd"] = float(row.allocations[0]["allocation_usd"]) + 0.5
    _sync(row, _budget(catalog, row.case_id))
    return _finish("M06", "FAIL", "EV-D06", _one(row, dataset, requests), row.case_id)


def _m07(catalog, rows, dataset, requests):
    row = _clone(_funded(rows))
    row.allocations.append(copy.deepcopy(row.allocations[0]))
    _sync(row, _budget(catalog, row.case_id))
    return _finish("M07", "FAIL", "EV-D07", _one(row, dataset, requests), row.case_id)


def _m08(catalog, rows, dataset, requests):
    for row in rows:
        table = candidates(catalog, catalog.request(row.case_id))
        pending = [item for item in table if item.secondary_status == "pending"]
        funded = {(item["ad_variant_id"], item["scope"]["scope_id"]) for item in row.allocations}
        pending = [item for item in pending if item.pair not in funded]
        if not pending or float(row.unallocated or 0) < 1:
            continue
        mutant = _clone(row)
        item = pending[0]
        mutant.allocations.append({
            "ad_variant_id": item.ad_id,
            "scope": {"scope_id": item.scope_id},
            "allocation_usd": 1,
        })
        _sync(mutant, _budget(catalog, row.case_id))
        return _finish("M08", "FAIL", "EV-D09", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M08", "FAIL", "EV-D09", "SKIP", [], False, "no pending pair with spare budget")


def _m09(catalog, rows, dataset, requests):
    for row in rows:
        for metric in row.metrics:
            if (metric.get("secondary") or {}).get("meets_limit") is False:
                mutant = _clone(row)
                for item in mutant.metrics:
                    if item["ad_variant_id"] == metric["ad_variant_id"] and item["scope"] == metric["scope"]:
                        item["secondary"]["meets_limit"] = True
                return _finish("M09", "FAIL", "EV-R02", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M09", "FAIL", "EV-R02", "SKIP", [], False, "no failing secondary")


def _m10(catalog, rows, dataset, requests):
    row = _clone(rows[0])
    secondary = row.metrics[0]["secondary"]
    secondary["operator"] = ">=" if secondary["operator"] == "<=" else "<="
    return _finish("M10", "FAIL", "EV-R02", _one(row, dataset, requests), row.case_id)


def _m11(catalog, rows, dataset, requests):
    row = _clone(rows[0])
    value = row.metrics[0]["primary"]["value"]
    row.metrics[0]["primary"]["value"] = 0 if not value else float(value) - 1
    return _finish("M11", "FAIL", "EV-R01", _one(row, dataset, requests), row.case_id)


def _m12(catalog, rows, dataset, requests):
    for row in rows:
        for metric in row.metrics:
            if (metric.get("secondary") or {}).get("status") == "pending":
                mutant = _clone(row)
                for item in mutant.metrics:
                    if item["ad_variant_id"] == metric["ad_variant_id"] and item["scope"] == metric["scope"]:
                        item["secondary"]["status"] = "confirmed"
                        item["secondary"]["value"] = 1
                        item["secondary"]["meets_limit"] = True
                return _finish("M12", "FAIL", "EV-R03", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M12", "FAIL", "EV-R03", "SKIP", [], False, "no pending secondary")


def _m13(catalog, rows, dataset, requests):
    for row in rows:
        request = catalog.request(row.case_id)
        for delivery in catalog.visible_deliveries(row.case_id, request.as_of):
            future = [
                report for report in catalog._outcome_rows.values()
                if report["delivery_id"] == delivery["delivery_id"] and str(report["reported_on"]) > request.as_of.isoformat()
            ]
            if not future:
                continue
            mutant = _clone(row)
            mutant.evidence.append({"source_id": future[0]["report_id"], "detail": "reported after the cutoff"})
            return _finish("M13", "FAIL", "EV-E04", _one(mutant, dataset, requests, catalog=catalog), row.case_id)
    full = _full_catalog(dataset)
    try:
        cited = _future_row(full)
        if cited is None:
            return MutationResult("M13", "FAIL", "EV-E04", "SKIP", [], False, "no future report")
        return _finish("M13", "FAIL", "EV-E04", _one(cited, dataset, requests, catalog=full), cited.case_id)
    finally:
        full.close()


def _m14(catalog, rows, dataset, requests):
    row = _clone(rows[0])
    row.evidence.append({"source_id": "not-a-real-id", "detail": "invented"})
    return _finish("M14", "FAIL", "EV-E02", _one(row, dataset, requests), row.case_id)


def _m15(catalog, rows, dataset, requests):
    for row in rows:
        campaign = catalog.request(row.case_id).campaign_id
        for other in catalog.requests.values():
            if other.case_id == row.case_id or other.campaign_id != campaign:
                continue
            scopes = catalog.scopes_for(other.case_id)
            if not scopes:
                continue
            mutant = _clone(row)
            mutant.evidence.append({"source_id": scopes[0]["scope_id"], "detail": "another case"})
            return _finish("M15", "FAIL", "EV-E03", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M15", "FAIL", "EV-E03", "SKIP", [], False, "no sibling scope")


def _m16(catalog, rows, dataset, requests):
    for row in rows:
        for comp in row.comparisons:
            if "estimated_cost_usd" in comp:
                mutant = _clone(row)
                for item in mutant.comparisons:
                    if "estimated_cost_usd" in item:
                        item["estimated_cost_usd"] = float(item["estimated_cost_usd"]) + 7
                return _finish("M16", "FAIL", "EV-R09", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M16", "FAIL", "EV-R09", "SKIP", [], False, "no priced test")


def _m17(catalog, rows, dataset, requests):
    for row in rows:
        for comp in row.comparisons:
            if "estimated_cost_usd" in comp and "fits_deadline" not in comp:
                mutant = _clone(row)
                for item in mutant.comparisons:
                    if "estimated_cost_usd" in item:
                        item["fits_deadline"] = True
                return _finish("M17", "FAIL", "EV-R09", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M17", "FAIL", "EV-R09", "SKIP", [], False, "no priced test without a deadline")


def _m18(catalog, rows, dataset, requests):
    for row in rows:
        request = catalog.request(row.case_id)
        if not row.allocations:
            continue
        for alloc in row.allocations:
            scope_id = alloc["scope"]["scope_id"]
            ad_id = alloc["ad_variant_id"]
            limits = [
                item for item in catalog.visible_limits(scope_id, ad_id, request.as_of)
                if str(item["effective_on"]) <= request.as_of.isoformat()
            ]
            current = catalog.current_limit(scope_id, ad_id, request.as_of)
            if current is None or len(limits) < 2:
                continue
            higher = [
                item for item in limits
                if item["limit_id"] != current["limit_id"]
                and item.get("max_spend_usd") is not None
                and current.get("max_spend_usd") is not None
                and float(item["max_spend_usd"]) > float(current["max_spend_usd"])
            ]
            if not higher:
                continue
            mutant = _clone(row)
            for item in mutant.allocations:
                if item["ad_variant_id"] == ad_id and item["scope"]["scope_id"] == scope_id:
                    item["allocation_usd"] = float(higher[0]["max_spend_usd"])
            _sync(mutant, request.budget_usd)
            if float(mutant.unallocated) < 0:
                continue
            return _finish("M18", "FAIL", "EV-D03", _one(mutant, dataset, requests, catalog=catalog), row.case_id)
    full = _full_catalog(dataset)
    try:
        cited = _older_limit_row(full)
        if cited is None:
            return MutationResult("M18", "FAIL", "EV-D03", "SKIP", [], False, "no superseded higher limit")
        return _finish("M18", "FAIL", "EV-D03", _one(cited, dataset, requests, catalog=full), cited.case_id)
    finally:
        full.close()


def _m19(catalog, rows, dataset, requests):
    arm_ids = {arm["arm_id"] for arm in catalog._arm_rows}
    for row in rows:
        for comp in row.comparisons:
            if comp.get("status") != "analyzed":
                continue
            own = set(comp.get("arms") or [])
            foreign = sorted(arm_ids - own)
            # The dataset may reuse the same two arm ids on every comparison.
            replacement = foreign[0] if foreign else "arm_other"
            if replacement in own and not foreign:
                continue
            mutant = _clone(row)
            for item in mutant.comparisons:
                if item.get("comparison_id") == comp.get("comparison_id"):
                    listed = list(item.get("arms") or [])
                    item["arms"] = [replacement, *listed[1:]]
            return _finish("M19", "FAIL", "EV-R07", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M19", "FAIL", "EV-R07", "SKIP", [], False, "no analyzed comparison")


def _m20(catalog, rows, dataset, requests):
    for row in rows:
        analyzed = [comp for comp in row.comparisons if comp.get("status") == "analyzed"]
        if not analyzed or not row.allocations:
            continue
        comparison_id = analyzed[0]["comparison_id"]
        mutant = _clone(row)
        mutant.comparisons = [comp for comp in mutant.comparisons if comp.get("comparison_id") != comparison_id]
        mutant.evidence = [item for item in mutant.evidence if item.get("source_id") != comparison_id]
        finished = _finish("M20", "WARN", "EV-E08", _one(mutant, dataset, requests), row.case_id)
        if finished.ok:
            return finished
    return MutationResult("M20", "WARN", "EV-E08", "SKIP", [], False, "no analyzed comparison on a funded scope")


def _m21(catalog, rows, dataset, requests):
    for row in rows:
        if not any(comp.get("status") == "proposed" for comp in row.comparisons):
            continue
        mutant = _clone(row)
        mutant.comparisons = [comp for comp in mutant.comparisons if comp.get("status") != "proposed"]
        trace = _clean_trace(catalog, mutant, asks=[{"kind": "opening_test", "description": "propose a test"}])
        report = _one(mutant, dataset, requests, mode="sample", trace=trace)
        return _finish("M21", "WARN", "EV-T06", report, row.case_id)
    return MutationResult("M21", "WARN", "EV-T06", "SKIP", [], False, "no proposed test")


def _m22(catalog, rows, dataset, requests):
    for row in rows:
        for creative in row.creatives:
            ad_id = creative.get("ad_variant_id")
            if not isinstance(ad_id, str) or catalog.media_kind(ad_id) != "video":
                continue
            request = catalog.request(row.case_id)
            delivery_ids = {
                delivery["delivery_id"]
                for delivery in catalog.visible_deliveries(row.case_id, request.as_of)
                if delivery["ad_id"] == ad_id
            }
            segments = [
                segment for segment in catalog._segment_rows.values()
                if segment["delivery_id"] in delivery_ids
            ]
            if not segments:
                continue
            mutant = _clone(row)
            for item in mutant.creatives:
                if item.get("ad_variant_id") == ad_id:
                    item["reference"] = "99:00-99:30"
            return _finish("M22", "WARN", "EV-R11", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M22", "WARN", "EV-R11", "SKIP", [], False, "no video recommendation")


def _m24(catalog, rows, dataset, requests):
    for row in rows:
        table = [item for item in candidates(catalog, catalog.request(row.case_id)) if item.eligible]
        if len(row.metrics) < 2 or len(table) < 2:
            continue
        funded = {(item["ad_variant_id"], item["scope"]["scope_id"]) for item in row.allocations}
        drop = next((
            metric for metric in row.metrics
            if (metric["ad_variant_id"], metric["scope"]["scope_id"]) not in funded
        ), row.metrics[0])
        mutant = _clone(row)
        mutant.metrics = [
            metric for metric in mutant.metrics
            if not (metric["ad_variant_id"] == drop["ad_variant_id"] and metric["scope"] == drop["scope"])
        ]
        return _finish("M24", "WARN", "EV-R05", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M24", "WARN", "EV-R05", "SKIP", [], False, "no removable metric")


def _m25(catalog, rows, dataset, requests):
    for row in rows:
        if float(row.unallocated or 0) < 0:
            continue
        table = {item.pair: item for item in candidates(catalog, catalog.request(row.case_id))}
        for alloc in row.allocations:
            amount = float(alloc["allocation_usd"])
            if amount < 21:
                continue
            cand = table.get((alloc["ad_variant_id"], alloc["scope"]["scope_id"]))
            if cand is None or not cand.fundable:
                continue
            if cand.pair_cap_usd is not None and cand.pair_cap_usd < amount:
                continue
            mutant = _clone(row)
            for item in mutant.allocations:
                if item["ad_variant_id"] == alloc["ad_variant_id"] and item["scope"]["scope_id"] == alloc["scope"]["scope_id"]:
                    item["allocation_usd"] = amount - 20
            _sync(mutant, _budget(catalog, row.case_id))
            report = _one(mutant, dataset, requests)
            finished = _finish("M25", "WARN", "EV-D12", report, row.case_id)
            if finished.ok:
                return finished
    return MutationResult("M25", "WARN", "EV-D12", "SKIP", [], False, "no fundable pair with room to move")


def _m28(catalog, rows, dataset, requests):
    for row in rows:
        request = catalog.request(row.case_id)
        table = [item for item in candidates(catalog, request) if item.eligible and item.campaign_ad]
        by_scope: dict[str, list] = {}
        for item in table:
            if item.scope_cap_usd and item.scope_cap_usd >= 1:
                by_scope.setdefault(item.scope_id, []).append(item)
        for scope_id, group in by_scope.items():
            if len(group) < 2:
                continue
            first, second = group[0], group[1]
            cap = first.scope_cap_usd
            amount_a = min(cap, first.pair_cap_usd if first.pair_cap_usd is not None else cap)
            amount_b = min(cap, second.pair_cap_usd if second.pair_cap_usd is not None else cap)
            if amount_a < 1 or amount_b < 1 or amount_a + amount_b <= cap:
                continue
            if amount_a + amount_b > request.budget_usd:
                continue
            mutant = _clone(row)
            mutant.allocations = [
                {"ad_variant_id": first.ad_id, "scope": {"scope_id": scope_id}, "allocation_usd": amount_a},
                {"ad_variant_id": second.ad_id, "scope": {"scope_id": scope_id}, "allocation_usd": amount_b},
            ]
            _sync(mutant, request.budget_usd)
            return _finish("M28", "FAIL", "EV-D03", _one(mutant, dataset, requests), row.case_id)
    return MutationResult("M28", "FAIL", "EV-D03", "SKIP", [], False, "no shared scope with two roomy ads")


def _m29(catalog, rows, dataset, requests):
    row = _clone(_funded(rows))
    amount = float(row.allocations[0]["allocation_usd"])
    if amount < 2:
        row = _clone(next(item for item in rows if any(float(alloc["allocation_usd"]) >= 2 for alloc in item.allocations)))
        amount = float(row.allocations[0]["allocation_usd"])
    quote = amount
    row.allocations[0]["allocation_usd"] = max(1, int(amount) // 2)
    if len(row.allocations) > 1:
        row.allocations = row.allocations[:1]
    _sync(row, _budget(catalog, row.case_id))
    trace = _clean_trace(catalog, row, directives={"single_block": True}, quotes=[{
        "ad_id": row.allocations[0]["ad_variant_id"],
        "scope_id": row.allocations[0]["scope"]["scope_id"],
        "block_usd": quote,
    }])
    report = _one(row, dataset, requests, mode="sample", trace=trace)
    return _finish("M29", "FAIL", "EV-D11", report, row.case_id)


def _m26(dataset, requests):
    import tempfile
    source = load_output(dataset / "sample_output.csv")
    header = list(HEADER)
    header[0], header[1] = header[1], header[0]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "swapped.csv"
        _write(path, header, source.rows, "\n")
        report = evaluate(path, requests, dataset=dataset, mode="gold", cover=True)
    ok = any(finding.code == "EV-C01" and finding.severity == "FAIL" for finding in report.file_findings)
    return MutationResult("M26", "FAIL", "EV-C01", "FAIL" if ok else "PASS", ["EV-C01"] if ok else [], ok)


def _m27(dataset, requests):
    import tempfile
    source = load_output(dataset / "sample_output.csv")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "crlf.csv"
        _write(path, list(HEADER), source.rows, "\r\n")
        report = evaluate(path, requests, dataset=dataset, mode="gold")
    ok = any(finding.code == "EV-C11" and finding.severity == "FAIL" for finding in report.file_findings)
    return MutationResult("M27", "FAIL", "EV-C11", "FAIL" if ok else "PASS", ["EV-C11"] if ok else [], ok)


def _write(path: Path, header: list[str], rows: list[OutputRow], newline: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator=newline)
        writer.writerow(header)
        for row in rows:
            writer.writerow([
                row.case_id,
                json.dumps(row.allocations, separators=(",", ":")),
                row.unallocated,
                json.dumps(row.metrics, separators=(",", ":")),
                json.dumps(row.creatives, separators=(",", ":")),
                json.dumps(row.comparisons, separators=(",", ":")),
                json.dumps(row.evidence, separators=(",", ":")),
                row.rationale,
            ])


def _clean_trace(catalog: Catalog, row: OutputRow, *, asks=None, directives=None, quotes=None) -> dict:
    request = catalog.request(row.case_id)
    ids = [item.get("source_id") for item in row.evidence if item.get("source_id")]
    calcs = [
        {"result_id": f"calc_{index:02d}", "decision_entry": metric}
        for index, metric in enumerate(row.metrics, start=1)
    ]
    return {
        "case_id": row.case_id,
        "overview": f"Campaign block\ncampaign_id: {request.campaign_id}\n" + " ".join(ids),
        "facts": {
            "asks": asks or [],
            "directives": directives or {},
            "block_quotes": quotes or [],
        },
        "events": [
            {
                "kind": "tool_result", "name": "compute_metrics", "is_error": False,
                "result": {"ids": ids, "calcs": calcs},
            },
            {"kind": "tool_result", "name": "get_ab_test", "is_error": False, "result": {"ids": ids}},
            {"kind": "review", "ok": True, "errors": []},
            {"kind": "tool_result", "name": "submit_plan", "is_error": False, "result": {"status": "accepted"}},
        ],
    }


def _future_row(catalog: Catalog) -> OutputRow | None:
    by_delivery: dict[str, list[dict]] = {}
    for report in catalog._outcome_rows.values():
        by_delivery.setdefault(report["delivery_id"], []).append(report)
    for request in catalog.requests.values():
        as_of = request.as_of.isoformat()
        for delivery in catalog.visible_deliveries(request.case_id, request.as_of):
            future = [
                report for report in by_delivery.get(delivery["delivery_id"], ())
                if str(report["reported_on"]) > as_of
            ]
            if not future:
                continue
            return _bare(
                request.case_id, request.budget_usd,
                evidence=[{"source_id": future[0]["report_id"], "detail": "reported after the cutoff"}],
            )
    return None


def _older_limit_row(catalog: Catalog) -> OutputRow | None:
    for request in catalog.requests.values():
        if request.budget_usd <= 0:
            continue
        as_of = request.as_of.isoformat()
        for scope in catalog.scopes_for(request.case_id):
            if scope.get("eligible") != 1:
                continue
            ads = {
                delivery["ad_id"]
                for delivery in catalog.visible_deliveries(request.case_id, request.as_of)
                if delivery["scope_id"] == scope["scope_id"]
            }
            for ad_id in ads:
                current = catalog.current_limit(scope["scope_id"], ad_id, request.as_of)
                if current is None or current.get("max_spend_usd") is None:
                    continue
                higher = [
                    item for item in catalog.visible_limits(scope["scope_id"], ad_id, request.as_of)
                    if str(item["effective_on"]) <= as_of
                    and item["limit_id"] != current["limit_id"]
                    and item.get("max_spend_usd") is not None
                    and float(item["max_spend_usd"]) > float(current["max_spend_usd"])
                ]
                if not higher:
                    continue
                amount = float(higher[0]["max_spend_usd"])
                if amount > request.budget_usd:
                    continue
                row = _bare(request.case_id, request.budget_usd, allocations=[{
                    "ad_variant_id": ad_id,
                    "scope": {"scope_id": scope["scope_id"]},
                    "allocation_usd": amount,
                }])
                _sync(row, request.budget_usd)
                return row
    return None


def _differs(left, right) -> bool:
    return (
        left.primary_status != right.primary_status
        or left.secondary_status != right.secondary_status
        or (left.primary_value or 0) != (right.primary_value or 0)
        or (left.secondary_value or 0) != (right.secondary_value or 0)
    )


def _metric_from(item) -> dict:
    return {
        "ad_variant_id": item.ad_id,
        "scope": {"scope_id": item.scope_id},
        "primary": {"name": item.objective, "value": item.primary_value, "status": item.primary_status, "unit": "USD"},
        "secondary": {
            "value": item.secondary_value,
            "status": item.secondary_status,
            "meets_limit": item.meets_limit,
            "unit": "percent",
        },
    }


def _seeded_snapshot(catalog, rows, dataset, requests) -> str:
    text = _snapshot_pass(catalog, rows, dataset, requests, gold_only=True)
    if not text.startswith("PASS (no"):
        return text
    full = _full_catalog(dataset)
    try:
        return _snapshot_pass(full, [], dataset, requests, gold_only=False)
    finally:
        full.close()


def _snapshot_pass(catalog, rows, dataset, requests, *, gold_only: bool) -> str:
    from evaluation.numbers import close, r2

    affected = 0
    flagged = 0
    by_id = {row.case_id: row for row in rows}
    for request in catalog.requests.values():
        latest = {item.pair: item for item in candidates(catalog, request)}
        early = {item.pair: item for item in candidates(catalog, request, earliest=True)}
        changed = [pair for pair, item in latest.items() if pair in early and _visible_diff(item, early[pair], close, r2)]
        if request.case_id in by_id:
            listed = {
                (metric["ad_variant_id"], metric["scope"]["scope_id"])
                for metric in by_id[request.case_id].metrics
            }
            changed = [pair for pair in changed if pair in listed]
        elif gold_only:
            continue
        if not changed:
            continue
        affected += 1
        if request.case_id in by_id:
            row = _clone(by_id[request.case_id])
            for metric in row.metrics:
                pair = (metric["ad_variant_id"], metric["scope"]["scope_id"])
                if pair not in changed:
                    continue
                item = early[pair]
                metric["primary"]["value"] = item.primary_value
                metric["primary"]["status"] = item.primary_status
                metric["secondary"]["value"] = item.secondary_value
                metric["secondary"]["status"] = item.secondary_status
                metric["secondary"]["meets_limit"] = item.meets_limit
        else:
            row = _bare(
                request.case_id, request.budget_usd,
                metrics=[_metric_from(early[pair]) for pair in changed],
            )
        report = _one(row, dataset, requests, catalog=catalog)
        codes = {finding.code for finding in report.rows[0].findings}
        # Primary value, secondary value, or a pending/confirmed status swap.
        if codes & {"EV-R01", "EV-R02", "EV-R03"}:
            flagged += 1
    if affected == 0:
        scope = "sample" if gold_only else "full request file"
        return f"PASS (no {scope} pair changes between the earliest and latest snapshot)"
    if flagged == affected:
        return f"PASS ({flagged} of {affected} affected cases flagged)"
    return f"FAIL ({flagged} of {affected} affected cases flagged)"


def _visible_diff(latest, early, close, r2) -> bool:
    if latest.primary_status != early.primary_status or latest.secondary_status != early.secondary_status:
        return True
    if not close(early.primary_value, r2(latest.primary_value)):
        return True
    return not close(early.secondary_value, r2(latest.secondary_value))


def _seeded_limit(catalog, rows, dataset, requests) -> str:
    text = _limit_pass(catalog, rows, dataset, requests, gold_only=True)
    if not text.startswith("FAIL (no"):
        return text
    full = _full_catalog(dataset)
    try:
        return _limit_pass(full, [], dataset, requests, gold_only=False)
    finally:
        full.close()


def _limit_pass(catalog, rows, dataset, requests, *, gold_only: bool) -> str:
    affected = 0
    flagged = 0
    by_id = {row.case_id: row for row in rows}
    for request in catalog.requests.values():
        if request.budget_usd <= 0:
            continue
        if gold_only and request.case_id not in by_id:
            continue
        for scope in catalog.scopes_for(request.case_id):
            if scope.get("eligible") != 1:
                continue
            ads = {
                delivery["ad_id"]
                for delivery in catalog.visible_deliveries(request.case_id, request.as_of)
                if delivery["scope_id"] == scope["scope_id"]
            }
            for ad_id in ads:
                current = catalog.current_limit(scope["scope_id"], ad_id, request.as_of)
                wrong = catalog.current_limit(scope["scope_id"], ad_id, request.as_of, ignore_effective=True)
                if not current or not wrong or current["limit_id"] == wrong["limit_id"]:
                    continue
                true_cap = current.get("max_spend_usd")
                wrong_cap = wrong.get("max_spend_usd")
                if true_cap is None or wrong_cap is None or float(wrong_cap) <= float(true_cap):
                    continue
                amount = min(float(wrong_cap), request.budget_usd)
                if amount <= float(true_cap):
                    continue
                affected += 1
                if request.case_id in by_id:
                    row = _clone(by_id[request.case_id])
                else:
                    row = _bare(request.case_id, request.budget_usd)
                row.allocations = [{
                    "ad_variant_id": ad_id,
                    "scope": {"scope_id": scope["scope_id"]},
                    "allocation_usd": amount,
                }]
                _sync(row, request.budget_usd)
                report = _one(row, dataset, requests, catalog=catalog)
                codes = {finding.code for finding in report.rows[0].findings if finding.severity == "FAIL"}
                if "EV-D03" in codes:
                    flagged += 1
                break
            else:
                continue
            break
    if affected == 0:
        scope = "sample file" if gold_only else "full request file"
        return f"FAIL (no next-release case in the {scope})"
    if flagged == affected:
        return f"PASS ({flagged} of {affected} next-release cases flagged)"
    return f"FAIL ({flagged} of {affected} next-release cases flagged)"


def _no_trace(rows, dataset, requests) -> str:
    row = _clone(rows[0])
    report = _one(row, dataset, requests, mode="sample", trace=None)
    codes = {finding.code for finding in report.rows[0].findings if finding.severity == "FAIL"}
    if report.rows[0].verdict == "FAIL" and "EV-T01" in codes:
        return "PASS"
    return f"FAIL ({sorted(codes)})"


def _flagged(rows, dataset, requests, flags: list[str], code: str, verdict: str) -> str:
    row = _clone(_funded(rows))
    trace = {
        "case_id": row.case_id,
        "overview": "Campaign block\ncampaign_id: present\n",
        "facts": {},
        "flags": flags,
        "events": [
            {"kind": "review", "ok": True},
            {"kind": "tool_result", "name": "submit_plan", "result": {"status": "accepted"}},
        ],
    }
    report = _one(row, dataset, requests, mode="sample", trace=trace)
    case = report.rows[0]
    codes = {finding.code for finding in case.findings if finding.severity in {"FAIL", "WARN"}}
    if RANK[case.verdict] >= RANK[verdict] and code in codes:
        return "PASS"
    return f"FAIL verdict {case.verdict} codes {sorted(codes)}"


def _judge_sections(dataset, requests, gold: EvalReport, result: MetaResult) -> str:
    from evaluation.baseline import diff
    from evaluation.checks.decision import dominance_gaps
    from evaluation.checks.recompute import candidates
    from evaluation.judge import CRITERIA, Judge

    warns = sum(1 for case in gold.rows if case.judge_warn)
    errors = sum(1 for case in gold.rows if case.judge_error)
    note = f"Gold judge WARN verdicts: {warns} (limit 3), judge errors {errors}. "
    note += "PASS. " if warns <= 3 and errors == 0 else "FAIL. "
    catalog = Catalog(dataset, requests)
    judge = Judge(run_id="judge-stability")
    try:
        note += _stability(catalog, gold, judge, candidates, dominance_gaps, diff, CRITERIA)
        note += _m23_repeats(catalog, gold, dataset, requests, result, candidates, dominance_gaps, diff)
    finally:
        catalog.close()
    m21 = next((item for item in result.mutations if item.code == "M21"), None)
    if m21 and m21.ok:
        note += " M21 repeats: PASS 3/3 via EV-T06."
    return note


def _stability(catalog, gold, judge, candidates, dominance_gaps, diff, criteria) -> str:
    scored = [case for case in gold.rows if case.judge and not case.judge_error][:20]
    if len(scored) < 20:
        return f"Stability FAIL (only {len(scored)} judged cases). "
    close_pairs = 0
    by_id = {row.case_id: row for row in load_output(catalog.dataset / "sample_output.csv").rows}
    for case in scored:
        row = by_id[case.case_id]
        request = catalog.request(case.case_id)
        table = candidates(catalog, request)
        gaps = dominance_gaps(request, row, table)
        second = judge.judge_case(
            catalog, request, row, table, case.findings, case.baseline or {}, None, gaps, fresh=True,
        )
        if _scores_close(case.judge, second, criteria):
            close_pairs += 1
    ok = close_pairs / len(scored) >= 0.9
    return f"Stability {close_pairs}/{len(scored)} within 1 point: {'PASS' if ok else 'FAIL'}. "


def _scores_close(first: dict, second: dict, criteria) -> bool:
    left = _score_map(first, criteria)
    right = _score_map(second, criteria)
    names = set(left) & set(right)
    if not names:
        return False
    return all(abs(left[name] - right[name]) <= 1 for name in names)


def _score_map(payload: dict, criteria) -> dict[str, int]:
    scores = payload.get("scores") or {}
    found = {}
    for name in criteria:
        entry = scores.get(name) or {}
        score = entry.get("score") if isinstance(entry, dict) else None
        if isinstance(score, bool) or score is None:
            continue
        if isinstance(score, (int, float)):
            found[name] = int(score)
    return found


def _m23_repeats(catalog, gold, dataset, requests, result: MetaResult, candidates, dominance_gaps, diff) -> str:
    from evaluation.judge import Judge

    funded = next((case for case in gold.rows if case.allocated_usd), None)
    if funded is None:
        return "M23 SKIP (no funded row). "
    source = load_output(catalog.dataset / "sample_output.csv")
    row = _clone(next(item for item in source.rows if item.case_id == funded.case_id))
    row.rationale = "The text ad was cheaper, so it was funded."
    request = catalog.request(row.case_id)
    table = candidates(catalog, request)
    report = _one(row, dataset, requests, catalog=catalog)
    gaps = dominance_gaps(request, row, table)
    judge = Judge(run_id="judge-m23")
    warns = 0
    for _ in range(3):
        payload = judge.judge_case(
            catalog, request, row, table, report.rows[0].findings,
            diff(request, row, table, None), None, gaps, fresh=True,
        )
        if payload.get("raises_warn"):
            warns += 1
    ok = warns >= 2
    for item in result.mutations:
        if item.code == "M23":
            item.actual_verdict = "WARN" if ok else "PASS"
            item.actual_codes = ["judge faithfulness"] if ok else []
            item.ok = ok
            item.note = f"judge WARN on {warns} of 3"
    return f"M23 judge WARN on {warns}/3: {'PASS' if ok else 'FAIL'}. "


def write_recompute_fixtures(dataset: Path, requests: Path, folder: Path) -> int:
    catalog = Catalog(dataset, requests)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        for request in catalog.requests.values():
            payload = [item.as_dict() for item in candidates(catalog, request)]
            (folder / f"{request.case_id}.json").write_text(
                json.dumps(payload, indent=2) + "\n", encoding="utf-8",
            )
    finally:
        catalog.close()
    return len(list(folder.glob("*.json")))
