"""Helpers shared by the tool modules: JSON conversion, error results and the tool wrapper."""

from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable, Mapping
from datetime import date
from enum import Enum
from fractions import Fraction
from typing import Any

from pydantic import BaseModel

from agent.calc import CalcInputError
from agent.data.asof import NotVisible

ToolFn = Callable[..., dict[str, Any]]


def to_json(value: Any) -> Any:
    """Convert models, dates, enums and fractions to plain JSON values, with keys sorted."""
    if isinstance(value, BaseModel):
        return to_json(value.model_dump(mode="json"))
    if isinstance(value, Mapping):
        return {str(k): to_json(value[k]) for k in sorted(value, key=str)}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [to_json(v) for v in value]
        return sorted(items) if isinstance(value, (set, frozenset)) else items
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Fraction):
        return float(value)
    return value


def error(code: str, message: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": message}}


def tool(fn: Callable[..., dict[str, Any]]) -> ToolFn:
    """Wrap a tool so that refusals come back as error results and output is JSON-safe."""
    @functools.wraps(fn)
    def wrapper(ctx: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            result = fn(ctx, **kwargs)
        except NotVisible as exc:
            result = error("not_visible", str(exc))
        except CalcInputError as exc:
            result = error("bad_input", str(exc))
        return to_json(result)
    return wrapper


def async_tool(fn: Callable[..., Awaitable[dict[str, Any]]]) -> Callable[..., Awaitable[dict[str, Any]]]:
    """``tool`` for a coroutine (the tools that call a model)."""
    @functools.wraps(fn)
    async def wrapper(ctx: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            result = await fn(ctx, **kwargs)
        except NotVisible as exc:
            result = error("not_visible", str(exc))
        except CalcInputError as exc:
            result = error("bad_input", str(exc))
        return to_json(result)
    return wrapper
