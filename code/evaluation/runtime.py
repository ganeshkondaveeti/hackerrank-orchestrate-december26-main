"""Settings the evaluator reads itself: paths, the judge role and the price table.

The file is parsed here so this package does not import the agent's config module.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


CODE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class ModelPrice:
    input: float
    output: float
    cache_read: float


@dataclass(frozen=True)
class PriceTable:
    checked_on: str
    cache_write_5m_multiplier: float
    cache_write_1h_multiplier: float
    batch_discount: float
    models: dict[str, ModelPrice]


def _merged() -> dict:
    with (CODE_DIR / "settings.example.toml").open("rb") as handle:
        data = tomllib.load(handle)
    local = CODE_DIR / "settings.toml"
    if local.is_file():
        with local.open("rb") as handle:
            _deep_update(data, tomllib.load(handle))
    return data


def _deep_update(base: dict, override: dict) -> None:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value


def price_table() -> PriceTable:
    raw = _merged()["pricing"]
    models = {
        name: ModelPrice(input=float(item["input"]), output=float(item["output"]), cache_read=float(item["cache_read"]))
        for name, item in raw["models"].items()
    }
    return PriceTable(
        checked_on=str(raw["checked_on"]),
        cache_write_5m_multiplier=float(raw["cache_write_5m_multiplier"]),
        cache_write_1h_multiplier=float(raw["cache_write_1h_multiplier"]),
        batch_discount=float(raw["batch_discount"]),
        models=models,
    )


# Same rule as the agent's provider switch (kept apart: evaluation/ does not import agent/).
_OWN_MODEL = {
    "gemini": ("GEMINI_MODEL", ("gemini",)),
    "groq": ("GROQ_MODEL", None),  # Groq ids are the ones with a "/"
    "openai": ("OPENAI_MODEL", ("gpt-", "o1", "o3", "o4")),
    "anthropic": ("", ("claude",)),
}


def judge_role() -> tuple[str, str, int]:
    """The judge's model, effort and output cap. With ``LLM_PROVIDER`` set, a settings model
    from another provider is replaced by that provider's ``*_MODEL``, as the agent does."""
    role = _merged()["roles"]["judge"]
    model = str(role["model"])
    name = provider()
    if name in _OWN_MODEL:
        env_key, prefixes = _OWN_MODEL[name]
        owned = model.startswith(prefixes) if prefixes else "/" in model
        if not owned:
            replacement = os.environ.get(env_key, "").strip() if env_key else ""
            if name == "anthropic":
                replacement = replacement or "claude-opus-5-5"
            if replacement:
                model = replacement
    return model, str(role["effort"]), int(role["max_tokens"])


def provider() -> str:
    env = os.environ.get("LLM_PROVIDER")
    if env:
        return env.strip().lower()
    return str(_merged()["llm"]["provider"])


def tie_tolerance() -> float:
    return float(_merged()["evaluation"]["tie_tolerance"])


def dataset_dir() -> Path:
    return (CODE_DIR / _merged()["paths"]["dataset"]).resolve()


def traces_dir() -> Path:
    return (CODE_DIR / _merged()["paths"]["traces"]).resolve()
