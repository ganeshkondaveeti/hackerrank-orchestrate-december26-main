"""Per-case flow and the run driver (architecture §6, §11.3, §15; implementation-plan P5).

``run_case``: understand the request (§6A), seed the evidence (§6B), run the agent loop
(§6C), reconcile (§6D) and assemble the ``OutputRow`` (§6E). The first user turn is the
campaign block (brief, every campaign ad, peer ads), identical for every case of the
campaign so it caches; the case block follows with one compact line per delivery.

``run``: cases sorted by campaign, an asyncio semaphore, incremental CSV writing that skips
cases already in the output file, and a run manifest under ``traces/runs/``.
"""

from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import time
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from agent import calc
from agent.agent_loop import run_loop
from agent.config import CODE_DIR, Settings
from agent.context import CaseContext
from agent.creative.inspector import Inspector
from agent.evidence import complete_evidence
from agent.data.asof import AsOfView
from agent.data.store import DataStore, id_key
from agent.io.csv_writer import HEADER, replace_rows, row_to_cells, write_rows
from agent.io.trace import cost_usd
from agent.llm.client import LLM, CredentialsMissing, LLMCallError, LLMError
from agent.llm.prompts import load_prompt, prompt_manifest
from agent.tools.ab_tools import AbReader
from agent.models import DecisionMetric, EvidenceRef, OutputRow, Plan, Request, RequestFacts
from agent.understand import understand
from agent.validator import validate_cells

CaseStatus = Literal["accepted", "cut", "no_plan", "safe_row"]


# --- seeded evidence -----------------------------------------------------------------------


def _v(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def campaign_block(view: AsOfView) -> str:
    """Brief, every campaign ad and the peer ads. Same text for every case of the campaign."""
    brief = view.brief()
    req = view.request
    lines = [
        "# Campaign block",
        f"campaign_id: {brief.campaign_id}",
        f"brand: {brief.brand}",
        f"headline: {brief.headline}",
        f"about: {brief.about}",
        f"primary metric: {brief.primary_metric_text}",
        f"qualifying outcome: {brief.qualifying_outcome}",
        f"total budget usd: {_v(brief.total_budget_usd)} | testing allowance usd: {_v(brief.testing_allowance_usd)}",
        f"decision deadline: {brief.decision_deadline_text}",
        "",
        "## Campaign ads (ad_id | media | cta | copy)",
    ]
    ads = sorted((a for a in view.store.creatives.values()
                  if a.campaign_id == req.campaign_id and a.ad_source == "campaign"),
                 key=lambda a: id_key(a.ad_id))
    for ad in ads:
        view.creative(ad.ad_id)  # records the ID as returned to the agent
        lines.append(f"- {ad.ad_id} | {ad.media_type.value} | {_v(ad.cta)} | {_v(ad.ad_copy)}")
    lines.append("")
    lines.append("## Peer ads, benchmarks only, never funded (ad_id | brand | media | cta | copy)")
    peers = view.peer_ads()
    for ad in peers:
        lines.append(f"- {ad.ad_id} | {ad.brand} | {ad.media_type.value} | {_v(ad.cta)} | {_v(ad.ad_copy)}")
    if not peers:
        lines.append("- none")
    return "\n".join(lines)


def case_block(ctx: CaseContext) -> str:
    """Request columns, checked facts, scopes, one line per delivery, and the IDs of limits,
    A/B tests and video segments that touch the case."""
    view, req = ctx.view, ctx.request
    lines = [
        "# Case block",
        f"case_id: {req.case_id} | as_of: {req.as_of} | decision_deadline: {req.decision_deadline}",
        f"budget_usd: {_v(req.budget_usd)} | objective: {req.objective} | success_event: {req.success_event}",
        f"outcome_value_usd: {_v(req.outcome_value_usd)} | incentive_cost_usd: {_v(req.incentive_cost_usd)}",
        f"secondary: {req.secondary_metric} {req.secondary_operator} {_v(req.secondary_limit_pct)} percent",
        f"question: {req.question}",
        "",
        "## Request facts (checked against the case)",
        ctx.facts.model_dump_json(exclude_defaults=True) or "{}",
        "",
        "## Client scopes (scope_id | eligible | scope cap usd | country | region | audience | platform | "
        "channel | device | os | language | age band)",
    ]
    for s in view.scopes():
        dims = " | ".join(_v(getattr(s, k)) for k in (
            "country", "region", "audience", "platform", "channel", "device", "os", "language", "age_band"))
        lines.append(f"- {s.scope_id} | {'yes' if s.eligible else 'no'} | {_v(s.max_spend_usd)} | {dims}")
    lines.append("")
    lines.append("## Deliveries (delivery_id | ad | scope | date | spend usd | impressions | clicks | "
                 f"{req.success_event}: status count report | {req.secondary_metric}: status numerator/denominator report)")
    deliveries = view.deliveries()
    for d in deliveries:
        o = view.outcome(d.delivery_id, req.success_event)
        s2 = view.secondary(d.delivery_id, req.secondary_metric)
        lines.append(
            f"- {d.delivery_id} | {d.ad_id} | {d.scope_id} | {d.delivery_date} | {_v(d.spend_usd)} | "
            f"{d.impressions} | {d.clicks} | {o.status.value} {_v(o.count)} {_v(o.report_id)} | "
            f"{s2.status.value} {_v(s2.numerator)}/{_v(s2.denominator)} {_v(s2.report_id)}")
    if not deliveries:
        lines.append("- none visible")
    lines.append("")
    lines.append("## Ad limits (limit_id | ad | scope | state | max spend usd | remaining capacity | effective | reason)")
    limits = view.limit_states()
    for lim, state in limits:
        lines.append(f"- {lim.limit_id} | {lim.ad_id} | {lim.scope_id} | {state.value} | {_v(lim.max_spend_usd)} | "
                     f"{_v(lim.remaining_capacity)} | {lim.effective_on} | {lim.reason}")
    if not limits:
        lines.append("- none")
    lines.append("")
    lines.append("## A/B tests touching this case (comparison_id: arm_id -> delivery_id; changed; held fixed)")
    arms = view.ab_arms()
    by_comp: dict[str, list] = {}
    for arm in arms:
        by_comp.setdefault(arm.comparison_id, []).append(arm)
    for comp_id, comp_arms in by_comp.items():
        pairs = ", ".join(f"{a.arm_id} -> {a.delivery_id}" for a in comp_arms)
        first = comp_arms[0]
        lines.append(f"- {comp_id}: {pairs}; changed: {first.changed_element}; held fixed: {first.held_fixed}")
    if not by_comp:
        lines.append("- none")
    segs = [(d.delivery_id, len(view.segments(d.delivery_id))) for d in deliveries]
    segs = [(did, n) for did, n in segs if n]
    lines.append("")
    lines.append("## Video segment reports available (delivery_id: rows)")
    lines.append("- " + ", ".join(f"{did}: {n}" for did, n in segs) if segs else "- none")
    return "\n".join(lines)


# --- one case ------------------------------------------------------------------------------


@dataclass
class CaseOutcome:
    case_id: str
    status: CaseStatus
    row: OutputRow
    turns: int = 0
    issues: list[str] = field(default_factory=list)


def _safe_plan(ctx: CaseContext, why: str) -> Plan:
    """No allocations; decision metrics for every delivered eligible pair, straight from the
    calculator, so the row still reports what was measured."""
    view, req = ctx.view, ctx.request
    with view.unrecorded():
        pairs = sorted({(d.ad_id, d.scope_id) for d in view.deliveries()
                        if view.store.scopes[d.scope_id].eligible},
                       key=lambda p: (id_key(p[1]), id_key(p[0])))
        metrics = [DecisionMetric.model_validate(calc.pair_metrics(view, ctx.facts, s, a).decision_entry())
                   for a, s in pairs]
    return Plan(
        decision_metrics=metrics,
        evidence_refs=[EvidenceRef(source_id=req.case_id, detail="budget and secondary limit from the request")],
        rationale=f"No plan was accepted ({why}), so the full budget is left unallocated. "
                  "Rerun the case to produce a reviewed plan.")


def _row(plan: Plan, req: Request) -> OutputRow:
    if not plan.rationale.strip():
        plan = plan.model_copy(update={"rationale": "Allocations follow the calculator results and the hard limits."})
    return plan.to_output_row(req.case_id, req.budget_usd)


@dataclass
class Readers:
    """The run's model-backed readers, shared by every case so their caches are shared."""

    inspector: Inspector
    ab_reader: AbReader

    @classmethod
    def build(cls, store: DataStore, llm: LLM | None, settings: Settings) -> Readers:
        return cls(Inspector(llm, store, frames_dir=settings.paths.cache / "frames",
                             max_fresh_per_case=settings.agent.max_media_inspections),
                   AbReader(llm))


async def run_case(store: DataStore, req: Request, llm: LLM, settings: Settings,
                   *, facts: RequestFacts | None = None, readers: Readers | None = None) -> CaseOutcome:
    """One case end to end. LLM transport errors propagate; a refusal or an unusable reply
    becomes a safe row with the reason in the trace."""
    trace = llm.case_trace(req.case_id)
    trace.request = req.model_dump(mode="json")
    if facts is None:
        try:
            facts = await understand(req, store.briefs[req.campaign_id], AsOfView(store, req), llm=llm)
        except (CredentialsMissing, LLMCallError):
            raise
        except LLMError as exc:
            facts = RequestFacts()
            trace.add_note(f"understand failed ({type(exc).__name__}: {exc}); continuing with empty request facts")
            trace.flag("no_request_facts")
    trace.facts = facts.model_dump(mode="json")
    readers = readers or Readers.build(store, llm, settings)
    ctx = CaseContext.build(store, req, facts, inspector=readers.inspector, ab_reader=readers.ab_reader)
    campaign, case = campaign_block(ctx.view), case_block(ctx)
    trace.overview = campaign + "\n\n" + case
    messages = [{"role": "user", "content": [{"type": "text", "text": campaign}]},
                {"role": "user", "content": [{"type": "text", "text": case}]}]
    turns, status = 0, "safe_row"
    try:
        result = await run_loop(llm, ctx, system=load_prompt("agent_system.md"), messages=messages, trace=trace,
                                max_turns=settings.agent.max_turns, correction_rounds=settings.agent.correction_rounds)
        turns = result.turns
        if result.plan is not None:
            plan, status = result.plan, result.status
        else:
            plan = _safe_plan(ctx, "the agent did not submit a plan")
            trace.flag("safe_row")
    except (CredentialsMissing, LLMCallError):
        trace.write(llm.traces_dir)
        raise
    except LLMError as exc:
        plan = _safe_plan(ctx, f"model reply unusable: {type(exc).__name__}")
        trace.add_note(f"safe row: {type(exc).__name__}: {exc}")
        trace.flag("safe_row")
    plan, cited = complete_evidence(plan, ctx)
    if cited:
        trace.add_event("evidence_completed", added=cited)
    row = _row(plan, req)
    cells = row_to_cells(row)
    found = validate_cells(cells, store, facts)
    issues = [str(i) for i in found]
    if any(i.level == "FAIL" for i in found):
        trace.flag("validation_failed")
    trace.add_event("final", status=status, turns=turns, validation=issues)
    trace.final_row = cells
    trace.write(llm.traces_dir)
    return CaseOutcome(req.case_id, status, row, turns, issues)  # type: ignore[arg-type]


# --- the run -------------------------------------------------------------------------------


@dataclass
class RunSummary:
    run_id: str
    written: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    statuses: dict[str, str] = field(default_factory=dict)
    stopped: str | None = None
    manifest: Path | None = None


def request_ids(path: Path) -> list[str]:
    with Path(path).open(encoding="utf-8", newline="") as fh:
        return [row["case_id"] for row in csv.DictReader(fh)]


def written_ids(path: Path) -> set[str]:
    if not path.is_file() or path.stat().st_size == 0:
        return set()
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if header != list(HEADER):
            raise ValueError(f"{path} does not start with the output header; pass --no-resume to replace it")
        return {row[0] for row in reader if row}


def code_hash() -> str:
    digest = hashlib.sha256()
    files = sorted([*(CODE_DIR / "agent").rglob("*.py"), *(CODE_DIR / "agent").rglob("*.md"), CODE_DIR / "main.py"])
    for path in files:
        digest.update(str(path.relative_to(CODE_DIR)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def case_cost(llm: LLM, case_id: str) -> tuple[int, float]:
    trace = llm.case_trace(case_id)
    tokens = sum(c.input_tokens + c.output_tokens + c.cache_read_input_tokens + c.cache_creation_input_tokens
                 for c in trace.calls)
    usd = sum(cost_usd(c, llm.settings.pricing, cache_ttl=llm.settings.llm.cache_ttl) for c in trace.calls)
    return tokens, usd


async def run(store: DataStore, settings: Settings, requests_csv: Path, out: Path, *,
              llm: LLM | None = None, resume: bool = True, limit: int | None = None,
              progress=print, replace: Sequence[str] = (), run_id: str | None = None) -> RunSummary:
    """Run the agent over a request file. With ``replace``, re-run only those cases and put the
    new rows in place of the old ones in ``out``; with ``run_id`` as well, continue that run: its
    ledger then holds every call behind the final output, the superseded traces move to
    ``traces/superseded/<run_id>/`` and its manifest records the pass and the new output hash."""
    if run_id is not None and not replace:
        raise ValueError("run_id continues an earlier run and is only for replacing cases")
    manifest_path = settings.paths.traces / "runs" / f"{run_id}.json" if run_id else None
    if manifest_path is not None and not manifest_path.is_file():
        raise ValueError(f"no manifest for run {run_id} at {manifest_path}")
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    llm = llm or LLM(settings, run_id=run_id)
    summary = RunSummary(run_id=run_id)
    readers = Readers.build(store, llm, settings)
    out = Path(out)
    if not resume and out.exists():
        out.unlink()
    done = written_ids(out)
    ids = request_ids(requests_csv)
    unknown = [c for c in ids if c not in store.requests]
    if unknown:
        raise ValueError(f"{len(unknown)} case IDs in {requests_csv} are not in the dataset, e.g. {unknown[:3]}")
    if replace:
        absent = sorted(set(replace) - (set(ids) & done))
        if absent:
            raise ValueError(f"cases to replace must be in {requests_csv} and in {out}: {absent}")
        if manifest_path is not None:
            _archive_traces(settings.paths.traces, run_id, replace)
        ids = [c for c in ids if c in set(replace)]
        done = set()
    replaced: list[OutputRow] = []
    output_before = _sha256(out) if replace else None
    todo = [store.requests[c] for c in ids if c not in done]
    summary.skipped = [c for c in ids if c in done]
    todo.sort(key=lambda r: (id_key(r.campaign_id), id_key(r.case_id)))
    if limit is not None:
        todo = todo[:limit]

    started = datetime.now(timezone.utc).isoformat()
    sem = asyncio.Semaphore(settings.run.concurrency)
    write_lock = asyncio.Lock()
    stop = asyncio.Event()
    costs: list[float] = []

    async def one(req: Request) -> None:
        async with sem:
            if stop.is_set():
                return
            began = time.perf_counter()
            try:
                outcome = await run_case(store, req, llm, settings, readers=readers)
            except CredentialsMissing as exc:
                summary.failed[req.case_id] = str(exc)
                summary.stopped = f"credentials: {exc}"
                stop.set()
                return
            except LLMCallError as exc:
                summary.failed[req.case_id] = f"{exc.kind}: {exc}"
                if exc.kind == "rate_limit":
                    summary.stopped = f"rate limit: {exc}"
                    stop.set()
                return
            async with write_lock:
                if replace:
                    replaced.append(outcome.row)  # put in place after the pass; a failed case keeps its row
                else:
                    write_rows(out, [outcome.row], append=True)
            summary.written.append(req.case_id)
            summary.statuses[req.case_id] = outcome.status
            tokens, usd = case_cost(llm, req.case_id)
            costs.append(usd)
            progress(f"{req.case_id}: {outcome.status}, {outcome.turns} turns, {tokens} tokens, "
                     f"${usd:.4f}, {time.perf_counter() - began:.0f}s")
            guard = settings.run
            if (guard.estimate_per_case_usd > 0 and len(costs) >= guard.cost_guard_cases
                    and sum(costs) / len(costs) > guard.estimate_per_case_usd * guard.cost_guard_multiplier):
                summary.stopped = (f"cost guard: average ${sum(costs) / len(costs):.3f} per case is above "
                                   f"{guard.cost_guard_multiplier} x ${guard.estimate_per_case_usd}")
                stop.set()

    await asyncio.gather(*(one(r) for r in todo))
    if replace:
        replace_rows(out, replaced)
    if manifest_path is not None:
        summary.manifest = _add_pass(manifest_path, summary, out, started, output_before)
    else:
        summary.manifest = _write_manifest(settings, summary, requests_csv, out, started)
    return summary


def _archive_traces(traces: Path, run_id: str, case_ids: Sequence[str]) -> None:
    """Move the traces a re-run will supersede, so the run's ledger still matches its traces."""
    folder = traces / "superseded" / run_id
    folder.mkdir(parents=True, exist_ok=True)
    for case_id in case_ids:
        source = traces / f"{case_id}.json"
        if source.is_file():
            target = folder / f"{case_id}.json"
            n = 1
            while target.exists():
                target = folder / f"{case_id}.{n}.json"
                n += 1
            source.replace(target)


def _add_pass(path: Path, summary: RunSummary, out: Path, started: str, output_before: str | None) -> Path:
    """Record a replacement pass in the run's manifest; the output hash becomes the new file's."""
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.setdefault("passes", []).append({
        "kind": "replace",
        "started": started,
        "finished": datetime.now(timezone.utc).isoformat(),
        "code_sha256": code_hash(),
        "prompts": prompt_manifest(),
        "cases": sorted(summary.written),
        "failed": summary.failed,
        "statuses": summary.statuses,
        "stopped": summary.stopped,
        "output_sha256_before": output_before,
        "output_sha256": _sha256(out),
    })
    manifest["output_sha256"] = _sha256(out)
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path


def _write_manifest(settings: Settings, summary: RunSummary, requests_csv: Path, out: Path, started: str) -> Path:
    roles = {name: {"model": r.model, "effort": r.effort, "max_tokens": r.max_tokens,
                    "case_models": [list(p) for p in r.case_models]} for name, r in settings.roles.items()}
    manifest = {
        "run_id": summary.run_id,
        "started": started,
        "finished": datetime.now(timezone.utc).isoformat(),
        "code_sha256": code_hash(),
        "prompts": prompt_manifest(),
        "provider": settings.llm.provider,
        "roles": roles,
        "settings": json.loads(json.dumps(asdict(settings), default=str)),
        "pricing_checked_on": settings.pricing.checked_on,
        "requests": str(requests_csv),
        "output": str(out),
        "output_sha256": _sha256(out),
        "written": summary.written,
        "skipped": len(summary.skipped),
        "failed": summary.failed,
        "statuses": summary.statuses,
        "stopped": summary.stopped,
    }
    path = settings.paths.traces / "runs" / f"{summary.run_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path
