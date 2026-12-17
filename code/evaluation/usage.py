"""Token and cost report from ``usage.jsonl`` (evals.md section 13)."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.runtime import PriceTable, price_table


def load_records(path: Path, run_id: str | None = None) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if run_id is None or record.get("run_id") == run_id:
            rows.append(record)
    return rows


def latest_run_id(path: Path) -> str | None:
    records = load_records(path, None)
    for record in reversed(records):
        if record.get("run_id"):
            return record["run_id"]
    return None


def cost_usd(record: dict, pricing: PriceTable, *, cache_ttl: str = "5m") -> float:
    if record.get("cache_hit"):
        return 0.0
    price = pricing.models.get(record.get("model") or "")
    if price is None:
        return 0.0
    multiplier = pricing.cache_write_1h_multiplier if cache_ttl == "1h" else pricing.cache_write_5m_multiplier
    usd = (
        int(record.get("input_tokens") or 0) * price.input
        + int(record.get("cache_creation_input_tokens") or 0) * price.input * multiplier
        + int(record.get("cache_read_input_tokens") or 0) * price.cache_read
        + int(record.get("output_tokens") or 0) * price.output
    ) / 1_000_000
    if record.get("batch"):
        usd *= pricing.batch_discount
    return usd


def provider_of(model: str) -> str:
    name = model.lower()
    if name.startswith("claude"):
        return "Anthropic"
    if name.startswith("gemini"):
        return "Google"
    if name.startswith(("gpt-", "o1", "o3", "o4")):
        return "OpenAI"
    if "/" in model:
        return "Groq"
    return "Unknown"


def summarize(records: list[dict], *, request_count: int, pricing: PriceTable | None = None) -> dict:
    pricing = pricing or price_table()
    groups: dict[tuple[str, str, str], dict] = {}
    cache_hits = 0
    batch_calls = 0
    for record in records:
        if record.get("cache_hit"):
            cache_hits += 1
        if record.get("batch"):
            batch_calls += 1
        key = (provider_of(str(record.get("model") or "")), str(record.get("model") or ""), str(record.get("role") or ""))
        bucket = groups.setdefault(key, _blank())
        _add(bucket, record, pricing)
    agent = [item for key, item in groups.items() if key[2] != "judge"]
    judge = [item for key, item in groups.items() if key[2] == "judge"]
    return {
        "rows": [(key, bucket) for key, bucket in groups.items()],
        "agent": _combine(agent),
        "judge": _combine(judge),
        "total": _combine(list(groups.values())),
        "cache_hits": cache_hits,
        "batch_calls": batch_calls,
        "request_count": request_count,
        "pricing_checked_on": pricing.checked_on,
    }


def render(run_id: str, summary: dict, *, output_name: str, output_sha: str | None = None) -> str:
    count = summary["request_count"] or 1
    lines = [
        f"# Token Usage and Cost: {run_id}",
        "",
        f"Requests in run: {summary['request_count']} · Output: {output_name}"
        + (f" (sha256 {output_sha})" if output_sha else "")
        + f" · Prices checked: {summary['pricing_checked_on']}",
        "",
        "| Provider | Model | Role | Calls | Cache hits | Input | Cache write | Cache read | Output | Total tokens | Est. cost |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    agent_rows = [item for item in summary["rows"] if item[0][2] != "judge"]
    judge_rows = [item for item in summary["rows"] if item[0][2] == "judge"]
    for key, bucket in agent_rows:
        lines.append(_row(key, bucket))
    lines.append(_total_row("Subtotal (agent pipeline)", summary["agent"]))
    for key, bucket in judge_rows:
        lines.append(_row(key, bucket))
    lines.append(_total_row("Total", summary["total"]))
    lines.append("")
    total_tokens = summary["total"]["total_tokens"]
    total_cost = summary["total"]["cost"]
    lines.append(
        f"Per request (÷ {count}): average tokens {total_tokens / count:,.1f}, "
        f"average cost ${total_cost / count:,.4f}."
    )
    lines.append(
        f"Calls and tokens count billed calls only. Response-cache hits: {summary['cache_hits']} "
        f"(zero cost, listed separately; a hit replays a call already billed). "
        f"Batch calls: {summary['batch_calls']} (50% price)."
    )
    lines.append("")
    return "\n".join(lines)


def write_usage_report(
    ledger: Path,
    destination: Path,
    *,
    run_id: str | None = None,
    request_count: int | None = None,
    output_name: str = "output.csv",
    output_sha: str | None = None,
) -> dict:
    run_id = run_id or latest_run_id(ledger)
    if not run_id:
        raise FileNotFoundError(f"no usage records in {ledger}")
    records = load_records(ledger, run_id)
    cases = {record.get("case_id") for record in records if record.get("case_id")}
    count = request_count if request_count is not None else max(len(cases), 1)
    summary = summarize(records, request_count=count)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render(run_id, summary, output_name=output_name, output_sha=output_sha), encoding="utf-8", newline="\n")
    summary["run_id"] = run_id
    summary["records"] = len(records)
    return summary


def _blank() -> dict:
    return {"calls": 0, "hits": 0, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "cost": 0.0}


def _add(bucket: dict, record: dict, pricing: PriceTable) -> None:
    if record.get("cache_hit"):
        bucket["hits"] += 1  # no new tokens were used or billed
        return
    bucket["calls"] += 1
    bucket["input"] += int(record.get("input_tokens") or 0)
    bucket["cache_write"] += int(record.get("cache_creation_input_tokens") or 0)
    bucket["cache_read"] += int(record.get("cache_read_input_tokens") or 0)
    bucket["output"] += int(record.get("output_tokens") or 0)
    bucket["cost"] += cost_usd(record, pricing)


def _combine(buckets: list[dict]) -> dict:
    total = _blank()
    for bucket in buckets:
        for key in ("calls", "hits", "input", "cache_write", "cache_read", "output", "cost"):
            total[key] += bucket.get(key, 0)
    total["total_tokens"] = total["input"] + total["cache_write"] + total["cache_read"] + total["output"]
    return total


def _row(key: tuple[str, str, str], bucket: dict) -> str:
    tokens = bucket["input"] + bucket["cache_write"] + bucket["cache_read"] + bucket["output"]
    return (
        f"| {key[0]} | {key[1]} | {key[2]} | {bucket['calls']} | {bucket['hits']} | {bucket['input']} | "
        f"{bucket['cache_write']} | {bucket['cache_read']} | {bucket['output']} | {tokens} | ${bucket['cost']:.4f} |"
    )


def _total_row(label: str, bucket: dict) -> str:
    return (
        f"| **{label}** | | | {bucket['calls']} | {bucket['hits']} | {bucket['input']} | {bucket['cache_write']} | "
        f"{bucket['cache_read']} | {bucket['output']} | {bucket['total_tokens']} | ${bucket['cost']:.4f} |"
    )
