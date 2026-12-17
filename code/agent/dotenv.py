"""Load a local ``.env`` into the process environment.

The repository-root file is the one to edit. ``code/.env`` is also read, and
only fills names that are still unset. Empty values are skipped. Existing
environment variables win, so an exported key is left as it is.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import MutableMapping

CODE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = CODE_DIR.parent


def dotenv_paths() -> tuple[Path, Path]:
    return (REPO_ROOT / ".env", CODE_DIR / ".env")


def load_dotenv(
    path: Path | None = None,
    *,
    environ: MutableMapping[str, str] | None = None,
) -> None:
    """Apply ``.env`` files. Pass ``path`` to read one file instead of the defaults."""
    env = os.environ if environ is None else environ
    paths = (path,) if path is not None else dotenv_paths()
    for candidate in paths:
        if candidate.is_file():
            _apply(candidate, env)


def _apply(path: Path, env: MutableMapping[str, str]) -> None:
    text = path.read_text(encoding="utf-8-sig")
    for key, value in _parse(text):
        if value and key not in env:
            env[key] = value


def _parse(text: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        else:
            for mark in (" #", "\t#"):
                cut = value.find(mark)
                if cut >= 0:
                    value = value[:cut].strip()
                    break
        if key:
            pairs.append((key, value))
    return pairs
