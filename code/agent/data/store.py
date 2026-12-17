"""Read-only access to the whole dataset.

``DataStore`` loads every table, both request files and the briefs once, into frozen models
with lookup indexes. It applies **no** cutoff: that is ``AsOfView``'s job, and every tool
goes through a view. Nothing here writes to the dataset folder.

- SQLite files are opened with ``mode=ro`` and closed after loading.
- Dates are parsed once. Anything other than ``YYYY-MM-DD`` raises ``DataError`` (EC-ASOF-09).
- ``media_path`` is split on newlines into an ordered list of files, and each ad gets a
  media type: text, image, carousel, video or missing (EC-MEDIA-01 to EC-MEDIA-03).
"""

from __future__ import annotations

import csv
import re
import sqlite3
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from datetime import date
from pathlib import Path
from types import MappingProxyType
from typing import Any, TypeVar

from pydantic import ValidationError

from agent.data.briefs import load_briefs
from agent.models import (
    AbArm, AdLimit, Brief, Creative, Delivery, MediaType, OutcomeReport, Request,
    RequestSet, Scope, SecondaryReport, VideoSegment,
)


class DataError(ValueError):
    """The dataset holds a value the data layer refuses to guess about."""


REQUEST_FILES: Mapping[RequestSet, str] = {
    "scored": "marketing_requests.csv",
    "sample": "sample_marketing_requests.csv",
}
REQUEST_COLUMNS = (
    "case_id", "campaign_id", "question", "as_of", "decision_deadline", "budget_usd",
    "objective", "success_event", "outcome_value_usd", "incentive_cost_usd",
    "secondary_metric", "secondary_operator", "secondary_limit_pct",
)
BRIEF_FOLDER = "campaign_briefs"

IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})
VIDEO_SUFFIXES = frozenset({".mp4", ".mov", ".m4v", ".webm"})

_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_ID_SPLIT_RE = re.compile(r"(\d+)")

M = TypeVar("M")


def parse_date(value: Any, where: str) -> date:
    """Parse a strict ISO ``YYYY-MM-DD`` string. Anything else raises ``DataError``."""
    if isinstance(value, str) and _DATE_RE.fullmatch(value.strip()):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            pass
    raise DataError(f"{where}: bad date {value!r}; expected YYYY-MM-DD")


def parse_optional_date(value: Any, where: str) -> date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return parse_date(value, where)


def id_key(value: str) -> tuple[Any, ...]:
    """Natural sort key, so that ``x_9`` sorts before ``x_10``."""
    return tuple(int(part) if part.isdigit() else part for part in _ID_SPLIT_RE.split(value))


def split_media_path(raw: str | None) -> tuple[str, ...]:
    """Split ``media_path`` on newlines into an ordered tuple; empty means a text-only ad."""
    if not raw:
        return ()
    return tuple(line.strip() for line in raw.splitlines() if line.strip())


def classify_media(paths: tuple[str, ...], dataset_dir: Path) -> MediaType:
    """Media type for an ad's files (EC-MEDIA-01 to EC-MEDIA-03).

    A listed file that is not on disk makes the whole ad ``missing``. An unknown suffix, or a
    carousel that mixes video with images, raises ``DataError``.
    """
    if not paths:
        return MediaType.TEXT
    files = [resolve_media(p, dataset_dir) for p in paths]
    if not all(f.is_file() for f in files):
        return MediaType.MISSING
    kinds = []
    for f in files:
        suffix = f.suffix.lower()
        if suffix in IMAGE_SUFFIXES:
            kinds.append(MediaType.IMAGE)
        elif suffix in VIDEO_SUFFIXES:
            kinds.append(MediaType.VIDEO)
        else:
            raise DataError(f"media file {f.name!r}: unknown type {suffix!r}")
    if len(kinds) == 1:
        return kinds[0]
    if all(k is MediaType.IMAGE for k in kinds):
        return MediaType.CAROUSEL
    raise DataError(f"media {paths!r}: a carousel may hold images only")


def resolve_media(relative: str, dataset_dir: Path) -> Path:
    """Absolute path of a media file. A path that leaves the dataset folder raises."""
    root = dataset_dir.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise DataError(f"media path {relative!r} points outside the dataset folder")
    return path


def _connect(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise DataError(f"missing dataset file: {path}")
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _read_table(dataset_dir: Path, table: str) -> list[dict[str, Any]]:
    con = _connect(dataset_dir / f"{table}.sqlite")
    try:
        return [dict(row) for row in con.execute(f'SELECT * FROM "{table}"')]  # noqa: S608
    finally:
        con.close()


def _build(model: Callable[..., M], rows: Iterable[dict[str, Any]], table: str, key: str,
           dates: tuple[str, ...] = (), optional_dates: tuple[str, ...] = ()) -> list[M]:
    out: list[M] = []
    for row in rows:
        where = f"{table} {row.get(key)!r}"
        for col in dates:
            row[col] = parse_date(row[col], f"{where}.{col}")
        for col in optional_dates:
            row[col] = parse_optional_date(row[col], f"{where}.{col}")
        try:
            out.append(model(**row))
        except ValidationError as exc:
            raise DataError(f"{where}: {exc}") from None
    return out


def _index(items: Iterable[M], key: Callable[[M], str | None],
           order: Callable[[M], Any]) -> Mapping[str, tuple[M, ...]]:
    groups: dict[str, list[M]] = defaultdict(list)
    for item in items:
        k = key(item)
        if k is not None:
            groups[k].append(item)
    return MappingProxyType({k: tuple(sorted(v, key=order)) for k, v in groups.items()})


def _unique(items: Iterable[M], key: Callable[[M], str], what: str) -> Mapping[str, M]:
    out: dict[str, M] = {}
    for item in items:
        k = key(item)
        if k in out:
            raise DataError(f"duplicate {what} {k!r}")
        out[k] = item
    return MappingProxyType(out)


def _optional_float(value: str, where: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        raise DataError(f"{where}: not a number: {value!r}") from None


def load_requests(path: Path, request_set: RequestSet) -> list[Request]:
    if not path.is_file():
        raise DataError(f"missing request file: {path}")
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != REQUEST_COLUMNS:
            raise DataError(f"{path.name}: header {reader.fieldnames} != {list(REQUEST_COLUMNS)}")
        out = []
        for line, row in enumerate(reader, start=2):
            where = f"{path.name} line {line} ({row.get('case_id')!r})"
            try:
                out.append(Request(
                    case_id=row["case_id"].strip(),
                    campaign_id=row["campaign_id"].strip(),
                    question=row["question"],
                    as_of=parse_date(row["as_of"], f"{where}.as_of"),
                    decision_deadline=parse_date(row["decision_deadline"], f"{where}.decision_deadline"),
                    budget_usd=_optional_float(row["budget_usd"], f"{where}.budget_usd"),
                    objective=row["objective"].strip(),
                    success_event=row["success_event"].strip(),
                    outcome_value_usd=_optional_float(row["outcome_value_usd"], f"{where}.outcome_value_usd"),
                    incentive_cost_usd=_optional_float(row["incentive_cost_usd"], f"{where}.incentive_cost_usd"),
                    secondary_metric=row["secondary_metric"].strip(),
                    secondary_operator=row["secondary_operator"].strip(),
                    secondary_limit_pct=_optional_float(row["secondary_limit_pct"], f"{where}.secondary_limit_pct"),
                    request_set=request_set,
                ))
            except ValidationError as exc:
                raise DataError(f"{where}: {exc}") from None
    return out


class DataStore:
    """Every record in the dataset, loaded once. Read-only; no cutoff applied."""

    def __init__(self, dataset_dir: Path) -> None:
        self.dataset_dir = Path(dataset_dir).resolve()
        if not self.dataset_dir.is_dir():
            raise DataError(f"dataset folder not found: {self.dataset_dir}")
        d = self.dataset_dir

        requests: list[Request] = []
        for request_set, name in REQUEST_FILES.items():
            requests.extend(load_requests(d / name, request_set))
        self.requests: Mapping[str, Request] = _unique(requests, lambda r: r.case_id, "case_id")

        self.briefs: Mapping[str, Brief] = MappingProxyType(load_briefs(d / BRIEF_FOLDER))

        scopes = _build(Scope, _read_table(d, "case_scopes"), "case_scopes", "scope_id")
        self.scopes: Mapping[str, Scope] = _unique(scopes, lambda s: s.scope_id, "scope_id")

        ad_rows = _read_table(d, "ads")
        for row in ad_rows:
            row["media_paths"] = split_media_path(row.pop("media_path"))
            row["media_type"] = classify_media(row["media_paths"], d)
        creatives = _build(Creative, ad_rows, "ads", "ad_id")
        self.creatives: Mapping[str, Creative] = _unique(creatives, lambda c: c.ad_id, "ad_id")

        deliveries = _build(Delivery, _read_table(d, "delivery_report"), "delivery_report",
                            "delivery_id", dates=("delivery_date",))
        self.deliveries: Mapping[str, Delivery] = _unique(deliveries, lambda x: x.delivery_id, "delivery_id")

        outcomes = _build(OutcomeReport, _read_table(d, "outcome_reports"), "outcome_reports",
                          "report_id", dates=("reported_on",), optional_dates=("settles_on",))
        secondary = _build(SecondaryReport, _read_table(d, "secondary_reports"), "secondary_reports",
                           "report_id", dates=("reported_on",), optional_dates=("settles_on",))
        limits = _build(AdLimit, _read_table(d, "ad_limits"), "ad_limits", "limit_id",
                        dates=("effective_on", "reported_on"))
        arms = _build(AbArm, _read_table(d, "ab_tests"), "ab_tests", "comparison_id", dates=("reported_on",))
        segments = _build(VideoSegment, _read_table(d, "video_segment_metrics"), "video_segment_metrics",
                          "segment_report_id", dates=("reported_on",))
        for what, items, key in (("outcome report_id", outcomes, lambda r: r.report_id),
                                 ("secondary report_id", secondary, lambda r: r.report_id),
                                 ("limit_id", limits, lambda r: r.limit_id),
                                 ("segment_report_id", segments, lambda r: r.segment_report_id),
                                 ("A/B arm", arms, lambda r: f"{r.comparison_id}/{r.arm_id}/{r.delivery_id}")):
            _unique(items, key, what)

        self._check_references(deliveries, outcomes, secondary, limits, arms, segments)

        # Indexes. Tuples are ordered so that every lookup is deterministic.
        self.scopes_by_case = _index(scopes, lambda s: s.case_id, lambda s: id_key(s.scope_id))
        self.peer_ads_by_campaign = _index(
            (c for c in creatives if c.ad_source == "peer"), lambda c: c.campaign_id, lambda c: id_key(c.ad_id))
        self.deliveries_by_scope = _index(deliveries, lambda x: x.scope_id, lambda x: id_key(x.delivery_id))
        self.deliveries_by_ad = _index(deliveries, lambda x: x.ad_id, lambda x: id_key(x.delivery_id))
        self.outcomes_by_delivery = _index(
            outcomes, lambda r: r.delivery_id, lambda r: (r.reported_on, id_key(r.report_id)))
        self.secondary_by_delivery = _index(
            secondary, lambda r: r.delivery_id, lambda r: (r.reported_on, id_key(r.report_id)))
        self.limits_by_scope = _index(
            limits, lambda r: r.scope_id, lambda r: (id_key(r.ad_id), r.effective_on, r.reported_on, id_key(r.limit_id)))
        arm_order = lambda r: (id_key(r.comparison_id), id_key(r.arm_id), id_key(r.delivery_id))  # noqa: E731
        self.arms_by_comparison = _index(arms, lambda r: r.comparison_id, arm_order)
        self.arms_by_delivery = _index(arms, lambda r: r.delivery_id, arm_order)
        self.segments_by_delivery = _index(
            segments, lambda r: r.delivery_id, lambda r: (r.segment_start_ms, r.segment_end_ms, id_key(r.segment_report_id)))

    def _check_references(self, deliveries, outcomes, secondary, limits, arms, segments) -> None:
        """Every foreign key must resolve, or a lookup would silently drop records."""
        problems: list[str] = []

        def need(kind: str, value: str, pool: Mapping[str, Any], owner: str) -> None:
            if value not in pool:
                problems.append(f"{owner}: unknown {kind} {value!r}")

        for x in deliveries:
            need("scope_id", x.scope_id, self.scopes, x.delivery_id)
            need("ad_id", x.ad_id, self.creatives, x.delivery_id)
        for r in (*outcomes, *secondary):
            need("delivery_id", r.delivery_id, self.deliveries, r.report_id)
        for r in limits:
            need("scope_id", r.scope_id, self.scopes, r.limit_id)
            need("ad_id", r.ad_id, self.creatives, r.limit_id)
        for r in arms:
            need("delivery_id", r.delivery_id, self.deliveries, f"{r.comparison_id}/{r.arm_id}")
        for r in segments:
            need("delivery_id", r.delivery_id, self.deliveries, r.segment_report_id)
        for r in self.requests.values():
            need("campaign_id brief", r.campaign_id, self.briefs, r.case_id)
        if problems:
            shown = "\n".join(problems[:20])
            raise DataError(f"{len(problems)} broken references, first ones:\n{shown}")

    @classmethod
    def from_settings(cls, settings: Any) -> DataStore:
        return cls(settings.paths.dataset)

    def media_file(self, relative: str) -> Path:
        return resolve_media(relative, self.dataset_dir)
