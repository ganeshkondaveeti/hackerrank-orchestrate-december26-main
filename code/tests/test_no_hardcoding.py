"""No-hardcoding policy (architecture §16, edge case EC-SUB-01).

Fails if agent code, prompts or evaluator code contain dataset IDs or brand names.
Brand names are read from the dataset at test time, so this file holds none itself.

A line that trips the brand check for a legitimate reason (for example a common word that
is also a brand, at the start of a sentence) can carry the marker ``hardcoding-ok`` with a
short reason. Dataset IDs cannot be allowed this way.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

CODE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = CODE_DIR.parent / "dataset"

SCANNED = [
    CODE_DIR / "agent",
    CODE_DIR / "evaluation",
    CODE_DIR / "main.py",
    CODE_DIR / "settings.example.toml",
]
SCANNED_SUFFIXES = {".py", ".md", ".txt", ".toml", ".json", ".yaml", ".yml"}
# Generated reports quote case IDs by design; they are output, not logic.
GENERATED = {"evaluation.md", "usage_report.md", "calibration.md", "calibration_held_out.md", "meta_eval.md", "sample_evaluation.md"}

ALLOW_MARKER = "hardcoding-ok"

ID_PATTERN = re.compile(
    r"\b(?:case|campaign|ad|scope|delivery|arm|limit)_\d+\b"
    r"|\b(?:outcome-report|secondary-report|ad-limit|ab-test|video-segment|segment-report)_\d+\b"
)


def _scanned_files() -> list[Path]:
    files: list[Path] = []
    for root in SCANNED:
        if root.is_file():
            files.append(root)
        elif root.is_dir():
            files.extend(
                p for p in root.rglob("*")
                if p.is_file() and p.suffix in SCANNED_SUFFIXES and p.name not in GENERATED
                and "__pycache__" not in p.parts
            )
    return sorted(files)


def _brand_names() -> list[str]:
    db = DATASET_DIR / "ads.sqlite"
    if not db.is_file():
        pytest.skip(f"dataset not found at {DATASET_DIR}")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        brands = {row[0] for row in con.execute("SELECT DISTINCT brand FROM ads") if row[0]}
    finally:
        con.close()
    variants: set[str] = set()
    for brand in brands:
        for form in (brand, brand.replace("’", "'")):
            variants.add(form)
            # "Brand's" style names: also catch the bare stem.
            for suffix in ("’s", "'s", "’", "'"):
                if form.endswith(suffix) and len(form) > len(suffix) + 2:
                    variants.add(form[: -len(suffix)])
    return sorted(variants, key=len, reverse=True)


def _brand_pattern(brands: list[str]) -> re.Pattern[str]:
    # Case-sensitive on purpose: several brands are common lowercase words.
    alternatives = "|".join(re.escape(b) for b in brands)
    return re.compile(rf"(?<![\w&])(?:{alternatives})(?![\w&])")


def test_scanned_paths_exist() -> None:
    assert (CODE_DIR / "agent").is_dir()
    assert (CODE_DIR / "main.py").is_file()


def test_no_dataset_ids() -> None:
    hits = []
    for path in _scanned_files():
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in ID_PATTERN.finditer(line):
                hits.append(f"{path.relative_to(CODE_DIR)}:{lineno}: {match.group(0)}")
    assert not hits, "dataset IDs found in code or prompts:\n" + "\n".join(hits)


def test_no_brand_names() -> None:
    pattern = _brand_pattern(_brand_names())
    hits = []
    for path in _scanned_files():
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if ALLOW_MARKER in line:
                continue
            for match in pattern.finditer(line):
                hits.append(f"{path.relative_to(CODE_DIR)}:{lineno}: {match.group(0)!r}")
    assert not hits, "brand names found in code or prompts:\n" + "\n".join(hits)


def test_patterns_catch_examples() -> None:
    """Guard against a pattern that silently matches nothing."""
    for sample in ("case_01", "scope_110", "ad-limit_01", "video-segment_02", "ab-test_01"):
        assert ID_PATTERN.search(f"x {sample} y"), sample
    for allowed in ("calc_01", "load_1", "max_tokens", "road_2"):
        assert not ID_PATTERN.search(allowed), allowed
    pattern = _brand_pattern(_brand_names())
    assert not pattern.search("open a cursor on the target table")
