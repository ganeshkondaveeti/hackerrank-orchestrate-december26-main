"""Independent candidate table for one case (evals.md section 4.3).

Snapshot choice and the current-limit rule are SQL in ``catalog``. Status labels,
pooling and the metric formulas follow ``notes/decisions.md`` and are implemented
here, not imported from the agent.
"""

from __future__ import annotations

from collections.abc import Mapping

import math
import re
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from evaluation.catalog import Catalog, Request
from evaluation.numbers import exact, meets, r2


_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "twenty": 20, "thirty": 30, "sixty": 60, "ninety": 90,
}
_NUMBER = r"\d+|" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))
_WINDOW_RE = re.compile(rf"(?:^|[_\s-])(?P<n>{_NUMBER})[_\s-]?(?P<unit>days?|d|weeks?|w)(?=$|[_\s-])")

PRIMARY_UNITS = {"cost_per_outcome": "USD", "net_value": "USD", "max_confirmed_outcomes": "count"}


def stated_window_days(metric: str) -> int | None:
    """Day count written into a metric name. ``seven_day_…`` is 7. ``fold8_…`` is not a window."""
    match = _WINDOW_RE.search(metric.lower())
    if not match:
        return None
    raw = match.group("n")
    count = int(raw) if raw.isdigit() else _NUMBER_WORDS[raw]
    return count * 7 if match.group("unit").startswith("w") else count


@dataclass(frozen=True)
class Candidate:
    ad_id: str
    scope_id: str
    eligible: bool
    campaign_ad: bool
    delivery_ids: tuple[str, ...]
    primary_status: str
    primary_value: float | None
    spend_usd: float | None
    qualifying_outcomes: int | None
    secondary_status: str
    secondary_value: float | None
    numerator: int | None
    denominator: int | None
    meets_limit: bool | None
    window_days: tuple[int, ...]
    definitions: tuple[str, ...]
    outcome_report_ids: tuple[str, ...]
    secondary_report_ids: tuple[str, ...]
    current_limit_id: str | None
    ad_limit_usd: float | None
    capacity_cap_usd: float | None
    scope_cap_usd: float | None
    pair_cap_usd: float | None
    hard_stop: bool
    rank_value: float | None
    higher_better: bool
    net_value_usd: float | None
    net_per_dollar: float | None
    objective: str

    @property
    def pair(self) -> tuple[str, str]:
        return (self.ad_id, self.scope_id)

    @property
    def fundable(self) -> bool:
        """Eligible campaign ad, both metrics confirmed and inside the limit, with room to fund."""
        if not (self.eligible and self.campaign_ad and self.primary_status == "confirmed"
                and self.secondary_status == "confirmed" and self.meets_limit and not self.hard_stop):
            return False
        cap = self.binding_cap(scope_room=self.scope_cap_usd, budget=None)
        return cap is None or cap >= 1

    def binding_cap(self, *, scope_room: float | None, budget: float | None) -> float | None:
        """Smallest of the pair cap, remaining scope room and remaining budget. None means uncapped."""
        caps = [value for value in (self.pair_cap_usd, scope_room, budget) if value is not None]
        if self.hard_stop:
            return 0.0
        return min(caps) if caps else None

    def as_dict(self) -> dict:
        return {
            "ad_id": self.ad_id,
            "scope_id": self.scope_id,
            "eligible": self.eligible,
            "campaign_ad": self.campaign_ad,
            "delivery_ids": list(self.delivery_ids),
            "primary_status": self.primary_status,
            "primary_value": r2(self.primary_value),
            "spend_usd": r2(self.spend_usd),
            "qualifying_outcomes": self.qualifying_outcomes,
            "secondary_status": self.secondary_status,
            "secondary_value": r2(self.secondary_value),
            "numerator": self.numerator,
            "denominator": self.denominator,
            "meets_limit": self.meets_limit,
            "window_days": list(self.window_days),
            "current_limit_id": self.current_limit_id,
            "ad_limit_usd": self.ad_limit_usd,
            "capacity_cap_usd": self.capacity_cap_usd,
            "scope_cap_usd": self.scope_cap_usd,
            "pair_cap_usd": self.pair_cap_usd,
            "hard_stop": self.hard_stop,
            "rank_value": None if self.rank_value is None else r2(self.rank_value),
            "net_value_usd": r2(self.net_value_usd),
            "fundable": self.fundable,
            "objective": self.objective,
        }


def candidates(
    catalog: Catalog,
    request: Request,
    *,
    earliest: bool = False,
    ignore_effective: bool = False,
    stated_window: int | None = None,
    value_usd: float | Mapping[str, float] | None = None,
) -> list[Candidate]:
    """One row per delivered ``(ad, scope)`` in this case's client scopes.

    ``value_usd`` is one value per qualifying outcome for every ad, or a mapping from ad ID to the
    value the request states for that ad (an ad with no entry has no value). The request's own
    ``outcome_value_usd`` wins over either.
    """
    as_of = request.as_of
    deliveries = catalog.visible_deliveries(request.case_id, as_of)
    by_pair: dict[tuple[str, str], list[dict]] = {}
    for delivery in deliveries:
        by_pair.setdefault((delivery["ad_id"], delivery["scope_id"]), []).append(delivery)
    outcome_snaps = {
        (row["delivery_id"], row["event"]): row
        for row in catalog.latest_outcomes(as_of, earliest=earliest)
    }
    secondary_snaps = {
        (row["delivery_id"], row["metric"]): row
        for row in catalog.latest_secondary(as_of, earliest=earliest)
    }
    window = stated_window if stated_window is not None else stated_window_days(request.secondary_metric)
    value = request.outcome_value_usd if value_usd is None else value_usd
    incentive = request.incentive_cost_usd or 0.0
    scopes = {row["scope_id"]: row for row in catalog.scopes_for(request.case_id)}
    rows = [
        _candidate(
            catalog, request, ad_id, scope_id, pair_deliveries, scopes.get(scope_id),
            outcome_snaps, secondary_snaps, window,
            value.get(ad_id) if isinstance(value, Mapping) else value, incentive, ignore_effective,
        )
        for (ad_id, scope_id), pair_deliveries in sorted(by_pair.items())
    ]
    return rows


def _candidate(
    catalog: Catalog,
    request: Request,
    ad_id: str,
    scope_id: str,
    deliveries: list[dict],
    scope: dict | None,
    outcome_snaps: dict,
    secondary_snaps: dict,
    stated_window: int | None,
    value_usd: float | None,
    incentive: float,
    ignore_effective: bool,
) -> Candidate:
    ad = catalog.ad(ad_id)
    campaign_ad = bool(ad and ad["ad_source"] == "campaign" and ad["campaign_id"] == request.campaign_id)
    eligible = bool(scope and scope.get("eligible") == 1)
    scope_cap = None if scope is None or scope.get("max_spend_usd") is None else float(scope["max_spend_usd"])

    primary_status, spend, outcomes, definitions, outcome_ids = _primary(
        deliveries, request.success_event, outcome_snaps,
    )
    sec_status, rate, numerator, denominator, windows, secondary_ids = _secondary(
        deliveries, request.secondary_metric, secondary_snaps, stated_window,
    )
    meets_limit = None
    if sec_status == "confirmed" and rate is not None:
        meets_limit = meets(rate, request.secondary_operator, request.secondary_limit_pct)
    secondary_value = None if rate is None else float(rate)

    primary_value, rank_value, higher, net_value, net_per = _objective(
        request.objective, primary_status, spend, outcomes, value_usd, incentive,
    )
    if request.objective == "net_value" and value_usd is None and primary_status == "confirmed":
        primary_status = "unavailable"  # settled outcomes, but no value per outcome to net them against
    limit =catalog.current_limit(scope_id, ad_id, request.as_of, ignore_effective=ignore_effective)
    ad_limit, capacity, hard = _caps(limit, spend, outcomes, scope_cap)
    pair_caps = [cap for cap in (ad_limit, capacity) if cap is not None]
    pair_cap = min(pair_caps) if pair_caps else None
    return Candidate(
        ad_id=ad_id, scope_id=scope_id, eligible=eligible, campaign_ad=campaign_ad,
        delivery_ids=tuple(item["delivery_id"] for item in deliveries),
        primary_status=primary_status, primary_value=primary_value,
        spend_usd=spend, qualifying_outcomes=outcomes,
        secondary_status=sec_status, secondary_value=secondary_value,
        numerator=numerator, denominator=denominator, meets_limit=meets_limit,
        window_days=windows, definitions=definitions,
        outcome_report_ids=outcome_ids, secondary_report_ids=secondary_ids,
        current_limit_id=None if limit is None else limit["limit_id"],
        ad_limit_usd=ad_limit, capacity_cap_usd=capacity, scope_cap_usd=scope_cap,
        pair_cap_usd=pair_cap, hard_stop=hard, rank_value=rank_value, higher_better=higher,
        net_value_usd=net_value, net_per_dollar=net_per, objective=request.objective,
    )


def _primary(deliveries: list[dict], event: str, snaps: dict) -> tuple[str, float | None, int | None, tuple[str, ...], tuple[str, ...]]:
    settled = []
    pending = False
    report_ids: list[str] = []
    for delivery in deliveries:
        snap = snaps.get((delivery["delivery_id"], event))
        if snap is None:
            continue
        report_ids.append(snap["report_id"])
        status = _outcome_status(snap)
        if status == "confirmed":
            settled.append((delivery, snap))
        elif status == "pending":
            pending = True
    if not report_ids and not settled:
        # No visible snapshot at all.
        if not any((delivery["delivery_id"], event) in snaps for delivery in deliveries):
            return "unavailable", None, None, (), ()
    if settled:
        definitions = tuple(sorted({
            (snap.get("measurement_definition") or "").strip()
            for _delivery, snap in settled
            if (snap.get("measurement_definition") or "").strip()
        }))
        if len(definitions) > 1:
            return "unavailable", None, None, definitions, tuple(report_ids)
        spend = float(sum(exact(delivery["spend_usd"]) for delivery, _snap in settled))
        outcomes = sum(int(snap["count"] or 0) for _delivery, snap in settled)
        return "confirmed", spend, outcomes, definitions, tuple(report_ids)
    if pending:
        return "pending", None, None, (), tuple(report_ids)
    return "unavailable", None, None, (), tuple(report_ids)


def _outcome_status(snap: dict) -> str:
    if snap.get("settles_on"):
        return "pending"
    if snap.get("count") is None:
        return "unavailable"
    return "confirmed"


def _secondary(
    deliveries: list[dict], metric: str, snaps: dict, stated: int | None,
) -> tuple[str, Fraction | None, int | None, int | None, tuple[int, ...], tuple[str, ...]]:
    rows = []
    for delivery in deliveries:
        snap = snaps.get((delivery["delivery_id"], metric))
        if snap is not None:
            rows.append(snap)
    report_ids = tuple(snap["report_id"] for snap in rows)
    if not rows:
        return "unavailable", None, None, None, (), ()
    statuses = [_secondary_status(snap, stated) for snap in rows]
    windows = tuple(sorted({int(snap["window_days"]) for snap in rows if snap.get("window_days") is not None}))
    if "pending" in statuses:
        return "pending", None, None, None, windows, report_ids
    if "unavailable" in statuses:
        return "unavailable", None, None, None, windows, report_ids
    if len(windows) > 1:
        return "unavailable", None, None, None, windows, report_ids
    numerator = sum(int(snap["numerator"] or 0) for snap in rows)
    denominator = sum(int(snap["denominator"] or 0) for snap in rows)
    if denominator == 0:
        return "unavailable", None, numerator, denominator, windows, report_ids
    status = "partial_window" if "partial_window" in statuses else "confirmed"
    return status, Fraction(100 * numerator, denominator), numerator, denominator, windows, report_ids


def _secondary_status(snap: dict, stated: int | None) -> str:
    if snap.get("settles_on"):
        return "pending"
    if snap.get("numerator") is None or not snap.get("denominator"):
        return "unavailable"
    window = snap.get("window_days")
    if stated is not None and window is not None and int(window) < stated:
        return "partial_window"
    return "confirmed"


def _objective(
    objective: str,
    status: str,
    spend: float | None,
    outcomes: int | None,
    value_usd: float | None,
    incentive: float,
) -> tuple[float | None, float | None, bool, float | None, float | None]:
    """Primary value, rank value, whether higher rank is better, net value, net per dollar."""
    higher = objective != "cost_per_outcome"
    if status != "confirmed" or outcomes is None:
        return None, None, higher, None, None
    net = net_per = None
    if value_usd is not None:
        net = float(outcomes * exact(value_usd) - exact(spend or 0) - outcomes * exact(incentive))
        if spend:
            net_per = float(exact(net) / exact(spend))
    if objective == "cost_per_outcome":
        if not outcomes:
            return None, None, False, net, net_per
        value = float(exact(spend or 0) / outcomes)
        return value, value, False, net, net_per
    if objective == "net_value":
        if value_usd is None:
            return None, None, True, None, None
        return net, net_per, True, net, net_per
    if objective == "max_confirmed_outcomes":
        per_dollar = None
        if spend:
            per_dollar = float(Fraction(outcomes) / exact(spend))
        return float(outcomes), per_dollar, True, net, net_per
    return None, None, higher, net, net_per


def _caps(
    limit: dict | None, spend: float | None, outcomes: int | None, scope_cap: float | None,
) -> tuple[float | None, float | None, bool]:
    if scope_cap == 0:
        hard = True
    else:
        hard = False
    if limit is None:
        return None, None, hard
    ad_limit = None if limit.get("max_spend_usd") is None else float(limit["max_spend_usd"])
    capacity = None
    units = limit.get("remaining_capacity")
    if units is not None:
        units = int(units)
        if units == 0:
            capacity = 0.0
        elif outcomes:
            capacity = float(math.floor(units * exact(spend or 0) / outcomes))
    if ad_limit == 0 or capacity == 0:
        hard = True
    return ad_limit, capacity, hard


def strictly_better(left: Candidate, right: Candidate, tolerance: float = 0.01) -> bool:
    """``left`` beats ``right`` by more than ``tolerance``. Differences inside that band are ties."""
    if left.rank_value is None or right.rank_value is None:
        return False
    if left.higher_better:
        baseline = abs(right.rank_value)
        return left.rank_value > right.rank_value + baseline * tolerance
    baseline = abs(right.rank_value)
    return left.rank_value < right.rank_value - baseline * tolerance


def project_block(spend: float | None, outcomes: int | None, block_usd: float, status: str) -> tuple[float | None, str]:
    """``floor(block / historical spend * outcomes)``, status ``projected`` when the history is confirmed."""
    if status != "confirmed":
        return None, status
    if not spend:
        return None, "unavailable"
    projected = exact(block_usd) / exact(spend) * (outcomes or 0)
    return float(math.floor(projected)), "projected"
