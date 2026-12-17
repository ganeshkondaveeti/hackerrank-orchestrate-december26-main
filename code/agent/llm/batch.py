"""Message Batches for the single-shot roles.

``understand``, ``inspect_media`` and ``judge`` each send one request per
case. ``custom_id`` is ``{role}:{case_id}``. Requests already in the response
cache are not submitted. Results are cached, so a later ``parse`` of the same
inputs is a hit. Refusals and truncations are recorded and returned in
``failures``; they are not cached.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Sequence

from pydantic import BaseModel

from agent.llm.client import ImageInput, LLM, LLMError, PreparedCall, RefusalError, TruncatedError


@dataclass(frozen=True)
class BatchWork:
    case_id: str
    system: str
    messages: Sequence[dict[str, Any]]
    images: tuple[ImageInput, ...] = ()


@dataclass
class SubmittedBatch:
    role: str
    batch_id: str | None
    output_model: type[BaseModel]
    sent: int
    cached: int
    started: float
    _hits: dict[str, tuple[PreparedCall, str]] = field(repr=False)
    _pending: dict[str, tuple[PreparedCall, str]] = field(repr=False)
    collected: bool = False


@dataclass
class BatchResult:
    """``outputs`` is keyed by ``custom_id``. ``failures`` holds the rest."""

    outputs: dict[str, tuple[BaseModel, Any]]
    failures: dict[str, LLMError]


def custom_id(role: str, case_id: str) -> str:
    if not role or not case_id or ":" in role or ":" in case_id:
        raise ValueError(f"role and case_id must be non-empty and contain no ':'; got {role!r}, {case_id!r}")
    return f"{role}:{case_id}"


def _failure_text(result: Any) -> str:
    error = getattr(result, "error", None)
    inner = getattr(error, "error", None)
    message = getattr(inner, "message", None)
    kind = getattr(result, "type", "batch failure")
    if message:
        return f"{kind}: {message}"
    return str(kind)


class Batches:
    """Submit, poll and collect. ``run`` does all three."""

    def __init__(self, llm: LLM) -> None:
        self.llm = llm

    def _api(self) -> Any:
        return self.llm.client.beta.messages.batches

    def _prepare(self, role: str, output_model: type[BaseModel], item: BatchWork, *, max_tokens: int | None, campaign_index: int | None) -> PreparedCall:
        return self.llm.prepare(
            role, item.system, item.messages,
            output_model=output_model, images=item.images or None,
            max_tokens=max_tokens, campaign_index=campaign_index, case_id=item.case_id,
        )

    async def submit(
        self,
        role: str,
        output_model: type[BaseModel],
        items: Sequence[BatchWork],
        *,
        max_tokens: int | None = None,
        campaign_index: int | None = None,
    ) -> SubmittedBatch:
        hits: dict[str, tuple[PreparedCall, str]] = {}
        pending: dict[str, tuple[PreparedCall, str]] = {}
        requests: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in items:
            cid = custom_id(role, item.case_id)
            if cid in seen:
                raise ValueError(f"duplicate custom_id {cid}")
            seen.add(cid)
            prepared = self._prepare(role, output_model, item, max_tokens=max_tokens, campaign_index=campaign_index)
            if self.llm.peek(prepared, output_model):
                hits[cid] = (prepared, item.case_id)
                continue
            params = prepared.batch_params()
            params["fallbacks"] = self.llm.settings.llm.fallbacks
            requests.append({"custom_id": cid, "params": params})
            pending[cid] = (prepared, item.case_id)

        batch_id = None
        if requests:
            created = await self._api().create(
                requests=requests,
                betas=[self.llm.settings.llm.fallback_beta],
            )
            batch_id = created.id
        return SubmittedBatch(
            role=role, batch_id=batch_id, output_model=output_model,
            sent=len(requests), cached=len(hits), started=time.perf_counter(),
            _hits=hits, _pending=pending,
        )

    async def poll(self, batch_id: str) -> Any:
        return await self._api().retrieve(batch_id, betas=[self.llm.settings.llm.fallback_beta])

    async def wait(self, batch_id: str, *, interval_s: float = 5.0, sleep: Any = None) -> Any:
        """Poll until ``processing_status`` is ``ended``."""
        import asyncio

        pause = asyncio.sleep if sleep is None else sleep
        while True:
            batch = await self.poll(batch_id)
            if batch.processing_status == "ended":
                return batch
            await pause(interval_s)

    async def collect(self, submitted: SubmittedBatch) -> BatchResult:
        if submitted.collected:
            raise RuntimeError("this batch was already collected")
        submitted.collected = True
        outputs: dict[str, tuple[BaseModel, Any]] = {}
        failures: dict[str, LLMError] = {}

        for cid, (prepared, case_id) in submitted._hits.items():
            hit = self.llm._from_cache(prepared, submitted.output_model, submitted.role, case_id)
            if hit is None:
                failures[cid] = LLMError("cached batch item could not be read")
            else:
                outputs[cid] = hit

        if submitted.batch_id is not None:
            elapsed = int((time.perf_counter() - submitted.started) * 1000)
            decoder = await self._api().results(
                submitted.batch_id, betas=[self.llm.settings.llm.fallback_beta],
            )
            seen: set[str] = set()
            async for row in decoder:
                cid = row.custom_id
                seen.add(cid)
                pending = submitted._pending.get(cid)
                if pending is None:
                    failures[cid] = LLMError(f"unexpected custom_id {cid}")
                    continue
                prepared, case_id = pending
                result = row.result
                if result.type != "succeeded":
                    failures[cid] = LLMError(_failure_text(result))
                    continue
                try:
                    outputs[cid] = self.llm.accept_batch_message(
                        prepared, result.message, submitted.output_model,
                        submitted.role, case_id, latency_ms=elapsed,
                    )
                except (RefusalError, TruncatedError, LLMError) as exc:
                    failures[cid] = exc
            for cid in submitted._pending:
                if cid not in seen:
                    failures[cid] = LLMError("batch result missing")
        return BatchResult(outputs=outputs, failures=failures)

    async def run(
        self,
        role: str,
        output_model: type[BaseModel],
        items: Sequence[BatchWork],
        *,
        max_tokens: int | None = None,
        campaign_index: int | None = None,
        interval_s: float = 5.0,
        sleep: Any = None,
    ) -> BatchResult:
        if self.llm.settings.llm.provider != "anthropic":
            return await self._run_serial(
                role, output_model, items, max_tokens=max_tokens, campaign_index=campaign_index,
            )
        submitted = await self.submit(
            role, output_model, items,
            max_tokens=max_tokens, campaign_index=campaign_index,
        )
        if submitted.batch_id is not None:
            await self.wait(submitted.batch_id, interval_s=interval_s, sleep=sleep)
        return await self.collect(submitted)

    async def _run_serial(
        self,
        role: str,
        output_model: type[BaseModel],
        items: Sequence[BatchWork],
        *,
        max_tokens: int | None,
        campaign_index: int | None,
    ) -> BatchResult:
        """Free providers have no Message Batches quota. One paced parse per item."""
        outputs: dict[str, tuple[BaseModel, Any]] = {}
        failures: dict[str, LLMError] = {}
        seen: set[str] = set()
        for item in items:
            cid = custom_id(role, item.case_id)
            if cid in seen:
                raise ValueError(f"duplicate custom_id {cid}")
            seen.add(cid)
            try:
                parsed, record = await self.llm.parse(
                    role, item.system, item.messages, output_model,
                    images=item.images or None, case_id=item.case_id,
                    max_tokens=max_tokens, campaign_index=campaign_index,
                )
            except (RefusalError, TruncatedError, LLMError) as exc:
                failures[cid] = exc
            else:
                outputs[cid] = (parsed, record)
        return BatchResult(outputs=outputs, failures=failures)
