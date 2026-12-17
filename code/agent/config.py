"""Load settings into frozen dataclasses.

Order of precedence, lowest first:
1. ``settings.example.toml`` (defaults, committed)
2. ``settings.toml`` (local overrides, optional)
3. ``CAA__<section>__<key>`` environment variables

Credentials are never read here. The client reads them from the repository-root
``.env``: ``ANTHROPIC_API_KEY``, ``GEMINI_API_KEY``, ``GROQ_API_KEY``, or ``OPENAI_API_KEY``.
"""

from __future__ import annotations

import hashlib
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

CODE_DIR = Path(__file__).resolve().parent.parent
DEFAULTS_FILE = CODE_DIR / "settings.example.toml"
LOCAL_FILE = CODE_DIR / "settings.toml"
ENV_PREFIX = "CAA__"

ROLES = ("understand", "agent", "inspect_media", "ab_text", "judge")
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")


class ConfigError(ValueError):
    """Raised when the settings are missing a value or hold an invalid one."""


@dataclass(frozen=True)
class Paths:
    dataset: Path
    output: Path
    traces: Path
    cache: Path
    notes: Path


@dataclass(frozen=True)
class RoleConfig:
    model: str
    effort: str
    max_tokens: int
    # Optional (model, weight) pairs. When set, every call for one case goes to
    # one of these models, chosen from the case ID, so each free model's quota
    # carries a share of the cases. ``model`` serves calls with no case ID.
    case_models: tuple[tuple[str, int], ...] = ()

    def model_for(self, case_id: str | None) -> str:
        """The model for this case. Stable across runs, so cached turns still match.

        Chosen from a hash of the case ID, not from live quota: a rerun sends the
        case to the same model, and a loop never changes model partway (Gemini
        thought signatures are checked by the model that issued them).
        """
        if not self.case_models or case_id is None:
            return self.model
        total = sum(weight for _, weight in self.case_models)
        slot = int.from_bytes(hashlib.sha256(case_id.encode("utf-8")).digest()[:8], "big") % total
        for name, weight in self.case_models:
            if slot < weight:
                return name
            slot -= weight
        raise AssertionError("unreachable: slot is below the total weight")


@dataclass(frozen=True)
class LLMConfig:
    fallback_beta: str
    fallbacks: str
    cache_ttl: str
    response_cache: bool
    provider: str = "gemini"


@dataclass(frozen=True)
class AgentConfig:
    max_turns: int
    correction_rounds: int
    # New vision readings one case may start; cached readings are free (P6).
    max_media_inspections: int = 4


@dataclass(frozen=True)
class RunConfig:
    concurrency: int
    cost_guard_cases: int
    cost_guard_multiplier: float
    estimate_per_case_usd: float


@dataclass(frozen=True)
class EvaluationConfig:
    tie_tolerance: float
    value_tolerance: float
    money_tolerance: float


@dataclass(frozen=True)
class ModelPrice:
    input: float
    output: float
    cache_read: float


@dataclass(frozen=True)
class Pricing:
    checked_on: str
    source: str
    cache_write_5m_multiplier: float
    cache_write_1h_multiplier: float
    batch_discount: float
    models: Mapping[str, ModelPrice]

    def price(self, model: str) -> ModelPrice:
        try:
            return self.models[model]
        except KeyError:
            raise ConfigError(f"no price for model {model!r} in [pricing.models]") from None


@dataclass(frozen=True)
class Settings:
    paths: Paths
    llm: LLMConfig
    roles: Mapping[str, RoleConfig]
    agent: AgentConfig
    run: RunConfig
    evaluation: EvaluationConfig
    pricing: Pricing
    sources: tuple[str, ...]

    def role(self, name: str) -> RoleConfig:
        try:
            return self.roles[name]
        except KeyError:
            raise ConfigError(f"unknown role {name!r}; expected one of {ROLES}") from None


# Tables that a later source replaces whole instead of merging key by key.
_REPLACED_TABLES = frozenset({"case_models"})


def _deep_merge(base: dict[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if key in _REPLACED_TABLES:
            merged[key] = value
        elif isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _parse_env_value(raw: str) -> Any:
    """Parse an override as a TOML value; fall back to the plain string."""
    try:
        return tomllib.loads(f"v = {raw}")["v"]
    except tomllib.TOMLDecodeError:
        return raw


def _env_overrides(environ: Mapping[str, str]) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for name, raw in environ.items():
        if not name.startswith(ENV_PREFIX):
            continue
        keys = [k for k in name[len(ENV_PREFIX):].split("__") if k]
        if len(keys) < 2:
            raise ConfigError(f"{name}: expected {ENV_PREFIX}<section>__<key>")
        node = overrides
        for key in keys[:-1]:
            node = node.setdefault(key.lower(), {})
        node[keys[-1].lower()] = _parse_env_value(raw)
    return overrides


def _case_models(role: str, raw: Any) -> tuple[tuple[str, int], ...]:
    """``{ "model-a" = 2, "model-b" = 1 }`` as ordered (model, weight) pairs."""
    if raw is None:
        return ()
    if not isinstance(raw, Mapping) or not raw:
        raise ConfigError(f"roles.{role}.case_models must be a table of model = weight")
    pairs: list[tuple[str, int]] = []
    for name, weight in raw.items():
        if isinstance(weight, bool) or not isinstance(weight, int) or weight < 1:
            raise ConfigError(f"roles.{role}.case_models.{name} must be a positive whole number")
        pairs.append((str(name), weight))
    return tuple(pairs)


def _section(data: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    value = data.get(name)
    if not isinstance(value, Mapping):
        raise ConfigError(f"missing [{name}] section")
    return value


def _build(data: Mapping[str, Any], base_dir: Path, sources: tuple[str, ...]) -> Settings:
    def resolve(p: str) -> Path:
        path = Path(p).expanduser()
        return path if path.is_absolute() else (base_dir / path).resolve()

    try:
        paths_raw = _section(data, "paths")
        paths = Paths(**{k: resolve(paths_raw[k]) for k in ("dataset", "output", "traces", "cache", "notes")})

        roles_raw = _section(data, "roles")
        roles: dict[str, RoleConfig] = {}
        for role in ROLES:
            r = _section(roles_raw, role)
            cfg = RoleConfig(
                model=str(r["model"]), effort=str(r["effort"]), max_tokens=int(r["max_tokens"]),
                case_models=_case_models(role, r.get("case_models")),
            )
            if cfg.effort not in EFFORT_LEVELS:
                raise ConfigError(f"roles.{role}.effort={cfg.effort!r}; expected one of {EFFORT_LEVELS}")
            if cfg.max_tokens <= 0:
                raise ConfigError(f"roles.{role}.max_tokens must be positive")
            roles[role] = cfg

        llm = LLMConfig(**_section(data, "llm"))
        if llm.cache_ttl not in ("5m", "1h"):
            raise ConfigError(f"llm.cache_ttl={llm.cache_ttl!r}; expected '5m' or '1h'")
        if llm.provider not in PROVIDERS:
            raise ConfigError(
                f"llm.provider={llm.provider!r}; expected one of {', '.join(PROVIDERS)}"
            )
        agent = AgentConfig(**_section(data, "agent"))
        run = RunConfig(**_section(data, "run"))
        if run.concurrency < 1:
            raise ConfigError("run.concurrency must be at least 1")
        evaluation = EvaluationConfig(**_section(data, "evaluation"))

        pricing_raw = dict(_section(data, "pricing"))
        models_raw = pricing_raw.pop("models", {})
        models = {name: ModelPrice(**vals) for name, vals in models_raw.items()}
        pricing = Pricing(models=models, **pricing_raw)
        for role, cfg in roles.items():
            if cfg.model not in models:
                raise ConfigError(f"roles.{role}.model={cfg.model!r} has no entry in [pricing.models]")
            for name, _ in cfg.case_models:
                if name not in models:
                    raise ConfigError(f"roles.{role}.case_models: {name!r} has no entry in [pricing.models]")
            # An overlay that changes ``model`` inherits case_models from the file
            # below it; TOML cannot remove a key, so a stale table must fail here.
            if cfg.case_models and cfg.model not in {name for name, _ in cfg.case_models}:
                raise ConfigError(
                    f"roles.{role}.model={cfg.model!r} is not in roles.{role}.case_models; "
                    "set case_models in the same file that sets model"
                )
    except KeyError as exc:
        raise ConfigError(f"missing setting: {exc.args[0]}") from None
    except TypeError as exc:
        raise ConfigError(f"invalid settings: {exc}") from None

    return Settings(paths=paths, llm=llm, roles=roles, agent=agent, run=run,
                    evaluation=evaluation, pricing=pricing, sources=sources)


def load_settings(
    defaults_file: Path = DEFAULTS_FILE,
    local_file: Path | None = LOCAL_FILE,
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Load and validate the settings. Paths resolve against the defaults file's folder."""
    if not defaults_file.is_file():
        raise ConfigError(f"settings file not found: {defaults_file}")
    with defaults_file.open("rb") as fh:
        data = tomllib.load(fh)
    sources = [str(defaults_file)]

    if local_file is not None and local_file.is_file():
        with local_file.open("rb") as fh:
            data = _deep_merge(data, tomllib.load(fh))
        sources.append(str(local_file))

    env = os.environ if environ is None else environ
    overrides = _env_overrides(env)
    if overrides:
        data = _deep_merge(data, overrides)
        sources.append("environment")
    if _apply_provider_switch(data, env):
        sources.append("LLM_PROVIDER")

    return _build(data, defaults_file.parent, tuple(sources))


# Provider: (text model variable, vision model variable, prefix of the provider's own model ids).
# Groq ids have no common prefix; they are the ones with a "/" (e.g. openai/gpt-oss-120b).
_PROVIDER_MODELS = {
    "gemini": ("GEMINI_MODEL", "GEMINI_VISION_MODEL", "gemini"),
    "groq": ("GROQ_MODEL", "GROQ_VISION_MODEL", ""),
    "openai": ("OPENAI_MODEL", "OPENAI_VISION_MODEL", ("gpt-", "o1", "o3", "o4")),
    "anthropic": ("", "", "claude"),
}
PROVIDERS = tuple(_PROVIDER_MODELS)


def _apply_provider_switch(data: dict[str, Any], environ: Mapping[str, str]) -> bool:
    """``LLM_PROVIDER`` in the environment selects the provider.

    Role models that already belong to that provider stay as the settings
    file wrote them. A model from another provider is replaced by
    ``GEMINI_MODEL`` / ``GROQ_MODEL`` / ``OPENAI_MODEL`` (and the matching vision name).
    OpenAI is billed, so a missing ``OPENAI_MODEL`` is an error rather than a silent keep.
    """
    raw = environ.get("LLM_PROVIDER", "").strip().lower()
    if not raw:
        return False
    if raw not in _PROVIDER_MODELS:
        raise ConfigError(
            f"LLM_PROVIDER={raw!r} is not supported; expected one of {', '.join(PROVIDERS)}"
        )
    llm = data.setdefault("llm", {})
    if not isinstance(llm, dict):
        raise ConfigError("[llm] must be a table")
    llm["provider"] = raw
    text_key, vision_key, prefix = _PROVIDER_MODELS[raw]
    text = environ.get(text_key, "").strip() if text_key else ""
    vision = environ.get(vision_key, "").strip() if vision_key else ""
    roles = data.get("roles")
    if not isinstance(roles, dict):
        return True
    for role, cfg in roles.items():
        if not isinstance(cfg, dict) or "model" not in cfg:
            continue
        model = str(cfg["model"])
        if prefix and model.startswith(prefix):
            continue
        if not prefix and "/" in model:
            continue
        replacement = vision if role == "inspect_media" and vision else text
        if raw == "anthropic":
            replacement = replacement or "claude-opus-5-5"
        if not replacement and raw == "openai":
            raise ConfigError(
                f"LLM_PROVIDER=openai but roles.{role}.model={model!r} is not an OpenAI model; "
                "set OPENAI_MODEL (and OPENAI_VISION_MODEL for images) in the repository-root .env"
            )
        if not replacement:
            continue
        cfg["model"] = replacement
        if isinstance(cfg.get("case_models"), dict):
            cfg["case_models"] = {replacement: 1}
    return True
