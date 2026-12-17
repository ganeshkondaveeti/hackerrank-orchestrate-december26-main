from __future__ import annotations

import shutil
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from agent.data.store import (
    REQUEST_COLUMNS, DataError, DataStore, _build, _connect, _read_table, classify_media, id_key, load_requests,
    parse_date, resolve_media, split_media_path,
)
from agent.models import AdLimit, MediaType

from .conftest import DATASET_DIR


# --- dates (EC-ASOF-09) ---

def test_parse_date_accepts_iso() -> None:
    assert parse_date("2026-06-05", "x") == date(2026, 6, 5)


@pytest.mark.parametrize("bad", ["2026/06/05", "06-05-2026", "2026-6-5", "20260605", "2026-02-30", "", None, 20260605])
def test_parse_date_rejects_everything_else(bad) -> None:
    with pytest.raises(DataError, match="bad date"):
        parse_date(bad, "table 'row'.col")


def test_bad_date_in_a_table_fails_loudly(tmp_path: Path) -> None:
    shutil.copy(DATASET_DIR / "ad_limits.sqlite", tmp_path / "ad_limits.sqlite")
    con = sqlite3.connect(tmp_path / "ad_limits.sqlite")
    con.execute("UPDATE ad_limits SET effective_on = '12/11/2026' WHERE rowid = 1")
    con.commit()
    con.close()
    rows = _read_table(tmp_path, "ad_limits")
    with pytest.raises(DataError, match="ad_limits .*effective_on: bad date"):
        _build(AdLimit, rows, "ad_limits", "limit_id", dates=("effective_on", "reported_on"))


# --- read-only access ---

def test_sqlite_is_opened_read_only() -> None:
    con = _connect(DATASET_DIR / "ads.sqlite")
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            con.execute("UPDATE ads SET cta = cta")
    finally:
        con.close()


# --- loading ---

def test_row_counts(store: DataStore) -> None:
    assert len(store.requests) == 537
    assert sum(r.request_set == "scored" for r in store.requests.values()) == 500
    assert len(store.briefs) == 30
    assert len(store.scopes) == 1239
    assert len(store.creatives) == 221
    assert len(store.deliveries) == 2155
    assert sum(map(len, store.outcomes_by_delivery.values())) == 4571
    assert sum(map(len, store.secondary_by_delivery.values())) == 2193
    assert sum(map(len, store.limits_by_scope.values())) == 792
    assert sum(map(len, store.arms_by_comparison.values())) == 210
    assert sum(map(len, store.segments_by_delivery.values())) == 594


def test_request_fields(store: DataStore) -> None:
    r = store.requests["case_01"]
    assert (r.as_of, r.decision_deadline) == (date(2026, 6, 5), date(2026, 6, 7))
    assert r.budget_usd == 180.0 and r.secondary_limit_pct == 10.0
    assert r.outcome_value_usd is None and r.incentive_cost_usd is None
    assert r.request_set == "sample" and r.source_id == "case_01"
    assert store.requests["case_34"].budget_usd == 0  # EC-ALLOC-11: a $0 budget is valid input


def test_every_request_has_a_brief_and_scopes(store: DataStore) -> None:
    for r in store.requests.values():
        assert r.campaign_id in store.briefs, r.case_id
        assert store.scopes_by_case.get(r.case_id), r.case_id


def test_snapshot_indexes_are_in_reported_order(store: DataStore) -> None:
    for rows in store.outcomes_by_delivery.values():
        assert [r.reported_on for r in rows] == sorted(r.reported_on for r in rows)


def _write_requests(path: Path, header: tuple[str, ...], row: list[str]) -> None:
    path.write_text(",".join(header) + "\n" + ",".join(row) + "\n", encoding="utf-8")


def test_request_header_must_match(tmp_path: Path) -> None:
    path = tmp_path / "r.csv"
    _write_requests(path, REQUEST_COLUMNS[:-1], ["x"] * 12)
    with pytest.raises(DataError, match="header"):
        load_requests(path, "scored")


def test_request_bad_objective_rejected(tmp_path: Path) -> None:
    path = tmp_path / "r.csv"
    row = ["c", "k", "q", "2026-01-01", "2026-01-02", "100", "maximize_vibes", "e", "", "", "m", "<=", "5"]
    _write_requests(path, REQUEST_COLUMNS, row)
    with pytest.raises(DataError, match="objective"):
        load_requests(path, "scored")


def test_request_bad_number_rejected(tmp_path: Path) -> None:
    path = tmp_path / "r.csv"
    row = ["c", "k", "q", "2026-01-01", "2026-01-02", "a lot", "net_value", "e", "", "", "m", "<=", "5"]
    _write_requests(path, REQUEST_COLUMNS, row)
    with pytest.raises(DataError, match="budget_usd"):
        load_requests(path, "scored")


# --- media (EC-MEDIA-01 to EC-MEDIA-03) ---

def test_split_media_path_keeps_card_order() -> None:
    assert split_media_path("") == ()
    assert split_media_path(None) == ()
    assert split_media_path("m/b-02.jpg\nm/a-01.jpg\n") == ("m/b-02.jpg", "m/a-01.jpg")


def test_classify_media(tmp_path: Path) -> None:
    for name in ("one.jpg", "two.png", "clip.mp4"):
        (tmp_path / name).write_bytes(b"x")
    assert classify_media((), tmp_path) is MediaType.TEXT
    assert classify_media(("one.jpg",), tmp_path) is MediaType.IMAGE
    assert classify_media(("clip.mp4",), tmp_path) is MediaType.VIDEO
    assert classify_media(("one.jpg", "two.png"), tmp_path) is MediaType.CAROUSEL
    assert classify_media(("one.jpg", "gone.jpg"), tmp_path) is MediaType.MISSING
    assert classify_media(("gone.mp4",), tmp_path) is MediaType.MISSING
    with pytest.raises(DataError, match="images only"):
        classify_media(("one.jpg", "clip.mp4"), tmp_path)


def test_media_path_cannot_escape_dataset(tmp_path: Path) -> None:
    with pytest.raises(DataError, match="outside"):
        resolve_media("../secrets.txt", tmp_path)


def test_dataset_media_types(store: DataStore) -> None:
    kinds = [c.media_type for c in store.creatives.values()]
    assert kinds.count(MediaType.TEXT) == 8
    assert kinds.count(MediaType.CAROUSEL) == 6
    assert MediaType.MISSING not in kinds
    con = _connect(DATASET_DIR / "ads.sqlite")
    raw = {row["ad_id"]: row["media_path"] for row in con.execute("SELECT ad_id, media_path FROM ads")}
    con.close()
    for c in store.creatives.values():
        assert list(c.media_paths) == [p for p in raw[c.ad_id].splitlines() if p.strip()]  # order kept
        if c.media_type is MediaType.CAROUSEL:
            assert len(c.media_paths) > 1
        for rel in c.media_paths:
            assert store.media_file(rel).is_file()


def test_id_key_is_natural() -> None:
    assert sorted(["scope_110", "scope_29", "scope_3"], key=id_key) == ["scope_3", "scope_29", "scope_110"]
