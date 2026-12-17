"""Read-only dataset helpers shared by the profiling scripts (standard library only).

These scripts are development tools for P0. They are not imported by agent/ or evaluation/,
which have their own data layers.
"""

from __future__ import annotations

import csv
import sqlite3
from functools import lru_cache
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent.parent
DATASET = CODE_DIR.parent / "dataset"

TABLES = (
    "case_scopes", "ads", "delivery_report", "outcome_reports",
    "secondary_reports", "ab_tests", "video_segment_metrics", "ad_limits",
)


@lru_cache(maxsize=None)
def db(name: str) -> sqlite3.Connection:
    path = DATASET / f"{name}.sqlite"
    if not path.is_file():
        raise SystemExit(f"missing dataset file: {path}")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def requests(kind: str) -> list[dict[str, str]]:
    name = {"scored": "marketing_requests.csv", "sample": "sample_marketing_requests.csv"}[kind]
    with (DATASET / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def sample_output() -> dict[str, dict[str, str]]:
    with (DATASET / "sample_output.csv").open(encoding="utf-8", newline="") as fh:
        return {r["case_id"]: r for r in csv.DictReader(fh)}


def case_scopes(case_id: str) -> dict[str, tuple[int, float | None]]:
    rows = db("case_scopes").execute(
        "SELECT scope_id, eligible, max_spend_usd FROM case_scopes WHERE case_id = ?", (case_id,))
    return {s: (e, m) for s, e, m in rows}


def visible_pairs(case_id: str, as_of: str) -> dict[tuple[str, str], list[tuple[str, float]]]:
    """(ad, scope) -> [(delivery_id, spend)] for deliveries in the case's scopes dated by as_of."""
    scopes = list(case_scopes(case_id))
    if not scopes:
        return {}
    marks = ",".join("?" * len(scopes))
    pairs: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for did, ad, scope, spend, date in db("delivery_report").execute(
        f"SELECT delivery_id, ad_id, scope_id, spend_usd, delivery_date FROM delivery_report "
        f"WHERE scope_id IN ({marks})", scopes):
        if date <= as_of:
            pairs.setdefault((ad, scope), []).append((did, spend))
    return pairs


def latest_outcome(delivery_id: str, event: str, as_of: str):
    """Latest snapshot reported by as_of: (report_id, count, settles_on, measurement_definition) or None."""
    return db("outcome_reports").execute(
        "SELECT report_id, count, settles_on, measurement_definition FROM outcome_reports "
        "WHERE delivery_id = ? AND event = ? AND reported_on <= ? ORDER BY reported_on DESC LIMIT 1",
        (delivery_id, event, as_of)).fetchone()


def latest_secondary(delivery_id: str, metric: str, as_of: str):
    """Latest snapshot reported by as_of: (report_id, numerator, denominator, window_days, settles_on) or None."""
    return db("secondary_reports").execute(
        "SELECT report_id, numerator, denominator, window_days, settles_on FROM secondary_reports "
        "WHERE delivery_id = ? AND metric = ? AND reported_on <= ? ORDER BY reported_on DESC LIMIT 1",
        (delivery_id, metric, as_of)).fetchone()


def current_limit(scope_id: str, ad_id: str, as_of: str):
    """Rule Q2: latest effective_on <= as_of among limits reported by as_of; ties go to later reported_on."""
    return db("ad_limits").execute(
        "SELECT limit_id, max_spend_usd, remaining_capacity, effective_on, reported_on FROM ad_limits "
        "WHERE scope_id = ? AND ad_id = ? AND reported_on <= ? AND effective_on <= ? "
        "ORDER BY effective_on DESC, reported_on DESC LIMIT 1",
        (scope_id, ad_id, as_of, as_of)).fetchone()
