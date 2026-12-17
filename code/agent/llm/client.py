"""The one wrapper every model call goes through.

Calls use the beta Messages API. Server-side refusal fallback
(``fallbacks`` plus the ``server-side-fallback-2026-07-01`` beta) exists
only there. ``parse`` is ``beta.messages.parse``. ``step`` streams and
reads the finished message with ``get_final_message``, because agent turns
are long. The SDK's own retries cover rate limits and dropped connections.

Nothing here sends ``temperature``, ``top_p`` or ``top_k``. Tool choice is
always ``auto``: Opus rejects a forced tool (EC-AGENT-09).
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence, TypeVar

from anthropic import (
    APIConnectionError,
    APIStatusError,
    AsyncAnthropic,
    AuthenticationError,
    CredentialsError,
    RateLimitError,
)
from anthropic.lib._parse._transform import to_json_output_format
from anthropic.lib.credentials import CredentialsFile, default_credentials
from anthropic.types.beta.beta_message import BetaMessage
from pydantic import BaseModel, ValidationError

from agent.config import Settings
from agent.dotenv import load_dotenv
from agent.io.trace import CallRecord, CaseTrace, UsageLedger, _safe_case_id
from agent.llm.cache import ResponseCache, cache_key
from agent.llm.limits import limit_for
from agent.llm.pace import LimitExceeded, Pace
from agent.llm.remote import RemoteError, complete_http

ModelT = TypeVar("ModelT", bound=BaseModel)

# One retry may double the cap, and then it stops. 64k is the ceiling.
MAX_OUTPUT_TOKENS = 64_000
THINKING = {"type": "adaptive"}
TOOL_CHOICE_AUTO = {"type": "auto"}

MediaType = Literal["image/jpeg", "image/png", "image/gif", "image/webp"]


class LLMError(Exception):
    """A model call failed, or its output cannot be used."""


class CredentialsMissing(LLMError):
    """No usable credentials, or the server rejected them (EC-RUN-01)."""


class RefusalError(LLMError):
    """``stop_reason`` is refusal after the server-side fallback (EC-AGENT-08).

    The orchestrator turns this into a safe row. The record is the refused
    call. ``detail`` is the category and explanation only: the fallback
    credit token is never copied out of the response.
    """

    def __init__(self, record: CallRecord, detail: str) -> None:
        self.record = record
        self.detail = detail
        super().__init__(detail)


class TruncatedError(LLMError):
    """``stop_reason`` stayed ``max_tokens`` after one higher-cap retry (EC-AGENT-07).

    The agent loop treats this the same way it treats running out of turns.
    """

    def __init__(self, record: CallRecord) -> None:
        self.record = record
        super().__init__("stop_reason max_tokens after one retry")


class LLMCallError(LLMError):
    """The SDK gave up. ``kind`` is ``rate_limit``, ``status`` or ``connection``."""

    def __init__(self, kind: str, message: str) -> None:
        self.kind = kind
        super().__init__(message)


@dataclass(frozen=True)
class ImageInput:
    data: bytes
    media_type: MediaType = "image/png"


@dataclass(frozen=True)
class PreparedCall:
    """One request, after images are attached and cache breakpoints are placed."""

    prompt_hash: str
    model: str
    max_tokens: int
    effort: str
    system: list[dict[str, Any]]
    messages: list[dict[str, Any]]
    tools: list[Any] | None
    output_format: type[BaseModel] | None
    schema: dict[str, Any] | None

    def sdk_kwargs(self) -> dict[str, Any]:
        """Arguments for ``parse`` or ``stream``. No sampling parameters."""
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": self.system,
            "messages": self.messages,
            "thinking": THINKING,
            "output_config": {"effort": self.effort},
        }
        if self.tools:
            kwargs["tools"] = self.tools
            kwargs["tool_choice"] = TOOL_CHOICE_AUTO
        if self.output_format is not None:
            kwargs["output_format"] = self.output_format
        return kwargs

    def batch_params(self) -> dict[str, Any]:
        """Body of one Message Batches request. The beta header is sent separately."""
        output_config: dict[str, Any] = {"effort": self.effort}
        if self.schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": self.schema}
        return {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": self.system,
            "messages": self.messages,
            "thinking": THINKING,
            "output_config": output_config,
        }


def output_schema(model: type[BaseModel] | None) -> dict[str, Any] | None:
    """The JSON schema ``messages.parse`` would send. Shared with the cache key."""
    if model is None:
        return None
    return dict(to_json_output_format(model)["schema"])


_CREDENTIALS_HINT = (
    "Set ANTHROPIC_API_KEY in the repository-root .env, export it, or run `ant auth login`."
)


def require_credentials(provider: str = "anthropic") -> None:
    """Fail before the first call when nothing can authenticate (EC-RUN-01)."""
    load_dotenv()
    if provider == "groq":
        if os.environ.get("GROQ_API_KEY"):
            return
        raise CredentialsMissing("No Groq credentials. Set GROQ_API_KEY in the repository-root .env.")
    if provider == "openai":
        if os.environ.get("OPENAI_API_KEY"):
            return
        raise CredentialsMissing("No OpenAI credentials. Set OPENAI_API_KEY in the repository-root .env.")
    if provider == "gemini":
        if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
            return
        raise CredentialsMissing("No Gemini credentials. Set GEMINI_API_KEY in the repository-root .env.")
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return
    if os.environ.get("ANTHROPIC_PROFILE"):
        return
    if default_credentials() is not None:
        return
    raise CredentialsMissing(f"No Anthropic credentials. {_CREDENTIALS_HINT}")


def _client_default_headers() -> dict[str, str] | None:
    """An organization API key must name its workspace.

    ``ANTHROPIC_WORKSPACE_ID`` wins. Otherwise use the workspace stored by
    ``ant auth login``. A workspace-scoped key needs neither.
    """
    workspace_id = os.environ.get("ANTHROPIC_WORKSPACE_ID", "").strip()
    if not workspace_id:
        workspace_id = _profile_workspace_id() or ""
    if not workspace_id:
        return None
    return {"anthropic-workspace-id": workspace_id}


def _profile_workspace_id() -> str | None:
    try:
        value = CredentialsFile().extra_headers().get("anthropic-workspace-id")
    except CredentialsError:
        return None
    if not value:
        return None
    return str(value)


def _cache_control(ttl: str) -> dict[str, str]:
    return {"type": "ephemeral", "ttl": ttl}


def _blocks(content: Any) -> list[dict[str, Any]]:
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if not isinstance(content, list):
        raise TypeError("message content must be a string or a list of blocks")
    blocks: list[dict[str, Any]] = []
    for block in content:
        if isinstance(block, str):
            blocks.append({"type": "text", "text": block})
        elif isinstance(block, dict):
            blocks.append(dict(block))
        else:
            raise TypeError("a content block must be a string or a dict")
    return blocks


def prepare_messages(
    messages: Sequence[Mapping[str, Any]],
    images: Sequence[ImageInput] | None,
) -> list[dict[str, Any]]:
    """Copy messages and append image blocks to the last user turn."""
    prepared = [{"role": message["role"], "content": _blocks(message["content"])} for message in messages]
    if not images:
        return prepared
    image_blocks = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": image.media_type,
                "data": base64.b64encode(image.data).decode("ascii"),
            },
        }
        for image in images
    ]
    if prepared and prepared[-1]["role"] == "user":
        prepared[-1]["content"].extend(image_blocks)
    else:
        prepared.append({"role": "user", "content": image_blocks})
    return prepared


def apply_breakpoints(
    messages: list[dict[str, Any]],
    index: int | None,
    ttl: str,
) -> list[dict[str, Any]]:
    """Mark the end of the campaign block. The system breakpoint is separate."""
    if index is None:
        return messages
    if index < 0 or index >= len(messages):
        raise ValueError(f"campaign block index {index} is outside the {len(messages)} messages")
    content = messages[index]["content"]
    if content:
        marked = dict(content[-1])
        marked["cache_control"] = _cache_control(ttl)
        messages[index]["content"] = [*content[:-1], marked]
    return messages


def _system_blocks(system: str, ttl: str) -> list[dict[str, Any]]:
    return [{"type": "text", "text": system, "cache_control": _cache_control(ttl)}]


def _tokens(usage: Any, name: str) -> int:
    value = getattr(usage, name, None)
    return int(value or 0)


def _refusal_detail(message: BetaMessage) -> str:
    """Category and explanation. Never the fallback credit token."""
    details = message.stop_details
    if details is None:
        return "refusal"
    parts = [part for part in (details.category, details.explanation) if part]
    return ": ".join(parts) if parts else "refusal"


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def _provider_key(provider: str) -> str:
    if provider == "groq":
        return os.environ["GROQ_API_KEY"]
    if provider == "openai":
        return os.environ["OPENAI_API_KEY"]
    return os.environ.get("GEMINI_API_KEY") or os.environ["GOOGLE_API_KEY"]


def _count_images(messages: Sequence[Mapping[str, Any]]) -> int:
    total = 0
    for message in messages:
        content = message.get("content")
        if isinstance(content, list):
            total += sum(1 for block in content if isinstance(block, dict) and block.get("type") == "image")
    return total


# Smallest output cap worth sending when the provider counts output against TPM.
_MIN_OUTPUT_ROOM = 256


def _without_image_data(messages: Sequence[Mapping[str, Any]]) -> list[Any]:
    """Messages with image blocks reduced to a marker, so base64 bytes are not counted as text."""
    out: list[Any] = []
    for message in messages:
        content = message.get("content")
        if isinstance(content, list):
            content = [{"type": "image"} if isinstance(b, dict) and b.get("type") == "image" else b
                       for b in content]
        out.append({**message, "content": content})
    return out


def _estimate_tokens(prepared: PreparedCall) -> int:
    """Rough size for the free-tier window. Images count as 2048 tokens each."""
    blob = json.dumps(
        {"system": prepared.system, "messages": _without_image_data(prepared.messages), "tools": prepared.tools},
        default=str,
    )
    return max(1, len(blob) // 4 + _count_images(prepared.messages) * 2048)


class _SmokeReply(BaseModel):
    """Answer to the one-call credential check. Not a campaign output."""

    ok: bool


class LLM:
    """Cached, traced client. Construct one per run and share it across cases."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: Any = None,
        cache: ResponseCache | None = None,
        ledger: UsageLedger | None = None,
        traces_dir: Path | None = None,
        run_id: str | None = None,
        use_cache: bool | None = None,
    ) -> None:
        self.settings = settings
        self.run_id = run_id
        self.traces_dir = traces_dir if traces_dir is not None else settings.paths.traces
        self._paces: dict[str, Pace] = {}
        if client is None:
            require_credentials(settings.llm.provider)
            if settings.llm.provider == "anthropic":
                client = AsyncAnthropic(default_headers=_client_default_headers())
        self.client = client
        enabled = settings.llm.response_cache if use_cache is None else use_cache
        if cache is not None:
            self.cache: ResponseCache | None = cache
        elif enabled:
            self.cache = ResponseCache(settings.paths.cache)
        else:
            self.cache = None
        self.ledger = ledger if ledger is not None else UsageLedger(self.traces_dir / "usage.jsonl")
        self._traces: dict[str, CaseTrace] = {}

    @property
    def _messages(self) -> Any:
        return self.client.beta.messages

    def prepare(
        self,
        role: str,
        system: str,
        messages: Sequence[Mapping[str, Any]],
        *,
        tools: Sequence[Any] | None = None,
        output_model: type[BaseModel] | None = None,
        images: Sequence[ImageInput] | None = None,
        max_tokens: int | None = None,
        campaign_index: int | None = None,
        case_id: str | None = None,
    ) -> PreparedCall:
        role_cfg = self.settings.role(role)
        model = role_cfg.model_for(case_id)
        cap = role_cfg.max_tokens if max_tokens is None else max_tokens
        if cap <= 0:
            raise ValueError("max_tokens must be positive")
        prepared = prepare_messages(messages, images)
        schema = output_schema(output_model)
        tool_list = list(tools) if tools else None
        key = cache_key(
            model=model,
            effort=role_cfg.effort,
            system=system,
            messages=prepared,
            tools=tool_list,
            output_schema=schema,
        )
        api_messages = apply_breakpoints(prepared, campaign_index, self.settings.llm.cache_ttl)
        return PreparedCall(
            prompt_hash=key,
            model=model,
            max_tokens=cap,
            effort=role_cfg.effort,
            system=_system_blocks(system, self.settings.llm.cache_ttl),
            messages=api_messages,
            tools=tool_list,
            output_format=output_model,
            schema=schema,
        )

    async def parse(
        self,
        role: str,
        system: str,
        messages: Sequence[Mapping[str, Any]],
        output_model: type[ModelT],
        images: Sequence[ImageInput] | None = None,
        *,
        case_id: str | None = None,
        max_tokens: int | None = None,
        campaign_index: int | None = None,
    ) -> tuple[ModelT, CallRecord]:
        """Structured output. Checks ``stop_reason`` before the parsed object is used."""
        if case_id is not None:
            _safe_case_id(case_id)
        prepared = self.prepare(
            role, system, messages,
            output_model=output_model, images=images,
            max_tokens=max_tokens, campaign_index=campaign_index, case_id=case_id,
        )
        return await self._complete("parse", prepared, output_model, role, case_id)

    async def step(
        self,
        role: str,
        system: str,
        messages: Sequence[Mapping[str, Any]],
        tools: Sequence[Any],
        *,
        case_id: str | None = None,
        max_tokens: int | None = None,
        campaign_index: int | None = 0,
    ) -> tuple[BetaMessage, CallRecord]:
        """One agent turn. The first message is the campaign block unless told otherwise."""
        if case_id is not None:
            _safe_case_id(case_id)
        prepared = self.prepare(
            role, system, messages,
            tools=tools, max_tokens=max_tokens, campaign_index=campaign_index, case_id=case_id,
        )
        message, record = await self._complete("step", prepared, None, role, case_id)
        return message, record

    async def smoke(self) -> tuple[CallRecord, CallRecord]:
        """One short structured call, then the same call again.

        The second record is a cache hit. The cap is 1024 tokens so the
        check stays near a thousand tokens. Writes the run's usage ledger.
        """
        system = "Smoke check for the allocation client. Reply with the JSON object only."
        messages = [{"role": "user", "content": "Set ok to true."}]
        _, first = await self.parse("understand", system, messages, _SmokeReply, case_id="smoke", max_tokens=1024)
        _, second = await self.parse("understand", system, messages, _SmokeReply, case_id="smoke", max_tokens=1024)
        return first, second

    def case_trace(self, case_id: str) -> CaseTrace:
        trace = self._traces.get(case_id)
        if trace is None:
            trace = CaseTrace(case_id=case_id, run_id=self.run_id)
            self._traces[case_id] = trace
        return trace

    async def _complete(
        self,
        kind: Literal["parse", "step"],
        prepared: PreparedCall,
        output_model: type[ModelT] | None,
        role: str,
        case_id: str | None,
    ) -> tuple[Any, CallRecord]:
        hit = self._from_cache(prepared, output_model, role, case_id)
        if hit is not None:
            return hit
        message, record = await self._attempt(kind, prepared, role, case_id)
        if message.stop_reason == "max_tokens":
            raised = min(prepared.max_tokens * 2, MAX_OUTPUT_TOKENS)
            if raised > prepared.max_tokens:
                retried = PreparedCall(
                    prompt_hash=prepared.prompt_hash,
                    model=prepared.model,
                    max_tokens=raised,
                    effort=prepared.effort,
                    system=prepared.system,
                    messages=prepared.messages,
                    tools=prepared.tools,
                    output_format=prepared.output_format,
                    schema=prepared.schema,
                )
                message, record = await self._attempt(kind, retried, role, case_id)
        self._reject_unusable(message, record)
        if kind == "parse":
            assert output_model is not None
            parsed = self._object_from_message(message, output_model)
            self._store(prepared.prompt_hash, message, parsed)
            return parsed, record
        self._store(prepared.prompt_hash, message, None)
        return message, record

    def _reject_unusable(self, message: BetaMessage, record: CallRecord) -> None:
        # Checked before any caller reads content.
        if message.stop_reason == "refusal":
            raise RefusalError(record, _refusal_detail(message))
        if message.stop_reason == "max_tokens":
            raise TruncatedError(record)

    async def _attempt(
        self,
        kind: Literal["parse", "step"],
        prepared: PreparedCall,
        role: str,
        case_id: str | None,
    ) -> tuple[BetaMessage, CallRecord]:
        start = time.perf_counter()
        if self.settings.llm.provider == "anthropic" or self.client is not None:
            kwargs = prepared.sdk_kwargs()
            kwargs["fallbacks"] = self.settings.llm.fallbacks
            kwargs["betas"] = [self.settings.llm.fallback_beta]
            message = await self._invoke(kind, kwargs)
        else:
            message = await self._invoke_free(prepared)
        record = self._record(
            role=role,
            model=str(message.model),
            case_id=case_id,
            message=message,
            prompt_hash=prepared.prompt_hash,
            latency_ms=_ms(start),
            cache_hit=False,
            batch=False,
        )
        return message, record

    async def _invoke(self, kind: Literal["parse", "step"], kwargs: dict[str, Any]) -> BetaMessage:
        try:
            if kind == "parse":
                return await self._messages.parse(**kwargs)
            async with self._messages.stream(**kwargs) as stream:
                return await stream.get_final_message()
        except AuthenticationError as exc:
            raise CredentialsMissing(f"Anthropic rejected the credentials. {_CREDENTIALS_HINT}") from exc
        except CredentialsError as exc:
            raise CredentialsMissing(f"Anthropic credentials could not be loaded. {_CREDENTIALS_HINT}") from exc
        except RateLimitError as exc:
            raise LLMCallError("rate_limit", str(exc)) from exc
        except APIStatusError as exc:
            raise LLMCallError("status", str(exc)) from exc
        except APIConnectionError as exc:
            raise LLMCallError("connection", str(exc)) from exc

    async def _invoke_free(self, prepared: PreparedCall) -> BetaMessage:
        """One Groq, Gemini or OpenAI call, after the free-tier window accepts it (OpenAI is
        billed and has no free window, so ``limit_for`` returns None and nothing is paced)."""
        provider = self.settings.llm.provider
        limit = limit_for(provider, prepared.model)
        images = _count_images(prepared.messages)
        if limit is not None and limit.max_images is not None and images > limit.max_images:
            raise LLMError(
                f"{prepared.model} accepts at most {limit.max_images} images per request"
            )
        if limit is not None and limit.max_output and prepared.max_tokens > limit.max_output:
            prepared = replace(prepared, max_tokens=limit.max_output)
        if limit is not None:
            reserve = _estimate_tokens(prepared)
            if limit.tpm_counts_output and limit.tpm:
                room = limit.tpm - reserve
                if room < _MIN_OUTPUT_ROOM:
                    raise LLMCallError(
                        "rate_limit",
                        f"request is about {reserve} input tokens; with an output cap it does not fit "
                        f"the free per-minute cap of {limit.tpm}",
                    )
                if prepared.max_tokens > room:
                    prepared = replace(prepared, max_tokens=room)
                reserve += prepared.max_tokens
            pace = self._paces.get(prepared.model)
            if pace is None:
                pace = Pace(limit)
                self._paces[prepared.model] = pace
            try:
                await pace.acquire(reserve)
            except LimitExceeded as exc:
                raise LLMCallError("rate_limit", str(exc)) from exc
        schema_name = prepared.output_format.__name__ if prepared.output_format is not None else "reply"
        try:
            payload = await asyncio.to_thread(
                complete_http,
                provider,
                api_key=_provider_key(provider),
                model=prepared.model,
                max_tokens=prepared.max_tokens,
                effort=prepared.effort,
                system=prepared.system,
                messages=prepared.messages,
                tools=prepared.tools,
                schema=prepared.schema,
                schema_name=schema_name,
            )
        except RemoteError as exc:
            if exc.kind == "credentials":
                raise CredentialsMissing(str(exc)) from exc
            raise LLMCallError(exc.kind, str(exc)) from exc
        return BetaMessage.model_validate(payload)

    def _object_from_message(self, message: BetaMessage, output_model: type[ModelT]) -> ModelT:
        parsed = getattr(message, "parsed_output", None)
        if isinstance(parsed, output_model):
            return parsed
        if parsed is not None:
            try:
                return output_model.model_validate(parsed)
            except ValidationError as exc:
                raise LLMError("structured output did not match the schema") from exc
        errors: list[ValidationError] = []
        for block in message.content:
            if getattr(block, "type", None) != "text" or not block.text:
                continue
            try:
                return output_model.model_validate_json(block.text)
            except ValidationError as exc:
                errors.append(exc)
        if errors:
            raise LLMError("structured output did not match the schema") from errors[-1]
        raise LLMError("structured output was empty")

    def accept_batch_message(
        self,
        prepared: PreparedCall,
        message: BetaMessage,
        output_model: type[ModelT],
        role: str,
        case_id: str | None,
        *,
        latency_ms: int,
    ) -> tuple[ModelT, CallRecord]:
        """Record one succeeded batch result and cache it. Raises on refusal or truncation."""
        if case_id is not None:
            _safe_case_id(case_id)
        record = self._record(
            role=role, model=str(message.model), case_id=case_id, message=message,
            prompt_hash=prepared.prompt_hash, latency_ms=latency_ms, cache_hit=False, batch=True,
        )
        self._reject_unusable(message, record)
        parsed = self._object_from_message(message, output_model)
        self._store(prepared.prompt_hash, message, parsed)
        return parsed, record

    def _store(self, key: str, message: BetaMessage, parsed: BaseModel | None) -> None:
        if self.cache is None:
            return
        self.cache.put(key, {
            "message": message.model_dump(mode="json"),
            "parsed": None if parsed is None else parsed.model_dump(mode="json"),
        })

    def peek(self, prepared: PreparedCall, output_model: type[BaseModel] | None) -> bool:
        """True when this request is already cached and usable. Does not record usage."""
        return self._load(prepared, output_model) is not None

    def _load(
        self,
        prepared: PreparedCall,
        output_model: type[ModelT] | None,
    ) -> tuple[BetaMessage, ModelT | None] | None:
        if self.cache is None:
            return None
        payload = self.cache.get(prepared.prompt_hash)
        if payload is None:
            return None
        try:
            message = BetaMessage.model_validate(payload["message"])
            if message.stop_reason in ("refusal", "max_tokens"):
                return None
            parsed = None
            if output_model is not None:
                if payload.get("parsed") is None:
                    return None
                parsed = output_model.model_validate(payload["parsed"])
        except (KeyError, ValidationError, TypeError):
            return None
        return message, parsed

    def _from_cache(
        self,
        prepared: PreparedCall,
        output_model: type[ModelT] | None,
        role: str,
        case_id: str | None,
    ) -> tuple[Any, CallRecord] | None:
        start = time.perf_counter()
        loaded = self._load(prepared, output_model)
        if loaded is None:
            return None
        message, parsed = loaded
        record = self._record(
            role=role,
            model=str(message.model),
            case_id=case_id,
            message=message,
            prompt_hash=prepared.prompt_hash,
            latency_ms=_ms(start),
            cache_hit=True,
            batch=False,
        )
        if output_model is not None:
            return parsed, record
        return message, record

    def _record(
        self,
        *,
        role: str,
        model: str,
        case_id: str | None,
        message: BetaMessage,
        prompt_hash: str,
        latency_ms: int,
        cache_hit: bool,
        batch: bool,
    ) -> CallRecord:
        if case_id is not None:
            _safe_case_id(case_id)
        usage = message.usage
        record = CallRecord(
            role=role,
            model=model,
            case_id=case_id,
            input_tokens=_tokens(usage, "input_tokens"),
            output_tokens=_tokens(usage, "output_tokens"),
            cache_creation_input_tokens=_tokens(usage, "cache_creation_input_tokens"),
            cache_read_input_tokens=_tokens(usage, "cache_read_input_tokens"),
            batch=batch,
            cache_hit=cache_hit,
            latency_ms=latency_ms,
            stop_reason=None if message.stop_reason is None else str(message.stop_reason),
            prompt_hash=prompt_hash,
            run_id=self.run_id,
        )
        self.ledger.append(record)
        if case_id is not None:
            trace = self.case_trace(case_id)
            trace.add_call(record)
            trace.write(self.traces_dir)
        return record
