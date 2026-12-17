"""Scripted Anthropic client for the LLM wrapper tests."""

from __future__ import annotations

from types import SimpleNamespace

import httpx2
from anthropic import APIConnectionError, APIStatusError, AuthenticationError, RateLimitError
from anthropic.types.beta.beta_message import BetaMessage


def beta_message(
    text: str | None = "ok",
    *,
    stop: str = "end_turn",
    tool: str | None = None,
    input_tokens: int = 20,
    output_tokens: int = 10,
    cache_creation_input_tokens: int = 3,
    cache_read_input_tokens: int = 4,
    stop_details: dict | None = None,
    model: str = "claude-opus-5-5",
) -> BetaMessage:
    content: list[dict] = []
    if tool is not None:
        content.append({"type": "tool_use", "id": "toolu_1", "name": tool, "input": {"value": 1}})
    if text is not None:
        content.append({"type": "text", "text": text})
    payload: dict = {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": model,
        "stop_reason": stop,
        "content": content or [{"type": "text", "text": ""}],
        "usage": {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cache_creation_input_tokens": cache_creation_input_tokens,
            "cache_read_input_tokens": cache_read_input_tokens,
        },
    }
    if stop_details is not None:
        payload["stop_details"] = stop_details
    return BetaMessage.model_validate(payload)


class ParsedMessage:
    """A BetaMessage plus the object ``messages.parse`` would have built."""

    def __init__(self, message: BetaMessage, parsed) -> None:
        self._message = message
        self.parsed_output = parsed

    def __getattr__(self, name: str):
        return getattr(self._message, name)

    def model_dump(self, **kwargs):
        return self._message.model_dump(**kwargs)


class _Stream:
    def __init__(self, message) -> None:
        self._message = message

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> bool:
        return False

    async def get_final_message(self):
        return self._message


class ScriptedMessages:
    def __init__(self, items: list) -> None:
        self.items = list(items)
        self.calls: list[tuple[str, dict]] = []
        self.batches = None

    def _take(self, kind: str, kwargs: dict):
        self.calls.append((kind, kwargs))
        if not self.items:
            raise AssertionError(f"unexpected {kind} call")
        item = self.items.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def parse(self, **kwargs):
        return self._take("parse", kwargs)

    def stream(self, **kwargs):
        return _Stream(self._take("stream", kwargs))


class FakeClient:
    def __init__(self, items: list | None = None) -> None:
        self.beta = SimpleNamespace(messages=ScriptedMessages(items or []))


def _request() -> httpx2.Request:
    return httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def rate_limit_error() -> RateLimitError:
    response = httpx2.Response(429, request=_request())
    return RateLimitError("slow down", response=response, body=None)


def status_error() -> APIStatusError:
    response = httpx2.Response(500, request=_request())
    return APIStatusError("unavailable", response=response, body=None)


def auth_error() -> AuthenticationError:
    response = httpx2.Response(401, request=_request())
    return AuthenticationError("rejected", response=response, body=None)


def connection_error() -> APIConnectionError:
    return APIConnectionError(request=_request())
