"""Deterministic metric arithmetic (architecture §8). Pure functions over ``AsOfView``.

The calculator tools (``tools/calc_tools.py``) wrap these and record each result with a
``calc_`` ID. ``check_plan`` calls them directly, so the guardrails recompute every number
instead of trusting what the agent reports.

Rules settled in ``notes/decisions.md``:

- **Q1.** Primary metrics use the spend and outcomes of settled deliveries only. Status is
  ``confirmed`` when at least one delivery is settled, ``pending`` when none is settled and
  one is pending, ``unavailable`` otherwise.
- **Q3.** Capacity cap = ``remaining_capacity`` × settled spend per outcome, rounded down.
- **Q4.** ``net_value = outcomes × value − spend − outcomes × incentive``; rank per dollar.
- **Q7.** The pair's secondary is confirmed only when every delivery's latest snapshot is
  settled and the windows agree; pooled as Σ numerators ÷ Σ denominators.

Values keep full precision. Limit comparisons use exact fractions so that a rate exactly at
the limit passes (EC-SEC-04): in floats, 7 ÷ 50 × 100 is 14.000000000000002.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from fractions import Fraction

from agent.data.asof import AsOfView
from agent.models import AdLimit, Delivery, Operator, RequestFacts, Status

PRIMARY_UNITS = {"cost_per_outcome": "USD", "net_value": "USD", "max_confirmed_outcomes": "count"}
SECONDARY_UNIT = "percent"


class CalcInputError(ValueError):
    """The arguments do not describe a computable result."""


def exact(x: float | int) -> Fraction:
    """Exact decimal value of a number read from the data (``0.1`` becomes 1/10)."""
    return Fraction(repr(x)) if isinstance(x, float) else Fraction(x)


def r2(x: float | None) -> float | None:
    return None if x is None else round(x, 2)


def number(x: float) -> float | int:
    """Whole numbers as int (``10`` not ``10.0``) for limits and dollar amounts."""
    return int(x) if float(x).is_integer() else x


def floor_cents(x: Fraction | float) -> float:
    return math.floor(Fraction(x) * 100) / 100


# --- primary cohort (Q1) -------------------------------------------------------------------


@dataclass(frozen=True)
class PrimaryCohort:
    event: str
    status: Status
    settled_spend: float | None = None
    settled_outcomes: int | None = None
    settled_delivery_ids: tuple[str, ...] = ()
    unsettled: tuple[tuple[str, float, Status], ...] = ()  # (delivery_id, spend, status)
    report_ids: tuple[str, ...] = ()
    pooled: bool = False
    notes: tuple[str, ...] = ()


def primary_cohort(view: AsOfView, deliveries: Sequence[Delivery], event: str) -> PrimaryCohort:
    snaps = [(d, view.outcome(d.delivery_id, event)) for d in deliveries]
    report_ids = tuple(s.report_id for _, s in snaps if s.report_id)
    settled = [(d, s) for d, s in snaps if s.status == Status.CONFIRMED]
    unsettled = tuple((d.delivery_id, d.spend_usd, s.status) for d, s in snaps if s.status != Status.CONFIRMED)
    notes: list[str] = []
    if settled and unsettled:
        notes.append("mixed_cohort: unsettled deliveries and their spend are excluded (Q1)")
    if settled:
        # A delivery with no definition text is compatible; two different texts are not (EC-MET-03).
        definitions = {s.measurement_definition for _, s in settled if s.measurement_definition}
        if len(definitions) > 1:
            return PrimaryCohort(event, Status.UNAVAILABLE, unsettled=unsettled, report_ids=report_ids,
                                 notes=(*notes, "definition_mismatch: deliveries measure the event differently, not pooled"))
        return PrimaryCohort(
            event, Status.CONFIRMED,
            settled_spend=float(sum(exact(d.spend_usd) for d, _ in settled)),
            settled_outcomes=sum(s.count or 0 for _, s in settled),
            settled_delivery_ids=tuple(d.delivery_id for d, _ in settled),
            unsettled=unsettled, report_ids=report_ids, pooled=len(settled) > 1, notes=tuple(notes))
    status = Status.PENDING if any(st == Status.PENDING for _, _, st in unsettled) else Status.UNAVAILABLE
    return PrimaryCohort(event, status, unsettled=unsettled, report_ids=report_ids, notes=tuple(notes))


# --- secondary cohort (Q7) -----------------------------------------------------------------


def meets(rate: Fraction, operator: Operator, limit: float) -> bool:
    lim = exact(limit)
    return rate <= lim if operator == "<=" else rate >= lim


@dataclass(frozen=True)
class SecondaryCohort:
    metric: str
    operator: Operator
    limit: float
    status: Status
    numerator: int | None = None
    denominator: int | None = None
    rate: Fraction | None = None
    window_days: tuple[int, ...] = ()
    report_ids: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def rate_pct(self) -> float | None:
        return None if self.rate is None else float(self.rate)

    @property
    def meets_limit(self) -> bool | None:
        if self.status != Status.CONFIRMED or self.rate is None:
            return None
        return meets(self.rate, self.operator, self.limit)

    @property
    def cushion_pp(self) -> float | None:
        """Distance to the limit in percentage points; negative when the limit is missed."""
        if self.status != Status.CONFIRMED or self.rate is None:
            return None
        diff = exact(self.limit) - self.rate if self.operator == "<=" else self.rate - exact(self.limit)
        return float(diff)

    @property
    def tolerance_numerator(self) -> int | None:
        """For ``<=``: the most numerator events the cohort could have and still pass.
        For ``>=``: the fewest it needs. The denominator stays fixed."""
        if self.denominator is None or self.status != Status.CONFIRMED:
            return None
        bound = exact(self.limit) * self.denominator / 100
        return math.floor(bound) if self.operator == "<=" else math.ceil(bound)

    def with_numerator(self, numerator: int) -> SecondaryCohort:
        """Sensitivity: the same cohort with another numerator and the same denominator."""
        if self.denominator is None or self.status != Status.CONFIRMED:
            raise CalcInputError("sensitivity needs a confirmed secondary rate")
        if not 0 <= numerator <= self.denominator:
            raise CalcInputError(f"numerator {numerator} is outside 0..{self.denominator}")
        return SecondaryCohort(self.metric, self.operator, self.limit, self.status, numerator,
                               self.denominator, Fraction(100 * numerator, self.denominator),
                               self.window_days, self.report_ids, (*self.notes, "sensitivity"))


def secondary_cohort(view: AsOfView, deliveries: Sequence[Delivery], metric: str,
                     operator: Operator, limit: float) -> SecondaryCohort:
    snaps = [view.secondary(d.delivery_id, metric) for d in deliveries]
    report_ids = tuple(s.report_id for s in snaps if s.report_id)
    windows = tuple(sorted({s.window_days for s in snaps if s.window_days is not None}))
    base = dict(metric=metric, operator=operator, limit=limit, window_days=windows, report_ids=report_ids)
    statuses = {s.status for s in snaps}
    if not snaps:
        return SecondaryCohort(status=Status.UNAVAILABLE, notes=("no deliveries",), **base)
    if Status.PENDING in statuses:
        return SecondaryCohort(status=Status.PENDING, **base)
    if Status.UNAVAILABLE in statuses:
        return SecondaryCohort(status=Status.UNAVAILABLE, **base)
    if len(windows) > 1:
        return SecondaryCohort(status=Status.UNAVAILABLE,
                               notes=("mixed_windows: deliveries with different review windows are not pooled",), **base)
    num = sum(s.numerator or 0 for s in snaps)
    den = sum(s.denominator or 0 for s in snaps)
    if den == 0:
        return SecondaryCohort(status=Status.UNAVAILABLE, numerator=num, denominator=den,
                               notes=("zero denominator",), **base)
    status = Status.PARTIAL_WINDOW if Status.PARTIAL_WINDOW in statuses else Status.CONFIRMED
    return SecondaryCohort(status=status, numerator=num, denominator=den, rate=Fraction(100 * num, den), **base)


# --- objective metrics ---------------------------------------------------------------------


@dataclass(frozen=True)
class Value:
    value: float | None
    status: Status
    note: str | None = None


def cost_per_outcome(c: PrimaryCohort, outcome_delta: int = 0) -> Value:
    if c.status != Status.CONFIRMED:
        return Value(None, c.status)
    outcomes = (c.settled_outcomes or 0) + outcome_delta
    if outcomes <= 0:
        return Value(None, Status.UNAVAILABLE, "zero confirmed outcomes")  # EC-MET-01
    return Value(float(exact(c.settled_spend or 0) / outcomes), Status.CONFIRMED)


def outcomes_per_dollar(c: PrimaryCohort, scale: int = 1, outcome_delta: int = 0) -> Value:
    if c.status != Status.CONFIRMED:
        return Value(None, c.status)
    if not c.settled_spend:
        return Value(None, Status.UNAVAILABLE, "zero settled spend")
    outcomes = max((c.settled_outcomes or 0) + outcome_delta, 0)
    return Value(float(Fraction(outcomes * scale) / exact(c.settled_spend)), Status.CONFIRMED)


def confirmed_outcomes(c: PrimaryCohort, outcome_delta: int = 0) -> Value:
    if c.status != Status.CONFIRMED:
        return Value(None, c.status)
    return Value(float(max((c.settled_outcomes or 0) + outcome_delta, 0)), Status.CONFIRMED)


@dataclass(frozen=True)
class ValueBasis:
    value_usd: float | None
    incentive_usd: float
    source: str  # "request", "value_term" or "none"


def value_basis(view: AsOfView, facts: RequestFacts, ad_ids: Sequence[str]) -> ValueBasis:
    """Value per qualifying outcome for net value (Q4, EC-REQ-01/02/04)."""
    req = view.request
    incentive = req.incentive_cost_usd or 0.0
    if req.outcome_value_usd is not None:
        return ValueBasis(req.outcome_value_usd, incentive, "request")
    if len(set(ad_ids)) != 1:
        return ValueBasis(None, incentive, "none")
    terms = [t for t in facts.value_terms if t.ad_id == ad_ids[0] and t.visible(view.as_of)]
    if not terms:
        return ValueBasis(None, incentive, "none")
    latest = max(terms, key=lambda t: (t.effective_on or date.min, t.published_on or date.min))
    return ValueBasis(latest.value_usd, incentive, "value_term")


def net_value(c: PrimaryCohort, basis: ValueBasis, outcome_delta: int = 0) -> Value:
    if c.status != Status.CONFIRMED:
        return Value(None, c.status)
    if basis.value_usd is None:
        return Value(None, Status.UNAVAILABLE, "no visible value per qualifying outcome")
    outcomes = max((c.settled_outcomes or 0) + outcome_delta, 0)
    net = outcomes * exact(basis.value_usd) - exact(c.settled_spend or 0) - outcomes * exact(basis.incentive_usd)
    return Value(float(net), Status.CONFIRMED)


def net_value_per_dollar(c: PrimaryCohort, basis: ValueBasis, outcome_delta: int = 0) -> Value:
    nv = net_value(c, basis, outcome_delta)
    if nv.value is None:
        return nv
    if not c.settled_spend:
        return Value(None, Status.UNAVAILABLE, "zero settled spend")
    return Value(float(exact(nv.value) / exact(c.settled_spend)), Status.CONFIRMED)


def objective_value(objective: str, c: PrimaryCohort, basis: ValueBasis, outcome_delta: int = 0) -> Value:
    """The primary value reported for the client's objective (named after it, as gold does)."""
    if objective == "cost_per_outcome":
        return cost_per_outcome(c, outcome_delta)
    if objective == "net_value":
        return net_value(c, basis, outcome_delta)
    if objective == "max_confirmed_outcomes":
        return confirmed_outcomes(c, outcome_delta)
    raise CalcInputError(f"unknown objective {objective!r}")


def rank_value(objective: str, c: PrimaryCohort, basis: ValueBasis) -> Value:
    """The ranking key: cost per outcome (lower first), outcomes per dollar or net value per
    dollar (higher first)."""
    if objective == "cost_per_outcome":
        return cost_per_outcome(c)
    if objective == "net_value":
        return net_value_per_dollar(c, basis)
    return outcomes_per_dollar(c)


# --- caps for a pair (Q3, Q8, §9) ----------------------------------------------------------


@dataclass(frozen=True)
class PairCaps:
    scope_id: str
    ad_id: str
    eligible: bool
    scope_cap_usd: float | None
    current_limit: AdLimit | None
    capacity_cap_usd: float | None
    upcoming_limits: tuple[AdLimit, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def ad_limit_usd(self) -> float | None:
        return self.current_limit.max_spend_usd if self.current_limit else None

    @property
    def hard_stop(self) -> bool:
        if self.scope_cap_usd == 0:
            return True
        return bool(self.current_limit and self.current_limit.hard_stop)

    def caps(self) -> dict[str, float]:
        out = {"scope_cap": self.scope_cap_usd, "ad_limit": self.ad_limit_usd, "capacity_cap": self.capacity_cap_usd}
        return {k: v for k, v in out.items() if v is not None}

    @property
    def pair_cap_usd(self) -> float | None:
        """Smallest of the scope cap, current ad limit and capacity cap; None = uncapped.
        The scope cap is shared with other ads in the scope (Q8), so the plan's room in the
        scope can be lower still."""
        caps = self.caps()
        return min(caps.values()) if caps else None

    @property
    def binding(self) -> str | None:
        caps = self.caps()
        return min(caps, key=lambda k: caps[k]) if caps else None


def pair_caps(view: AsOfView, scope_id: str, ad_id: str, cohort: PrimaryCohort | None) -> PairCaps:
    scope = view.scope(scope_id)
    current = view.current_limit(scope_id, ad_id) if view.is_client_scope(scope_id) else None
    upcoming = tuple(view.upcoming_limits(scope_id, ad_id)) if view.is_client_scope(scope_id) else ()
    capacity_cap: float | None = None
    notes: list[str] = []
    if current is not None and current.remaining_capacity is not None:
        units = current.remaining_capacity
        if units == 0:
            capacity_cap = 0.0
        elif cohort and cohort.status == Status.CONFIRMED and cohort.settled_outcomes:
            per_outcome = exact(cohort.settled_spend or 0) / cohort.settled_outcomes
            capacity_cap = float(math.floor(units * per_outcome))
        else:
            notes.append("capacity limit cannot be priced: no settled cost per outcome")
    return PairCaps(scope_id=scope_id, ad_id=ad_id, eligible=bool(scope.eligible),
                    scope_cap_usd=scope.max_spend_usd, current_limit=current,
                    capacity_cap_usd=capacity_cap, upcoming_limits=upcoming, notes=tuple(notes))


# --- full picture for one pair -------------------------------------------------------------


@dataclass(frozen=True)
class PairMetrics:
    ad_id: str
    scope_id: str
    deliveries: tuple[Delivery, ...]
    primary: PrimaryCohort
    secondary: SecondaryCohort
    basis: ValueBasis
    caps: PairCaps
    objective: str

    @property
    def objective_value(self) -> Value:
        return objective_value(self.objective, self.primary, self.basis)

    @property
    def rank_value(self) -> Value:
        return rank_value(self.objective, self.primary, self.basis)

    @property
    def net_value(self) -> Value:
        return net_value(self.primary, self.basis)

    def decision_entry(self) -> dict:
        """A ``decision_metrics_json`` entry in the shape gold uses."""
        ov = self.objective_value
        sec = self.secondary
        entry = {
            "ad_variant_id": self.ad_id,
            "scope": {"scope_id": self.scope_id},
            "primary": {"name": self.objective, "value": r2(ov.value),
                        "unit": PRIMARY_UNITS[self.objective], "status": ov.status.value},
            "secondary": {"name": sec.metric, "value": r2(sec.rate_pct), "unit": SECONDARY_UNIT,
                          "status": sec.status.value, "operator": sec.operator,
                          "limit": number(sec.limit), "meets_limit": sec.meets_limit},
        }
        if self.primary.status == Status.CONFIRMED:
            entry["spend_usd"] = r2(self.primary.settled_spend)
            entry["qualifying_outcomes"] = self.primary.settled_outcomes
        return entry


def pair_metrics(view: AsOfView, facts: RequestFacts, scope_id: str, ad_id: str) -> PairMetrics:
    req = view.request
    deliveries = tuple(view.deliveries(scope_id=scope_id, ad_id=ad_id))
    primary = primary_cohort(view, deliveries, req.success_event)
    return PairMetrics(
        ad_id=ad_id, scope_id=scope_id, deliveries=deliveries, primary=primary,
        secondary=secondary_cohort(view, deliveries, req.secondary_metric, req.secondary_operator,
                                   req.secondary_limit_pct),
        basis=value_basis(view, facts, [ad_id]),
        caps=pair_caps(view, scope_id, ad_id, primary),
        objective=req.objective)


# --- diagnostics ---------------------------------------------------------------------------


def ctr(deliveries: Sequence[Delivery]) -> Value:
    impressions = sum(d.impressions for d in deliveries)
    if not impressions:
        return Value(None, Status.UNAVAILABLE, "zero impressions")
    return Value(float(Fraction(100 * sum(d.clicks for d in deliveries), impressions)), Status.CONFIRMED)


@dataclass(frozen=True)
class FunnelStep:
    event: str
    stage: str | None
    count: int | None
    status: Status
    report_ids: tuple[str, ...] = ()
    step_rate_pct: float | None = None  # this count ÷ the previous step's count × 100


def funnel(view: AsOfView, deliveries: Sequence[Delivery]) -> list[FunnelStep]:
    """Every event reported for the deliveries, pooled. Settled steps are ordered by count,
    largest first, and each gets its rate from the step before (a diagnostic only)."""
    by_event: dict[str, list] = {}
    for d in deliveries:
        for snap in view.outcomes(d.delivery_id):
            by_event.setdefault(snap.event, []).append(snap)
    steps = []
    for event, snaps in by_event.items():
        statuses = {s.status for s in snaps}
        ids = tuple(s.report_id for s in snaps if s.report_id)
        stage = snaps[0].stage
        if statuses == {Status.CONFIRMED} and len(snaps) == len(deliveries):
            steps.append(FunnelStep(event, stage, sum(s.count or 0 for s in snaps), Status.CONFIRMED, ids))
        else:
            status = Status.PENDING if Status.PENDING in statuses else Status.UNAVAILABLE
            steps.append(FunnelStep(event, stage, None, status, ids))
    confirmed = sorted((s for s in steps if s.count is not None), key=lambda s: (-(s.count or 0), s.event))
    ordered: list[FunnelStep] = []
    for i, s in enumerate(confirmed):
        prev = confirmed[i - 1].count if i else None
        rate = float(Fraction(100 * (s.count or 0), prev)) if prev else None
        ordered.append(FunnelStep(s.event, s.stage, s.count, s.status, s.report_ids, rate))
    return ordered + sorted((s for s in steps if s.count is None), key=lambda s: s.event)


# --- block projection (EC-REQ-15) ----------------------------------------------------------


def project_block(c: PrimaryCohort, block_usd: float) -> Value:
    """``floor(block ÷ historical settled spend × historical settled outcomes)``."""
    if block_usd < 0:
        raise CalcInputError("block_usd must not be negative")
    if c.status != Status.CONFIRMED:
        return Value(None, c.status)
    if not c.settled_spend:
        return Value(None, Status.UNAVAILABLE, "zero settled spend")
    projected = exact(block_usd) / exact(c.settled_spend) * (c.settled_outcomes or 0)
    return Value(float(math.floor(projected)), Status.PROJECTED)


# --- proposed test feasibility (§10.2) -----------------------------------------------------


@dataclass(frozen=True)
class TestEstimate:
    __test__ = False  # not a pytest test class

    arms: int
    per_arm_usd: float
    one_time_fees_usd: float
    estimated_cost_usd: float
    available_for_test_usd: float
    per_arm_affordable_usd: float
    shortfall_usd: float
    room_after_test_usd: float
    fits_budget: bool
    min_per_arm_usd: float | None = None
    shortfall_per_arm_usd: float | None = None
    testing_allowance_usd: float | None = None
    start_on: date | None = None
    result_ready_on: date | None = None
    result_needed_by: date | None = None
    fits_deadline: bool | None = None
    notes: tuple[str, ...] = field(default=())


def estimate_test(*, arms: int, budget_usd: float, rollout_total_usd: float,
                  per_arm_usd: float | None = None, one_time_fees_usd: float = 0.0,
                  min_per_arm_usd: float | None = None, testing_allowance_usd: float | None = None,
                  start_on: date | None = None, delivery_days: int | None = None,
                  settle_days: int | None = None, needed_by: date | None = None) -> TestEstimate:
    """Cost and feasibility of a proposed test (EC-TEST-01 to EC-TEST-06).

    ``available_for_test_usd`` is the budget left after the rollout allocations. Each arm can
    afford ``(available − fees) ÷ arms``; a per-arm minimum above that is a shortfall.
    ``room_after_test_usd`` is what stays available once the test is paid for.
    ``fits_deadline`` is computed only when ``needed_by`` is given, from
    ``start_on + delivery_days + settle_days``.
    """
    if arms < 1:
        raise CalcInputError("arms must be at least 1")
    if per_arm_usd is None:
        per_arm_usd = min_per_arm_usd
    if per_arm_usd is None:
        raise CalcInputError("give per_arm_usd or min_per_arm_usd")
    if min(per_arm_usd, one_time_fees_usd, budget_usd, rollout_total_usd) < 0:
        raise CalcInputError("amounts must not be negative")
    notes: list[str] = []
    cost = exact(arms) * exact(per_arm_usd) + exact(one_time_fees_usd)
    available = max(exact(budget_usd) - exact(rollout_total_usd), Fraction(0))
    if rollout_total_usd > budget_usd:
        notes.append("rollout exceeds the budget")
    per_arm_affordable = max((available - exact(one_time_fees_usd)) / arms, Fraction(0))
    fits = cost <= available
    shortfall_per_arm = None
    if min_per_arm_usd is not None:
        shortfall_per_arm = float(max(exact(min_per_arm_usd) - per_arm_affordable, Fraction(0)))
        if per_arm_usd < min_per_arm_usd:
            fits = False
            notes.append("per-arm price is below the per-arm minimum")
    if testing_allowance_usd is not None and cost > exact(testing_allowance_usd):
        fits = False
        notes.append("cost exceeds the brief's testing allowance")

    ready = fits_deadline = None
    if needed_by is not None:
        if delivery_days is None or settle_days is None or start_on is None:
            raise CalcInputError("a result-needed-by date needs start_on, delivery_days and settle_days")
        ready = start_on + timedelta(days=delivery_days + settle_days)
        fits_deadline = ready <= needed_by
    elif start_on is not None and delivery_days is not None and settle_days is not None:
        ready = start_on + timedelta(days=delivery_days + settle_days)

    return TestEstimate(
        arms=arms, per_arm_usd=per_arm_usd, one_time_fees_usd=one_time_fees_usd,
        estimated_cost_usd=float(cost), available_for_test_usd=float(available),
        per_arm_affordable_usd=floor_cents(per_arm_affordable),
        shortfall_usd=float(max(cost - available, Fraction(0))),
        room_after_test_usd=float(max(available - cost, Fraction(0))), fits_budget=fits,
        min_per_arm_usd=min_per_arm_usd, shortfall_per_arm_usd=shortfall_per_arm,
        testing_allowance_usd=testing_allowance_usd, start_on=start_on, result_ready_on=ready,
        result_needed_by=needed_by, fits_deadline=fits_deadline, notes=tuple(notes))
