"""Evaluator independence, gold agreement, mutations, and the usage report."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from evaluation.catalog import Catalog
from evaluation.checks.recompute import candidates
from evaluation.main import evaluate
from evaluation.meta_eval import run_meta
from evaluation.numbers import close, r2
from evaluation.usage import cost_usd, render, summarize
from evaluation.runtime import price_table

CODE_DIR = Path(__file__).resolve().parent.parent
DATASET = CODE_DIR.parent / "dataset"
REQUESTS = DATASET / "sample_marketing_requests.csv"


def test_evaluation_does_not_import_agent() -> None:
    offenders = []
    for path in (CODE_DIR / "evaluation").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if name.split(".")[0] == "agent":
                    offenders.append(f"{path.name}:{node.lineno} imports {name}")
    assert not offenders, "\n".join(offenders)


def test_gold_metrics_match_recompute() -> None:
    from evaluation.rows import load_output

    gold = load_output(DATASET / "sample_output.csv")
    catalog = Catalog(DATASET, REQUESTS)
    mismatches = []
    try:
        for row in gold.rows:
            table = {item.pair: item for item in candidates(catalog, catalog.request(row.case_id))}
            for metric in row.metrics:
                pair = (metric["ad_variant_id"], metric["scope"]["scope_id"])
                cand = table.get(pair)
                primary = metric.get("primary") or {}
                secondary = metric.get("secondary") or {}
                if cand is None or primary.get("status") != cand.primary_status or secondary.get("status") != cand.secondary_status:
                    mismatches.append(pair)
                    continue
                if not close(primary.get("value"), r2(cand.primary_value)) or not close(secondary.get("value"), r2(cand.secondary_value)):
                    mismatches.append(pair)
                if secondary.get("meets_limit") != cand.meets_limit:
                    mismatches.append(pair)
    finally:
        catalog.close()
    assert not mismatches


def test_gold_mode_has_no_deterministic_fail() -> None:
    report = evaluate(DATASET / "sample_output.csv", REQUESTS, dataset=DATASET, mode="gold")
    assert report.counts.get("FAIL", 0) == 0


def test_recompute_fixtures_match() -> None:
    folder = CODE_DIR / "tests" / "fixtures" / "recompute"
    assert folder.is_dir(), "recompute fixtures were not generated"
    catalog = Catalog(DATASET, REQUESTS)
    try:
        for request in catalog.requests.values():
            payload = [item.as_dict() for item in candidates(catalog, request)]
            saved = json.loads((folder / f"{request.case_id}.json").read_text(encoding="utf-8"))
            assert saved == payload
    finally:
        catalog.close()


def test_meta_deterministic_suite() -> None:
    result = run_meta(DATASET, REQUESTS)
    assert result.gold_fail == 0
    assert result.deterministic_ok, render_failures(result)


def test_usage_report_counts_cache_hits_and_the_judge() -> None:
    pricing = price_table()
    records = [
        {"role": "agent", "model": "gemini-3.1-flash-lite", "run_id": "r", "case_id": "a",
         "input_tokens": 1000, "output_tokens": 100, "cache_hit": False},
        {"role": "agent", "model": "gemini-3.1-flash-lite", "run_id": "r", "case_id": "a",
         "input_tokens": 1000, "output_tokens": 100, "cache_hit": True},
        {"role": "judge", "model": "gemini-3.1-flash-lite", "run_id": "r", "case_id": "a",
         "input_tokens": 500, "output_tokens": 50, "cache_hit": False},
    ]
    summary = summarize(records, request_count=1, pricing=pricing)
    live = [record for record in records if not record["cache_hit"]]
    expected = sum(cost_usd(record, pricing) for record in live)
    assert cost_usd(records[1], pricing) == 0
    assert summary["cache_hits"] == 1
    assert abs(summary["total"]["cost"] - expected) < 1e-9
    assert summary["judge"]["calls"] == 1
    assert summary["total"]["calls"] == summary["agent"]["calls"] + summary["judge"]["calls"]
    assert summary["agent"]["calls"] == 1 and summary["agent"]["hits"] == 1  # a hit is not a billed call
    assert summary["agent"]["total_tokens"] == 1100  # nor new tokens
    text = render("r", summary, output_name="output.csv")
    assert "| judge |" in text
    assert "zero cost, listed separately" in text
    assert "**Total**" in text


def render_failures(result) -> str:
    lines = [result.seeded_snapshot, result.seeded_limit, result.no_trace, result.fallback, result.safety_net]
    for item in result.mutations:
        if not item.ok and item.code != "M23":
            lines.append(f"{item.code} {item.actual_verdict} {item.actual_codes} {item.note}")
    return "\n".join(lines)


def _r10(case_id: str, rationale: str) -> list[str]:
    """EV-R10 messages for a gold row whose rationale is replaced (gold mode: no trace)."""
    from dataclasses import replace

    from evaluation.main import evaluate_rows
    from evaluation.rows import load_output

    row = next(r for r in load_output(DATASET / "sample_output.csv").rows if r.case_id == case_id)
    report = evaluate_rows([replace(row, rationale=rationale)], REQUESTS, dataset=DATASET, mode="gold", cover=False)
    return [f.message for f in report.rows[0].findings if f.code == "EV-R10"]


def test_ev_r10_accepts_recomputed_test_figures() -> None:
    # case_637: $120 rollout of $150, two arms at the $25 minimum. $30 available, $15 per arm,
    # $10 per arm and $20 in total short, $50 for the test. Phrasing taken from an agent row.
    text = ("Book $120 to ad_139, its signed cap. Leave $30 unallocated: the test affords $15 per arm, "
            "$10 per arm and $20 total short of the minimum, against $50 for both arms.")
    assert _r10("case_637", text) == []
    # case_636: $90 rollout of $150; the $50 test leaves $10 above it.
    assert _r10("case_636", "Book $90 to ad_139. The $50 test fits the $60 left, with $10 to spare.") == []


def test_ev_r10_still_flags_an_invented_test_figure() -> None:
    messages = _r10("case_637", "Book $120 to ad_139. The test affords $17 per arm.")
    assert messages and "17" in messages[0]


def test_test_figures_need_a_stated_price() -> None:
    from evaluation.checks.reasoning import test_figures
    from evaluation.rows import load_output

    catalog = Catalog(DATASET, REQUESTS)
    try:
        row = next(r for r in load_output(DATASET / "sample_output.csv").rows if r.case_id == "case_01")
        assert test_figures(catalog.request("case_01"), row, None) == []  # no test price in the question
    finally:
        catalog.close()


def test_ev_r10_accepts_funnel_rates_and_one_outcome_net_value() -> None:
    # Held-out case_20: 20 of 37 starts became qualifying orders (54.05%), from the outcome reports.
    text = "Fund ad_87 in Hyderabad and Pune: 20 of 37 starts (54.05%) became qualifying orders."
    assert _r10("case_20", text) == []
    assert _r10("case_20", "Fund ad_87: 53.17% of starts became orders.")  # invented rate still flagged
    # Held-out case_27: net contributions $620 and $536; one reversed order ($42) gives $578 and $494.
    text = ("Historical net contributions are $620 and $536; reversing one credited order reduces "
            "each by $42, to $578 and $494 respectively.")
    assert _r10("case_27", text) == []
    assert _r10("case_27", "Reversing one order leaves $571.")  # not a one-outcome change


def test_provider_of_names_openai_models() -> None:
    from evaluation.usage import provider_of

    assert provider_of("gpt-6.1-terra") == "OpenAI"
    assert provider_of("claude-opus-5-5") == "Anthropic"
    assert provider_of("something-else") == "Unknown"
