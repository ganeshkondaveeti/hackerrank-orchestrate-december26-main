"""Read-only dataset access for the evaluator.

Snapshots, limits and metric inputs come from SQL against the sqlite files opened
with ``mode=ro``. This module does not use the agent's data layer.
"""

from __future__ import annotations

import csv
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path


_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})
VIDEO_SUFFIXES = frozenset({".mp4", ".mov", ".m4v", ".webm"})

_TABLES = (
    ("scopes", "case_scopes.sqlite", "case_scopes"),
    ("ads", "ads.sqlite", "ads"),
    ("deliveries", "delivery_report.sqlite", "delivery_report"),
    ("outcomes", "outcome_reports.sqlite", "outcome_reports"),
    ("secondary", "secondary_reports.sqlite", "secondary_reports"),
    ("limits", "ad_limits.sqlite", "ad_limits"),
    ("arms", "ab_tests.sqlite", "ab_tests"),
    ("segments", "video_segment_metrics.sqlite", "video_segment_metrics"),
)

# Latest visible snapshot. ``order`` is DESC for the real rule and ASC for the seeded bug.
LATEST_OUTCOME_SQL = """
SELECT report_id, delivery_id, event, stage, count, reported_on, settles_on, measurement_definition
FROM (
    SELECT o.*,
           ROW_NUMBER() OVER (
               PARTITION BY delivery_id, event
               ORDER BY reported_on {order}, report_id {order}
           ) AS rn
    FROM outcomes.outcome_reports AS o
    WHERE o.reported_on <= ?
) ranked
WHERE rn = 1
"""

LATEST_SECONDARY_SQL = """
SELECT report_id, delivery_id, metric, numerator, denominator, window_days, reported_on, settles_on
FROM (
    SELECT s.*,
           ROW_NUMBER() OVER (
               PARTITION BY delivery_id, metric
               ORDER BY reported_on {order}, report_id {order}
           ) AS rn
    FROM secondary.secondary_reports AS s
    WHERE s.reported_on <= ?
) ranked
WHERE rn = 1
"""

CURRENT_LIMIT_SQL = """
SELECT limit_id, scope_id, ad_id, max_spend_usd, remaining_capacity, effective_on, reported_on, reason
FROM limits.ad_limits
WHERE scope_id = ? AND ad_id = ? AND reported_on <= ? AND effective_on <= ?
ORDER BY effective_on DESC, reported_on DESC, limit_id DESC
LIMIT 1
"""

# Seeded bug: latest reported_on, ignoring whether the limit is in effect yet.
REPORTED_LIMIT_SQL = """
SELECT limit_id, scope_id, ad_id, max_spend_usd, remaining_capacity, effective_on, reported_on, reason
FROM limits.ad_limits
WHERE scope_id = ? AND ad_id = ? AND reported_on <= ?
ORDER BY reported_on DESC, limit_id DESC
LIMIT 1
"""


def _parse_date(value: object) -> date | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if not _DATE_RE.fullmatch(text):
        raise ValueError(f"bad date {value!r}")
    return date.fromisoformat(text)


def _opt_float(value: str) -> float | None:
    text = (value or "").strip()
    if not text:
        return None
    return float(text)


@dataclass(frozen=True)
class Request:
    case_id: str
    campaign_id: str
    question: str
    as_of: date
    decision_deadline: date
    budget_usd: float
    objective: str
    success_event: str
    outcome_value_usd: float | None
    incentive_cost_usd: float | None
    secondary_metric: str
    secondary_operator: str
    secondary_limit_pct: float


@dataclass(frozen=True)
class Brief:
    campaign_id: str
    brand: str
    headline: str
    about: str
    primary_metric_text: str
    qualifying_outcome: str
    total_budget_usd: float
    testing_allowance_usd: float
    decision_deadline_text: str


class Catalog:
    """One attached read-only view of the dataset, plus the request file under evaluation."""

    def __init__(self, dataset: Path, requests_csv: Path) -> None:
        self.dataset = Path(dataset)
        self.requests_csv = Path(requests_csv)
        # URI mode so ATTACH can open each file read-only.
        self.con = sqlite3.connect("file::memory:", uri=True)
        self.con.row_factory = sqlite3.Row
        for schema, filename, _table in _TABLES:
            path = self.dataset / filename
            if not path.is_file():
                raise FileNotFoundError(path)
            uri = path.resolve().as_uri() + "?mode=ro"
            self.con.execute(f"ATTACH DATABASE '{uri}' AS {schema}")
        self.requests = _load_requests(self.requests_csv)
        self.briefs = _load_briefs(self.dataset / "campaign_briefs")
        self._scope_rows = {
            row["scope_id"]: dict(row) for row in self.con.execute("SELECT * FROM scopes.case_scopes")
        }
        self._ad_rows = {row["ad_id"]: dict(row) for row in self.con.execute("SELECT * FROM ads.ads")}
        self._delivery_rows = {
            row["delivery_id"]: dict(row) for row in self.con.execute("SELECT * FROM deliveries.delivery_report")
        }
        self._outcome_rows = {
            row["report_id"]: dict(row) for row in self.con.execute("SELECT * FROM outcomes.outcome_reports")
        }
        self._secondary_rows = {
            row["report_id"]: dict(row) for row in self.con.execute("SELECT * FROM secondary.secondary_reports")
        }
        self._limit_rows = {
            row["limit_id"]: dict(row) for row in self.con.execute("SELECT * FROM limits.ad_limits")
        }
        self._arm_rows = list(self.con.execute("SELECT * FROM arms.ab_tests"))
        self._segment_rows = {
            row["segment_report_id"]: dict(row)
            for row in self.con.execute("SELECT * FROM segments.video_segment_metrics")
        }
        self._scopes_by_case: dict[str, list[dict]] = defaultdict(list)
        for scope in self._scope_rows.values():
            if scope["case_id"]:
                self._scopes_by_case[scope["case_id"]].append(scope)
        self._arms_by_comparison: dict[str, list[sqlite3.Row]] = defaultdict(list)
        self._arms_by_delivery: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for arm in self._arm_rows:
            self._arms_by_comparison[arm["comparison_id"]].append(arm)
            self._arms_by_delivery[arm["delivery_id"]].append(arm)

    def close(self) -> None:
        self.con.close()

    def request(self, case_id: str) -> Request:
        try:
            return self.requests[case_id]
        except KeyError:
            raise KeyError(f"request {case_id} is not in {self.requests_csv.name}") from None

    def scopes_for(self, case_id: str) -> list[dict]:
        return list(self._scopes_by_case.get(case_id, ()))

    def ad(self, ad_id: str) -> dict | None:
        return self._ad_rows.get(ad_id)

    def delivery(self, delivery_id: str) -> dict | None:
        return self._delivery_rows.get(delivery_id)

    def outcome(self, report_id: str) -> dict | None:
        return self._outcome_rows.get(report_id)

    def secondary(self, report_id: str) -> dict | None:
        return self._secondary_rows.get(report_id)

    def limit(self, limit_id: str) -> dict | None:
        return self._limit_rows.get(limit_id)

    def segment(self, segment_id: str) -> dict | None:
        return self._segment_rows.get(segment_id)

    def comparison_arms(self, comparison_id: str) -> list[sqlite3.Row]:
        return list(self._arms_by_comparison.get(comparison_id, ()))

    def arm(self, arm_id: str) -> sqlite3.Row | None:
        for row in self._arm_rows:
            if row["arm_id"] == arm_id:
                return row
        return None

    def media_kind(self, ad_id: str) -> str:
        """text, image, carousel, video, missing, or unknown when the ad does not exist."""
        ad = self.ad(ad_id)
        if ad is None:
            return "unknown"
        paths = tuple(line.strip() for line in (ad.get("media_path") or "").splitlines() if line.strip())
        if not paths:
            return "text"
        kinds = []
        for relative in paths:
            path = (self.dataset / relative).resolve()
            if not path.is_file():
                return "missing"
            suffix = path.suffix.lower()
            if suffix in IMAGE_SUFFIXES:
                kinds.append("image")
            elif suffix in VIDEO_SUFFIXES:
                kinds.append("video")
            else:
                return "unknown"
        if len(kinds) > 1 and all(kind == "image" for kind in kinds):
            return "carousel"
        if len(set(kinds)) == 1:
            return kinds[0]
        return "unknown"

    def card_count(self, ad_id: str) -> int:
        ad = self.ad(ad_id)
        if ad is None:
            return 0
        return len(tuple(line.strip() for line in (ad.get("media_path") or "").splitlines() if line.strip()))

    def visible_deliveries(self, case_id: str, as_of: date) -> list[dict]:
        """Client-scope deliveries on or before the cutoff. SQL join, no agent code."""
        rows = self.con.execute(
            """
            SELECT d.*
            FROM deliveries.delivery_report AS d
            JOIN scopes.case_scopes AS s ON s.scope_id = d.scope_id
            WHERE s.case_id = ? AND d.delivery_date <= ?
            ORDER BY d.delivery_id
            """,
            (case_id, as_of.isoformat()),
        )
        return [dict(row) for row in rows]

    def latest_outcomes(self, as_of: date, *, earliest: bool = False) -> list[dict]:
        sql = LATEST_OUTCOME_SQL.format(order="ASC" if earliest else "DESC")
        return [dict(row) for row in self.con.execute(sql, (as_of.isoformat(),))]

    def latest_secondary(self, as_of: date, *, earliest: bool = False) -> list[dict]:
        sql = LATEST_SECONDARY_SQL.format(order="ASC" if earliest else "DESC")
        return [dict(row) for row in self.con.execute(sql, (as_of.isoformat(),))]

    def current_limit(self, scope_id: str, ad_id: str, as_of: date, *, ignore_effective: bool = False) -> dict | None:
        if ignore_effective:
            row = self.con.execute(REPORTED_LIMIT_SQL, (scope_id, ad_id, as_of.isoformat())).fetchone()
        else:
            row = self.con.execute(
                CURRENT_LIMIT_SQL, (scope_id, ad_id, as_of.isoformat(), as_of.isoformat())
            ).fetchone()
        return dict(row) if row else None

    def visible_limits(self, scope_id: str, ad_id: str, as_of: date) -> list[dict]:
        rows = self.con.execute(
            """
            SELECT * FROM limits.ad_limits
            WHERE scope_id = ? AND ad_id = ? AND reported_on <= ?
            ORDER BY effective_on, reported_on, limit_id
            """,
            (scope_id, ad_id, as_of.isoformat()),
        )
        return [dict(row) for row in rows]

    def peer_ad_ids(self, campaign_id: str) -> set[str]:
        return {
            row["ad_id"]
            for row in self._ad_rows.values()
            if row["campaign_id"] == campaign_id and row["ad_source"] == "peer"
        }

    def campaign_ad_ids(self, campaign_id: str) -> set[str]:
        return {
            row["ad_id"]
            for row in self._ad_rows.values()
            if row["campaign_id"] == campaign_id and row["ad_source"] == "campaign"
        }


def _load_requests(path: Path) -> dict[str, Request]:
    out: dict[str, Request] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            req = Request(
                case_id=row["case_id"].strip(),
                campaign_id=row["campaign_id"].strip(),
                question=row["question"],
                as_of=_parse_date(row["as_of"]),  # type: ignore[arg-type]
                decision_deadline=_parse_date(row["decision_deadline"]),  # type: ignore[arg-type]
                budget_usd=float(row["budget_usd"]),
                objective=row["objective"].strip(),
                success_event=row["success_event"].strip(),
                outcome_value_usd=_opt_float(row["outcome_value_usd"]),
                incentive_cost_usd=_opt_float(row["incentive_cost_usd"]),
                secondary_metric=row["secondary_metric"].strip(),
                secondary_operator=row["secondary_operator"].strip(),
                secondary_limit_pct=float(row["secondary_limit_pct"]),
            )
            out[req.case_id] = req
    return out


_TITLE_RE = re.compile(r"^#\s+(?P<title>.+?)\s*$", re.MULTILINE)
_SECTION_RE = re.compile(r"^##\s+(?P<title>.+?)\s*$", re.MULTILINE)
_FIELD_RE = re.compile(r"^\s*[-*]\s+\*\*(?P<label>[^*]+?)\*\*\s*:?\s*(?P<value>.*?)\s*$", re.MULTILINE)
_CODE_RE = re.compile(r"`(?P<value>[^`]+)`")
_MONEY_RE = re.compile(r"(?:USD|US\$|\$)\s*(?P<amount>\d[\d,]*(?:\.\d+)?)")


def _load_briefs(folder: Path) -> dict[str, Brief]:
    out: dict[str, Brief] = {}
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title_match = _TITLE_RE.search(text)
        title = title_match.group("title") if title_match else ""
        brand, _sep, headline = title.partition(" · ")
        if not headline:
            brand, headline = title, ""
        fields: dict[str, str] = {}
        for match in _FIELD_RE.finditer(text):
            fields[match.group("label").strip().lower()] = match.group("value").strip()
        campaign = fields.get("campaign id", "")
        code = _CODE_RE.search(campaign)
        campaign_id = code.group("value") if code else campaign.strip("` ")
        if not campaign_id:
            continue
        heads = list(_SECTION_RE.finditer(text))
        sections: dict[str, str] = {}
        for index, head in enumerate(heads):
            end = heads[index + 1].start() if index + 1 < len(heads) else len(text)
            sections[head.group("title").strip().lower()] = text[head.end():end].strip()
        about = sections.get("what the campaign is about", "")

        def money(label: str) -> float:
            match = _MONEY_RE.search(fields.get(label, ""))
            return float(match.group("amount").replace(",", "")) if match else 0.0

        out[campaign_id] = Brief(
            campaign_id=campaign_id,
            brand=brand.strip(),
            headline=headline.strip(),
            about=about,
            primary_metric_text=fields.get("primary metric", ""),
            qualifying_outcome=fields.get("qualifying outcome", ""),
            total_budget_usd=money("total budget"),
            testing_allowance_usd=money("testing allowance"),
            decision_deadline_text=fields.get("decision deadline", ""),
        )
    return out
