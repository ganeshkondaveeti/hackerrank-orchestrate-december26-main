"""Versioned prompt files.

Each file starts with ``version: <id>``. ``prompts/VERSION`` is the id for
the set and is what a run manifest records. ``load_prompt`` returns the body
after that header. The bodies are filled in by the phase that owns each prompt.
"""

from __future__ import annotations

import re
from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
PROMPT_FILES = (
    "understand.md",
    "agent_system.md",
    "inspect_media.md",
    "ab_text.md",
    "judge_rubric.md",
)
_HEADER = re.compile(r"version:\s*(\S+)")


def prompt_version() -> str:
    version = (PROMPT_DIR / "VERSION").read_text(encoding="utf-8").strip()
    if not version or any(ch.isspace() for ch in version):
        raise ValueError("prompts/VERSION must be a single token")
    return version


def load_prompt(name: str) -> str:
    """Body of a prompt file, without the version header."""
    path = PROMPT_DIR / name
    text = path.read_text(encoding="utf-8")
    if "\r" in text:
        raise ValueError(f"{name} must use LF line endings")
    header, newline, body = text.partition("\n")
    if not newline:
        raise ValueError(f"{name} must start with a version header and a body")
    match = _HEADER.fullmatch(header)
    if match is None:
        raise ValueError(f"{name} must start with 'version: <id>'")
    if match.group(1) != prompt_version():
        raise ValueError(f"{name} version {match.group(1)} does not match prompts/VERSION")
    return body.lstrip("\n")


def prompt_manifest() -> dict[str, object]:
    """The prompt-set version and file list, for the run manifest."""
    version = prompt_version()
    return {"version": version, "prompts": list(PROMPT_FILES)}
