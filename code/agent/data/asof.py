"""Cutoff-safe view of the dataset for one request (architecture §5.2).

Everything the agent's tools see goes through ``AsOfView``. It applies these rules:

1. **Visibility.** A record is visible when its date is on or before ``as_of`` (inclusive,
   EC-ASOF-05). The date is ``reported_on`` for reports, A/B arms, segments and limits, and
   ``delivery_date`` for deliveries. Hidden records behave as if they did not exist.
2. **Reach.** The view serves only this case's client scopes, deliveries in them, and the
   client campaign's peer ads with their deliveries. Anything else raises ``NotVisible``
   (EC-SCOPE-05, EC-SCOPE-07).
3. **Snapshots.** For each ``(delivery, event)`` and ``(delivery, metric)`` the latest visible
   snapshot is used (EC-ASOF-01). A pending latest snapshot stays pending even when an
   earlier one had a count (EC-ASOF-02).
4. **Status labels** for one delivery's snapshot. Pooling across deliveries is the
   calculator's job (P2).
5. **Limits (Q2).** See ``select_current_limit``.

The view records every source ID it returns in ``seen_ids``, so reconciliation and the
evidence checks can tell whether a cited ID was ever shown to the agent.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import date
from typing import TypeVar

from agent.data.store import DataStore, id_key
from agent.models import (
    AbArm, AdLimit, Brief, Creative, Delivery, LimitState, OutcomeReport, OutcomeSnapshot,
    Record, Request, Scope, SecondaryReport, SecondarySnapshot, Status, VideoSegment,
)


R = TypeVar("R", bound=Record)


class NotVisible(LookupError):
    """The ID is outside this case, belongs to another campaign, or is hidden by the cutoff."""


# --- Pure rules ----------------------------------------------------------------------------

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "twenty": 20, "thirty": 30, "sixty": 60, "ninety": 90,
}
_NUMBER = r"\d+|" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))
_WINDOW_RE = re.compile(rf"(?:^|[_\s-])(?P<n>{_NUMBER})[_\s-]?(?P<unit>days?|d|weeks?|w)(?=$|[_\s-])")


def stated_window_days(metric: str) -> int | None:
    """The review window stated in a metric's name, in days (Q7).

    ``seven_day_uninstall_rate`` gives 7, ``30d_churn`` gives 30, ``two_week_x`` gives 14.
    A digit that is not a day count (``fold8_return_rate``) gives None.
    """
    match = _WINDOW_RE.search(metric.lower())
    if not match:
        return None
    raw = match.group("n")
    n = int(raw) if raw.isdigit() else _NUMBER_WORDS[raw]
    return n * 7 if match.group("unit").startswith("w") else n


def outcome_status(report: OutcomeReport | None) -> Status:
    """Status of one delivery's latest visible outcome snapshot.

    ``settles_on`` set means pending. A present count is confirmed, a measured zero included.
    No snapshot, or a row with neither a count nor a settle date, is unavailable.
    """
    if report is None:
        return Status.UNAVAILABLE
    if report.settles_on is not None:
        return Status.PENDING
    if report.count is None:
        return Status.UNAVAILABLE
    return Status.CONFIRMED


def secondary_status(report: SecondaryReport | None, stated_window: int | None) -> Status:
    """Status of one delivery's latest visible secondary snapshot (Q7, EC-SEC-02/05/06).

    ``partial_window`` only when a numeric window is stated and ``window_days`` is shorter.
    Otherwise a settled snapshot is confirmed whatever its window. A zero denominator has no
    rate, so it is unavailable.
    """
    if report is None:
        return Status.UNAVAILABLE
    if report.settles_on is not None:
        return Status.PENDING
    if report.numerator is None or not report.denominator:
        return Status.UNAVAILABLE
    if stated_window is not None and report.window_days < stated_window:
        return Status.PARTIAL_WINDOW
    return Status.CONFIRMED


def visible_limits(limits: Iterable[AdLimit], as_of: date) -> list[AdLimit]:
    return [lim for lim in limits if lim.reported_on <= as_of]


def select_current_limit(limits: Iterable[AdLimit], as_of: date) -> AdLimit | None:
    """The limit that applies today to one (scope, ad) pair (rule Q2, EC-LIM-01/02/04).

    Among limits reported by ``as_of``, the current one has the latest ``effective_on`` that
    is on or before ``as_of``. A tie goes to the later ``reported_on``, then to the higher
    limit ID so the choice is always deterministic. Earlier limits are superseded even when
    the current one is lower. A limit effective after ``as_of`` never applies today.
    """
    pool = [lim for lim in visible_limits(limits, as_of) if lim.effective_on <= as_of]
    if not pool:
        return None
    return max(pool, key=lambda lim: (lim.effective_on, lim.reported_on, id_key(lim.limit_id)))


def limit_state(limit: AdLimit, current: AdLimit | None, as_of: date) -> LimitState:
    if limit.effective_on > as_of:
        return LimitState.UPCOMING
    if current is not None and limit.limit_id == current.limit_id:
        return LimitState.CURRENT
    return LimitState.SUPERSEDED


# --- View ----------------------------------------------------------------------------------


class AsOfView:
    """Cutoff-safe access to the data for one request."""

    def __init__(self, store: DataStore, req: Request,
                 stated_windows: Mapping[str, int] | None = None) -> None:
        """``stated_windows`` maps a secondary metric to a review window in days stated in the
        request or brief (found by request understanding, P4). It overrides the metric name."""
        self.store = store
        self.request = req
        self.as_of: date = req.as_of
        self.seen_ids: set[str] = set()
        self._stated_windows = dict(stated_windows or {})

        self._client_scopes: dict[str, Scope] = {
            s.scope_id: s for s in store.scopes_by_case.get(req.case_id, ())}
        self._peer_ads: dict[str, Creative] = {
            c.ad_id: c for c in store.peer_ads_by_campaign.get(req.campaign_id, ())}

        client = [x for sid in self._client_scopes for x in store.deliveries_by_scope.get(sid, ())]
        peer = [x for aid in self._peer_ads for x in store.deliveries_by_ad.get(aid, ())]
        self._deliveries: dict[str, Delivery] = {}
        self._peer_delivery_ids: set[str] = set()
        for x in client:
            if x.delivery_date <= self.as_of:
                self._deliveries[x.delivery_id] = x
        for x in peer:
            if x.delivery_date <= self.as_of and x.delivery_id not in self._deliveries:
                self._deliveries[x.delivery_id] = x
                self._peer_delivery_ids.add(x.delivery_id)
        self._peer_scope_ids = {self._deliveries[i].scope_id for i in self._peer_delivery_ids}
        self._visible_ids: frozenset[str] | None = None

    # -- bookkeeping --

    def _note(self, records: Iterable[Record]) -> None:
        """Record the source ID and every other ``*_id`` value of the returned records."""
        for rec in records:
            for name, value in rec.model_dump().items():
                if name.endswith("_id") and isinstance(value, str) and value:
                    self.seen_ids.add(value)

    def _returning(self, records: list[R]) -> list[R]:
        self._note(records)
        return records

    @contextmanager
    def unrecorded(self) -> Iterator[None]:
        """Lookups inside this block do not add to ``seen_ids``. The guardrails and validator
        use it, so their own checks never make an uncited ID look as if the agent saw it."""
        saved = set(self.seen_ids)
        try:
            yield
        finally:
            self.seen_ids.clear()
            self.seen_ids.update(saved)

    def visible_ids(self) -> frozenset[str]:
        """Every source ID this case could cite at the cutoff (the validator's ID check)."""
        if self._visible_ids is None:
            s, as_of = self.store, self.as_of
            ids = {self.request.case_id, self.request.campaign_id}
            ids |= set(self._client_scopes) | self._peer_scope_ids
            ids |= {c.ad_id for c in s.creatives.values() if c.campaign_id == self.request.campaign_id}
            for did in self._deliveries:
                ids.add(did)
                ids |= {r.report_id for r in s.outcomes_by_delivery.get(did, ()) if r.reported_on <= as_of}
                ids |= {r.report_id for r in s.secondary_by_delivery.get(did, ()) if r.reported_on <= as_of}
                ids |= {r.segment_report_id for r in s.segments_by_delivery.get(did, ()) if r.reported_on <= as_of}
                for a in s.arms_by_delivery.get(did, ()):
                    if a.reported_on <= as_of:
                        ids |= {a.comparison_id, a.arm_id}
            for sid in self._client_scopes:
                ids |= {lim.limit_id for lim in s.limits_by_scope.get(sid, ()) if lim.reported_on <= as_of}
            self._visible_ids = frozenset(ids)
        return self._visible_ids

    # -- request context --

    def brief(self) -> Brief:
        brief = self.store.briefs[self.request.campaign_id]
        self.seen_ids.add(brief.campaign_id)
        return brief

    def scopes(self) -> list[Scope]:
        """This case's client scopes, eligible or not. Never peer scopes."""
        return self._returning(sorted(self._client_scopes.values(), key=lambda s: id_key(s.scope_id)))

    def scope(self, scope_id: str) -> Scope:
        """A client scope of this case, or the scope of a visible peer delivery."""
        if scope_id in self._client_scopes or scope_id in self._peer_scope_ids:
            return self._returning([self.store.scopes[scope_id]])[0]
        raise NotVisible(f"scope {scope_id!r} is not a scope of this case")

    def is_client_scope(self, scope_id: str) -> bool:
        return scope_id in self._client_scopes

    # -- ads --

    def creative(self, ad_id: str) -> Creative:
        """A client campaign ad or one of its peer ads."""
        ad = self.store.creatives.get(ad_id)
        if ad is None or ad.campaign_id != self.request.campaign_id:
            raise NotVisible(f"ad {ad_id!r} is not an ad of this campaign")
        return self._returning([ad])[0]

    def campaign_ads(self) -> list[Creative]:
        """Client campaign ads with a visible delivery in this case's scopes."""
        ids = {x.ad_id for x in self._deliveries.values() if x.delivery_id not in self._peer_delivery_ids}
        return self._returning([self.store.creatives[i] for i in sorted(ids, key=id_key)])

    def peer_ads(self) -> list[Creative]:
        """Peer ads attached to this campaign. Benchmarks only, never funded."""
        return self._returning(sorted(self._peer_ads.values(), key=lambda c: id_key(c.ad_id)))

    # -- deliveries --

    def deliveries(self, scope_id: str | None = None, ad_id: str | None = None,
                   include_peer: bool = False) -> list[Delivery]:
        """Visible deliveries, client scopes only unless ``include_peer``."""
        if scope_id is not None:
            self.scope(scope_id)  # raises for a foreign scope
        rows = [
            x for x in self._deliveries.values()
            if (include_peer or x.delivery_id not in self._peer_delivery_ids)
            and (scope_id is None or x.scope_id == scope_id)
            and (ad_id is None or x.ad_id == ad_id)
        ]
        return self._returning(sorted(rows, key=lambda x: id_key(x.delivery_id)))

    def peer_deliveries(self, ad_id: str | None = None) -> list[Delivery]:
        rows = [self._deliveries[i] for i in self._peer_delivery_ids
                if ad_id is None or self._deliveries[i].ad_id == ad_id]
        return self._returning(sorted(rows, key=lambda x: id_key(x.delivery_id)))

    def delivery(self, delivery_id: str) -> Delivery:
        return self._returning([self._delivery(delivery_id)])[0]

    def _delivery(self, delivery_id: str) -> Delivery:
        found = self._deliveries.get(delivery_id)
        if found is None:
            raise NotVisible(f"delivery {delivery_id!r} is not visible for this case at {self.as_of}")
        return found

    # -- outcomes --

    def _visible_outcomes(self, delivery_id: str, event: str | None = None) -> list[OutcomeReport]:
        self._delivery(delivery_id)
        return [r for r in self.store.outcomes_by_delivery.get(delivery_id, ())
                if r.reported_on <= self.as_of and (event is None or r.event == event)]

    @staticmethod
    def _outcome_snapshot(delivery_id: str, event: str, report: OutcomeReport | None) -> OutcomeSnapshot:
        if report is None:
            return OutcomeSnapshot(delivery_id=delivery_id, event=event, status=Status.UNAVAILABLE)
        return OutcomeSnapshot(
            delivery_id=delivery_id, event=event, status=outcome_status(report),
            report_id=report.report_id, stage=report.stage, count=report.count,
            reported_on=report.reported_on, settles_on=report.settles_on,
            measurement_definition=report.measurement_definition)

    def outcome(self, delivery_id: str, event: str) -> OutcomeSnapshot:
        """Latest visible snapshot of ``event`` for the delivery, labeled."""
        rows = self._visible_outcomes(delivery_id, event)
        snap = self._outcome_snapshot(delivery_id, event, rows[-1] if rows else None)
        return self._returning([snap])[0]

    def outcomes(self, delivery_id: str) -> list[OutcomeSnapshot]:
        """Latest visible snapshot of every event reported for the delivery."""
        latest: dict[str, OutcomeReport] = {}
        for r in self._visible_outcomes(delivery_id):
            latest[r.event] = r  # rows are in reported_on order, so the last one wins
        snaps = [self._outcome_snapshot(delivery_id, ev, r) for ev, r in latest.items()]
        snaps.sort(key=lambda s: (s.stage != "funnel", s.event))
        return self._returning(snaps)

    def outcome_history(self, delivery_id: str, event: str) -> list[OutcomeSnapshot]:
        """Every visible snapshot of ``event``, oldest first, each labeled on its own."""
        return self._returning([self._outcome_snapshot(delivery_id, event, r)
                                for r in self._visible_outcomes(delivery_id, event)])

    # -- secondary --

    def stated_window(self, metric: str) -> int | None:
        return self._stated_windows.get(metric, stated_window_days(metric))

    def _visible_secondary(self, delivery_id: str, metric: str) -> list[SecondaryReport]:
        self._delivery(delivery_id)
        return [r for r in self.store.secondary_by_delivery.get(delivery_id, ())
                if r.reported_on <= self.as_of and r.metric == metric]

    def _secondary_snapshot(self, delivery_id: str, metric: str,
                            report: SecondaryReport | None) -> SecondarySnapshot:
        window = self.stated_window(metric)
        if report is None:
            return SecondarySnapshot(delivery_id=delivery_id, metric=metric,
                                     status=Status.UNAVAILABLE, stated_window_days=window)
        return SecondarySnapshot(
            delivery_id=delivery_id, metric=metric, status=secondary_status(report, window),
            report_id=report.report_id, numerator=report.numerator, denominator=report.denominator,
            window_days=report.window_days, stated_window_days=window,
            reported_on=report.reported_on, settles_on=report.settles_on)

    def secondary(self, delivery_id: str, metric: str) -> SecondarySnapshot:
        """Latest visible snapshot of ``metric`` for the delivery, labeled."""
        rows = self._visible_secondary(delivery_id, metric)
        return self._returning([self._secondary_snapshot(delivery_id, metric, rows[-1] if rows else None)])[0]

    def secondary_history(self, delivery_id: str, metric: str) -> list[SecondarySnapshot]:
        return self._returning([self._secondary_snapshot(delivery_id, metric, r)
                                for r in self._visible_secondary(delivery_id, metric)])

    # -- limits --

    def _limits(self, scope_id: str | None, ad_id: str | None) -> list[AdLimit]:
        if scope_id is not None and scope_id not in self._client_scopes:
            raise NotVisible(f"scope {scope_id!r} is not a client scope of this case")
        scope_ids = [scope_id] if scope_id is not None else list(self._client_scopes)
        rows = [lim for sid in scope_ids for lim in self.store.limits_by_scope.get(sid, ())
                if ad_id is None or lim.ad_id == ad_id]
        return visible_limits(rows, self.as_of)

    def ad_limits(self, scope_id: str | None = None, ad_id: str | None = None) -> list[AdLimit]:
        """Every visible limit (current, superseded and upcoming), for context."""
        return self._returning(self._limits(scope_id, ad_id))

    def current_limit(self, scope_id: str, ad_id: str) -> AdLimit | None:
        """The limit that applies today to the pair, or None when no limit applies."""
        current = select_current_limit(self._limits(scope_id, ad_id), self.as_of)
        return self._returning([current])[0] if current else None

    def upcoming_limits(self, scope_id: str | None = None, ad_id: str | None = None) -> list[AdLimit]:
        """Limits reported in time but effective after ``as_of``: they do not apply today and
        are reported as "what would change the plan" (EC-LIM-02)."""
        return self._returning([lim for lim in self._limits(scope_id, ad_id) if lim.effective_on > self.as_of])

    def limit_states(self, scope_id: str | None = None,
                     ad_id: str | None = None) -> list[tuple[AdLimit, LimitState]]:
        """Every visible limit with its state at the cutoff."""
        rows = self._limits(scope_id, ad_id)
        pairs: dict[tuple[str, str], list[AdLimit]] = {}
        for lim in rows:
            pairs.setdefault((lim.scope_id, lim.ad_id), []).append(lim)
        current = {k: select_current_limit(v, self.as_of) for k, v in pairs.items()}
        self._note(rows)
        return [(lim, limit_state(lim, current[(lim.scope_id, lim.ad_id)], self.as_of)) for lim in rows]

    # -- comparisons and segments --

    def ab_arms(self, comparison_id: str | None = None, delivery_id: str | None = None) -> list[AbArm]:
        """Visible A/B arms whose delivery this case can see."""
        if delivery_id is not None:
            self._delivery(delivery_id)
            pool: Iterable[AbArm] = self.store.arms_by_delivery.get(delivery_id, ())
        elif comparison_id is not None:
            pool = self.store.arms_by_comparison.get(comparison_id, ())
        else:
            pool = (a for did in self._deliveries for a in self.store.arms_by_delivery.get(did, ()))
        rows = [a for a in pool
                if a.reported_on <= self.as_of and a.delivery_id in self._deliveries
                and (comparison_id is None or a.comparison_id == comparison_id)]
        rows.sort(key=lambda a: (id_key(a.comparison_id), id_key(a.arm_id), id_key(a.delivery_id)))
        return self._returning(rows)

    def segments(self, delivery_id: str) -> list[VideoSegment]:
        """Visible video segment rows for the delivery, in timestamp order."""
        self._delivery(delivery_id)
        return self._returning([s for s in self.store.segments_by_delivery.get(delivery_id, ())
                                if s.reported_on <= self.as_of])
