"""Per-call usage ledger and per-case trace.

Every model response appends one ``CallRecord`` to ``traces/usage.jsonl``.
A cache hit is a real line in that file: the token counts are the ones from
the cached response, ``cache_hit`` is true, and :func:`cost_usd` is 0.
The judge and the batch discount are applied later, when the usage report
is built, so this module only records what the call did.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

from agent.config import Pricing


@dataclass(frozen=True)
class CallRecord:
    """One model call, billed or served from the response cache."""

    role: str
    model: str
    case_id: str | None
    input_tokens: int
    output_tokens: int
    cache_creation_input_tokens: int
    cache_read_input_tokens: int
    batch: bool
    cache_hit: bool
    latency_ms: int
    stop_reason: str | None
    prompt_hash: str
    run_id: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def cost_usd(record: CallRecord, pricing: Pricing, *, cache_ttl: str) -> float:
    """Estimated USD for one record.

    ``input_tokens`` is the uncached input. Cache writes are priced at the
    input rate times the TTL multiplier, and cache reads at ``cache_read``.
    A response-cache hit costs nothing. A batch call takes the batch discount.
    """
    if record.cache_hit:
        return 0.0
    if cache_ttl == "1h":
        write_multiplier = pricing.cache_write_1h_multiplier
    elif cache_ttl == "5m":
        write_multiplier = pricing.cache_write_5m_multiplier
    else:
        raise ValueError(f"cache_ttl must be '5m' or '1h', got {cache_ttl!r}")
    price = pricing.price(record.model)
    usd = (
        record.input_tokens * price.input
        + record.cache_creation_input_tokens * price.input * write_multiplier
        + record.cache_read_input_tokens * price.cache_read
        + record.output_tokens * price.output
    ) / 1_000_000
    if record.batch:
        usd *= pricing.batch_discount
    return usd


class UsageLedger:
    """Append-only JSONL. One record per line, UTF-8, LF."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def append(self, record: CallRecord) -> None:
        line = json.dumps(record.to_dict(), ensure_ascii=False, separators=(",", ":"))
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(line + "\n")

    def read(self) -> list[CallRecord]:
        if not self.path.is_file():
            return []
        records = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line:
                records.append(CallRecord(**json.loads(line)))
        return records


def _safe_case_id(case_id: str) -> str:
    if not case_id or case_id in (".", "..") or "/" in case_id or "\\" in case_id:
        raise ValueError(f"invalid case_id {case_id!r}")
    return case_id


@dataclass
class CaseTrace:
    """Everything one case did (architecture §15): the request and facts, the seeded overview,
    every LLM call, every agent turn with its tool calls and results, each plan review, any
    safety-net cut, and the final row."""

    case_id: str
    run_id: str | None = None
    calls: list[CallRecord] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    request: dict[str, object] | None = None
    facts: dict[str, object] | None = None
    overview: str | None = None
    events: list[dict[str, object]] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    final_row: dict[str, object] | None = None

    def add_call(self, record: CallRecord) -> None:
        self.calls.append(record)

    def add_note(self, note: str) -> None:
        self.notes.append(note)

    def add_event(self, kind: str, **data: object) -> None:
        """One agent turn, tool call, plan review or cut, in order."""
        self.events.append({"kind": kind, **data})

    def flag(self, flag: str) -> None:
        if flag not in self.flags:
            self.flags.append(flag)

    def to_dict(self) -> dict[str, object]:
        out: dict[str, object] = {
            "case_id": self.case_id,
            "run_id": self.run_id,
            "calls": [call.to_dict() for call in self.calls],
            "notes": list(self.notes),
        }
        for key in ("request", "facts", "overview"):
            if getattr(self, key) is not None:
                out[key] = getattr(self, key)
        if self.events:
            out["events"] = list(self.events)
        if self.flags:
            out["flags"] = list(self.flags)
        if self.final_row is not None:
            out["final_row"] = self.final_row
        return out

    def write(self, directory: Path) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{_safe_case_id(self.case_id)}.json"
        payload = json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(payload, encoding="utf-8", newline="\n")
        temporary.replace(path)
        return path
