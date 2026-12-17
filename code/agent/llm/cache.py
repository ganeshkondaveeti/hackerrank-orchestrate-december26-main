"""On-disk cache of model responses.

The key is the SHA-256 of the model, effort, system text, messages, tools
and output schema. A change to any of those is a miss (EC-AGENT-13). Prompt
caching breakpoints are not part of the key: they change cost, not the
answer. Files live under ``<cache>/llm/<aa>/<hash>.json``.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
from typing import Any


def _jsonable(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"__b64__": base64.b64encode(value).decode("ascii")}
    if isinstance(value, dict):
        converted = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"cache key dict key {key!r} is not a string")
            converted[key] = _jsonable(item)
        return converted
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    raise TypeError(f"cache key value of type {type(value).__name__} is not JSON-serializable")


def cache_key(
    *,
    model: str,
    effort: str,
    system: str,
    messages: Any,
    tools: Any,
    output_schema: Any,
) -> str:
    """Stable id for one request. List order matters; dict key order does not."""
    payload = {
        "model": model,
        "effort": effort,
        "system": system,
        "messages": messages,
        "tools": tools or None,
        "output_schema": output_schema,
    }
    raw = json.dumps(_jsonable(payload), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ResponseCache:
    """JSON files, written by rename so a reader never sees a partial file."""

    def __init__(self, root: Path) -> None:
        self.root = root / "llm"

    def _path(self, key: str) -> Path:
        if len(key) != 64 or any(ch not in "0123456789abcdef" for ch in key):
            raise ValueError("cache key must be a sha256 hex digest")
        return self.root / key[:2] / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        path = self._path(key)
        if not path.is_file():
            return None
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
        if not isinstance(loaded, dict):
            return None
        return loaded

    def put(self, key: str, payload: dict[str, Any]) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        temporary.replace(path)
