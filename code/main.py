"""Command-line entry point for the campaign allocation agent.

Run from the repository root:

    uv run --project code python code/main.py --help
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from agent.config import ConfigError, load_settings

# Phase in implementation-plan.md where each command gets built.
PLANNED_IN = {
    "validate": "P2",
    "eval": "P7",
    "calibrate": "P7",
    "compare-models": "P8",
    "usage-report": "P7",
}


def _eval(args: argparse.Namespace) -> int:
    from evaluation.calibrate import run_calibrate
    from evaluation.main import run_eval
    from evaluation.meta_eval import run_meta
    from evaluation.runtime import dataset_dir, tie_tolerance, traces_dir

    dataset = dataset_dir()
    traces = traces_dir()
    if args.meta:
        destination = args.report or (Path(__file__).resolve().parent / "evaluation" / "meta_eval.md")
        requests = dataset / "sample_marketing_requests.csv"
        result = run_meta(dataset, requests, judge=args.judge, report_path=destination)
        print(
            f"{destination}: deterministic {'PASS' if result.deterministic_ok else 'FAIL'}; "
            f"gold FAIL {result.gold_fail}; {result.judge_note}"
        )
        return 0 if result.deterministic_ok else 1
    if args.mode == "sample" and args.out is None:
        report = Path(__file__).resolve().parent / "evaluation" / "sample_evaluation.md"
        run_calibrate(dataset, traces, split="all", sample_report=report)
        print(f"{report}: sample rows from traces")
        return 0
    return run_eval(
        args.out or Path("output.csv"),
        mode=args.mode,
        dataset=dataset,
        traces=traces,
        requests=None,
        report_path=args.report,
        judge=args.judge,
        tie_tolerance=tie_tolerance(),
        judge_run_id=args.judge_run,
    )


def _calibrate(args: argparse.Namespace) -> int:
    from evaluation.calibrate import run_calibrate
    from evaluation.runtime import dataset_dir, traces_dir

    folder = Path(__file__).resolve().parent / "evaluation"
    destination = args.out or (folder / "calibration.md")
    result = run_calibrate(
        dataset_dir(), traces_dir(), split=args.split,
        report_path=destination, sample_report=folder / "sample_evaluation.md",
    )
    print(
        f"{destination}: {result.compared} compared, {result.not_run} with no agent row, "
        f"pair F1 {result.pair_f1}"
    )
    return 0


def _usage_report(args: argparse.Namespace) -> int:
    import csv

    from evaluation.runtime import traces_dir
    from evaluation.usage import write_usage_report

    ledger = traces_dir() / "usage.jsonl"
    destination = args.out or (Path(__file__).resolve().parent / "evaluation" / "usage_report.md")
    count = None
    if args.requests is not None:
        with args.requests.open(encoding="utf-8", newline="") as handle:
            count = sum(1 for _row in csv.DictReader(handle))
    summary = write_usage_report(ledger, destination, run_id=args.run_id, request_count=count)
    print(f"{destination}: {summary['records']} calls, run {summary['run_id']}")
    return 0


def _not_built(args: argparse.Namespace) -> int:
    print(f"'{args.command}' is not built yet (implementation-plan {PLANNED_IN[args.command]}).",
          file=sys.stderr)
    return 2


def _validate(args: argparse.Namespace) -> int:
    from agent.data.store import DataStore
    from agent.validator import load_trace_facts, validate_file

    settings = load_settings()
    store = DataStore.from_settings(settings)
    facts = {} if args.no_trace_facts else load_trace_facts(args.traces or settings.paths.traces)
    report = validate_file(args.out, args.requests, store, facts)
    shown = [i for i in report.issues if i.level == "FAIL"] + [i for i in report.issues if i.level == "WARN"]
    for issue in shown[: args.max_issues]:
        print(issue)
    if len(shown) > args.max_issues:
        print(f"... {len(shown) - args.max_issues} more")
    counts = report.counts()
    verdict = "PASS" if report.ok else "FAIL"
    print(f"{verdict}: {report.rows} rows, {counts.get('FAIL', 0)} failures, {counts.get('WARN', 0)} warnings"
          f" (request facts from {len(facts)} traces)")
    return 0 if report.ok else 1


def _run(args: argparse.Namespace) -> int:
    """The agent over a request file. Cases already in the output are skipped unless --no-resume."""
    import asyncio

    from agent.data.store import DataStore
    from agent.llm.client import LLMError
    from agent.orchestrator import run

    settings = load_settings()
    store = DataStore.from_settings(settings)
    out = args.out or settings.paths.output
    try:
        replace = tuple(c.strip() for c in (args.replace or "").split(",") if c.strip())
        summary = asyncio.run(run(store, settings, args.requests, out, resume=not args.no_resume, limit=args.limit,
                                  progress=lambda line: print(line, flush=True),
                                  replace=replace, run_id=args.run_id))
    except (LLMError, ValueError) as exc:
        print(f"run failed: {exc}", file=sys.stderr)
        return 1
    print(f"run {summary.run_id}: {len(summary.written)} written, {len(summary.skipped)} already in {out}, "
          f"{len(summary.failed)} failed")
    for case_id, why in summary.failed.items():
        print(f"  failed {case_id}: {why}", file=sys.stderr)
    if summary.stopped:
        print(f"stopped early: {summary.stopped}", file=sys.stderr)
    print(f"manifest: {summary.manifest}")
    return 1 if summary.failed or summary.stopped else 0


def _run_one(args: argparse.Namespace) -> int:
    """One case: print the row as CSV and the validation result. The trace goes to paths.traces."""
    import asyncio
    import csv
    import io

    from agent.data.store import DataStore
    from agent.io.csv_writer import HEADER, row_to_cells, write_rows
    from agent.llm.client import LLM, LLMError
    from agent.orchestrator import case_cost, request_ids, run_case

    settings = load_settings()
    store = DataStore.from_settings(settings)
    if args.case not in request_ids(args.requests):
        print(f"{args.case} is not in {args.requests}", file=sys.stderr)
        return 2
    req = store.requests[args.case]
    try:
        llm = LLM(settings, run_id=f"one-{args.case}")
        outcome = asyncio.run(run_case(store, req, llm, settings))
    except LLMError as exc:
        print(f"run-one failed: {exc}", file=sys.stderr)
        return 1
    cells = row_to_cells(outcome.row)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerow([cells[k] for k in HEADER])
    print(buffer.getvalue(), end="")
    if args.out:
        write_rows(args.out, [outcome.row], append=True)
    tokens, usd = case_cost(llm, args.case)
    for issue in outcome.issues:
        print(issue, file=sys.stderr)
    print(f"{args.case}: {outcome.status}, {outcome.turns} turns, {tokens} tokens, ${usd:.4f}; "
          f"trace: {settings.paths.traces / (args.case + '.json')}", file=sys.stderr)
    return 0 if not any(i.startswith("FAIL") for i in outcome.issues) else 1


def _prewarm_media(args: argparse.Namespace) -> int:
    """General vision readings for the media of the campaigns in a request file (P6)."""
    import asyncio

    from agent.creative.inspector import Inspector, prewarm
    from agent.data.store import DataStore, id_key
    from agent.llm.client import LLM
    from agent.orchestrator import request_ids

    settings = load_settings()
    store = DataStore.from_settings(settings)
    campaigns = {store.requests[c].campaign_id for c in request_ids(args.requests) if c in store.requests}
    ads = sorted((a for a in store.creatives.values() if a.campaign_id in campaigns), key=lambda a: id_key(a.ad_id))
    llm = LLM(settings, run_id="prewarm-media")
    inspector = Inspector(llm, store, frames_dir=settings.paths.cache / "frames")
    read, remaining = asyncio.run(prewarm(inspector, ads, limit=args.limit))
    print(f"{read} readings ready, {inspector.calls} new vision calls, {remaining} left", file=sys.stderr)
    return 0 if remaining == 0 else 1


def _smoke(_args: argparse.Namespace) -> int:
    """One short live call, then the same call from the response cache."""
    import asyncio

    from agent.llm.client import LLM, LLMError

    settings = load_settings()
    try:
        llm = LLM(settings, run_id="smoke")
        first, second = asyncio.run(llm.smoke())
    except LLMError as exc:
        print(f"smoke failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(first.to_dict()))
    print(json.dumps(second.to_dict()))
    if not second.cache_hit:
        print("smoke failed: the second call was not a cache hit", file=sys.stderr)
        return 1
    tokens = first.input_tokens + first.output_tokens
    print(f"smoke ok: {tokens} tokens on the live call, second call is a cache hit")
    print(f"usage: {settings.paths.traces / 'usage.jsonl'}")
    return 0


def _show_config(args: argparse.Namespace) -> int:
    settings = load_settings()
    print(json.dumps(asdict(settings), indent=2, default=str))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Recommend campaign budget allocations with a Claude agent, then evaluate them.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    p = sub.add_parser("run", help="run the agent over a request file and write output.csv")
    p.add_argument("--requests", type=Path, required=True, help="marketing requests CSV")
    p.add_argument("--out", type=Path, help="output CSV (default: paths.output in settings)")
    p.add_argument("--limit", type=int, help="process at most this many cases")
    p.add_argument("--no-resume", action="store_true", help="start over instead of skipping written cases")
    p.add_argument("--replace", help="comma-separated case IDs to re-run; their rows are replaced in place")
    p.add_argument("--run-id", help="with --replace: continue this run (one ledger and manifest for the final output)")
    p.set_defaults(func=_run)

    p = sub.add_parser("run-one", help="run the agent on a single case and print the row")
    p.add_argument("--case", required=True, help="case_id to run")
    p.add_argument("--requests", type=Path, required=True, help="CSV that contains the case")
    p.add_argument("--out", type=Path, help="also append the row to this CSV")
    p.set_defaults(func=_run_one)

    p = sub.add_parser("validate", help="check an output CSV against the output contract")
    p.add_argument("--out", type=Path, required=True, help="output CSV to check")
    p.add_argument("--requests", type=Path, help="request CSV for case ID coverage")
    p.add_argument("--max-issues", type=int, default=50, help="print at most this many issues")
    p.add_argument("--traces", type=Path, help="trace folder for request facts (default: paths.traces)")
    p.add_argument("--no-trace-facts", action="store_true",
                   help="check without request facts (only the rules that need no extraction)")
    p.set_defaults(func=_validate)

    p = sub.add_parser("eval", help="evaluate an output CSV and write evaluation.md")
    p.add_argument("--out", type=Path, help="output CSV to evaluate")
    p.add_argument("--mode", choices=("scored", "sample", "gold"), default="scored")
    p.add_argument("--meta", action="store_true", help="run the evaluator self-tests (meta_eval.md)")
    p.add_argument("--judge", action="store_true", help="also run the LLM judge")
    p.add_argument("--judge-run", help="ledger run ID for the judge calls (default: judge); "
                   "give the agent run's ID to report both in one usage report")
    p.add_argument("--report", type=Path, help="markdown path (default depends on the mode)")
    p.set_defaults(func=_eval)

    p = sub.add_parser("calibrate", help="compare the agent's sample rows with the worked plans")
    p.add_argument("--split", choices=("tuning", "held_out", "all"), default="all")
    p.add_argument("--out", type=Path, help="calibration.md path")
    p.set_defaults(func=_calibrate)

    p = sub.add_parser("compare-models", help="quality against cost for other models or effort levels (billed)")
    p.add_argument("--split", choices=("tuning", "held_out", "all"), default="held_out")
    p.set_defaults(func=_not_built)

    p = sub.add_parser("usage-report", help="write evaluation/usage_report.md from the usage ledger")
    p.add_argument("--run", dest="run_id", help="run ID (default: the latest run)")
    p.add_argument("--requests", type=Path, help="request file; its row count is the per-request divisor")
    p.add_argument("--out", type=Path, help="usage_report.md path")
    p.set_defaults(func=_usage_report)

    p = sub.add_parser("prewarm-media", help="cache a general vision reading of every media file the requests use")
    p.add_argument("--requests", type=Path, required=True, help="marketing requests CSV")
    p.add_argument("--limit", type=int, default=None, help="at most this many readings")
    p.set_defaults(func=_prewarm_media)

    p = sub.add_parser("config", help="print the resolved settings (contains no secrets)")
    p.set_defaults(func=_show_config)

    p = sub.add_parser(
        "smoke",
        help="one short live model call, then the same call from the response cache (billed once)",
    )
    p.set_defaults(func=_smoke)

    return parser


def main(argv: list[str] | None = None) -> int:
    from agent.dotenv import load_dotenv

    load_dotenv()
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"settings error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
