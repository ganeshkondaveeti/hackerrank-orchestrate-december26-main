"""Pydantic models.

- **Data (P1):** one model per dataset record, plus the labeled snapshots that ``AsOfView``
  returns. Every record exposes ``source_id``, the ID an output cites for it. Frozen.
- **Request facts (P2/P4):** what request understanding extracts from the question. The
  guardrails and calculators read them; P4 fills them. An empty ``RequestFacts()`` is valid.
- **Output contract (P2):** mirrors ``dataset/output_json.md``. ``Plan`` is the agent's
  submission and ``OutputRow`` is one row of ``output.csv``.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated, Any, ClassVar, Literal

from pydantic import (
    BaseModel, ConfigDict, Field, SerializationInfo, SerializerFunctionWrapHandler, computed_field,
    model_serializer, model_validator,
)

Objective = Literal["cost_per_outcome", "net_value", "max_confirmed_outcomes"]
Operator = Literal["<=", ">="]
RequestSet = Literal["scored", "sample"]


class Status(StrEnum):
    """Status labels for a metric value (architecture §5.2 rule 3)."""

    CONFIRMED = "confirmed"
    PENDING = "pending"
    UNAVAILABLE = "unavailable"
    PARTIAL_WINDOW = "partial_window"
    PROJECTED = "projected"


class MediaType(StrEnum):
    TEXT = "text"          # empty media_path: copy and CTA only
    IMAGE = "image"
    CAROUSEL = "carousel"  # several images, in card order
    VIDEO = "video"
    MISSING = "missing"    # a listed file is not on disk


class LimitState(StrEnum):
    """Where a visible ad limit stands at the cutoff (rule Q2)."""

    CURRENT = "current"        # the limit that applies today
    SUPERSEDED = "superseded"  # replaced by a later effective limit
    UPCOMING = "upcoming"      # reported in time, effective after the cutoff


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- Requests and briefs -------------------------------------------------------------------


class Request(Record):
    case_id: str
    campaign_id: str
    question: str
    as_of: date
    decision_deadline: date
    budget_usd: float = Field(ge=0)
    objective: Objective
    success_event: str
    outcome_value_usd: float | None = None
    incentive_cost_usd: float | None = None
    secondary_metric: str
    secondary_operator: Operator
    secondary_limit_pct: float
    request_set: RequestSet

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.case_id


class Brief(Record):
    campaign_id: str
    brand: str
    headline: str
    about: str
    primary_metric_text: str
    qualifying_outcome: str
    total_budget_usd: float = Field(ge=0)
    testing_allowance_usd: float = Field(ge=0)
    decision_deadline_text: str
    file_name: str
    raw_markdown: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.campaign_id


# --- Dataset rows --------------------------------------------------------------------------


class Scope(Record):
    scope_id: str
    case_id: str | None  # None for peer scopes
    country: str
    region: str | None
    audience: str
    platform: str
    channel: str
    device: str | None
    os: str | None
    language: str | None
    age_band: str | None
    eligible: bool | None
    max_spend_usd: float | None  # caps the total across all ads in the scope; None = no cap

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.scope_id

    @property
    def is_peer(self) -> bool:
        return self.case_id is None


class Creative(Record):
    ad_id: str
    campaign_id: str
    brand: str
    ad_source: Literal["campaign", "peer"]
    ad_copy: str | None
    cta: str | None
    media_paths: tuple[str, ...]  # relative to the dataset folder, in card order
    media_type: MediaType

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.ad_id


class Delivery(Record):
    delivery_id: str
    scope_id: str
    ad_id: str
    delivery_date: date
    impressions: int
    clicks: int
    interactions: int | None
    video_starts: int | None
    spend_usd: float

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.delivery_id


class OutcomeReport(Record):
    """One raw outcome snapshot row. ``settles_on`` set means the count is still pending."""

    report_id: str
    delivery_id: str
    event: str
    stage: Literal["funnel", "outcome"]
    count: int | None
    reported_on: date
    settles_on: date | None
    measurement_definition: str | None


class SecondaryReport(Record):
    """One raw secondary snapshot row. ``settles_on`` set means the numerator is pending."""

    report_id: str
    delivery_id: str
    metric: str
    numerator: int | None
    denominator: int | None
    window_days: int
    reported_on: date
    settles_on: date | None


class AdLimit(Record):
    limit_id: str
    scope_id: str
    ad_id: str
    max_spend_usd: float | None
    remaining_capacity: int | None
    effective_on: date
    reported_on: date
    reason: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.limit_id

    @property
    def hard_stop(self) -> bool:
        """A cap of 0 dollars or 0 units stops the pair (EC-LIM-03)."""
        return self.max_spend_usd == 0 or self.remaining_capacity == 0


class AbArm(Record):
    comparison_id: str
    arm_id: str
    delivery_id: str
    assignment_method: str
    changed_element: str
    held_fixed: str
    reported_on: date

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.arm_id


class VideoSegment(Record):
    segment_report_id: str
    delivery_id: str
    segment_start_ms: int
    segment_end_ms: int
    playbacks_at_start: int
    playbacks_at_end: int
    cta_clicks: int | None
    reported_on: date

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str:
        return self.segment_report_id


# --- Labeled snapshots (AsOfView output) ---------------------------------------------------


class OutcomeSnapshot(Record):
    """The latest visible snapshot for a (delivery, event), with its status.

    ``report_id`` is None when no snapshot is visible (status ``unavailable``).
    """

    delivery_id: str
    event: str
    status: Status
    report_id: str | None = None
    stage: Literal["funnel", "outcome"] | None = None
    count: int | None = None
    reported_on: date | None = None
    settles_on: date | None = None
    measurement_definition: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str | None:
        return self.report_id


class SecondarySnapshot(Record):
    """The latest visible snapshot for a (delivery, metric), with its status.

    ``stated_window_days`` is the metric's stated review window, when one is known (Q7).
    """

    delivery_id: str
    metric: str
    status: Status
    report_id: str | None = None
    numerator: int | None = None
    denominator: int | None = None
    window_days: int | None = None
    stated_window_days: int | None = None
    reported_on: date | None = None
    settles_on: date | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def source_id(self) -> str | None:
        return self.report_id


# --- Request facts (extracted from the question in P4) -------------------------------------

AskKind = Literal[
    "allocation", "cushion_pp", "per_100_spend", "sensitivity", "creative_brief", "opening_test",
    "explain_block", "pending_candidate", "peer_benchmark_check", "language_check", "projection",
    "other",
]


class Fact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


_ASK_KINDS = frozenset({
    "allocation", "cushion_pp", "per_100_spend", "sensitivity", "creative_brief", "opening_test",
    "explain_block", "pending_candidate", "peer_benchmark_check", "language_check", "projection",
    "other",
})


class Ask(Fact):
    kind: AskKind
    description: str

    @model_validator(mode="before")
    @classmethod
    def _unknown_kind_is_other(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("kind") not in _ASK_KINDS:
            return {**data, "kind": "other"}
        return data


class ValueTerm(Fact):
    """A per-ad value per qualifying outcome stated in the question (EC-REQ-01 to EC-REQ-03)."""

    ad_id: str
    value_usd: float
    published_on: date | None = None
    effective_on: date | None = None
    net_of: str | None = None  # what the term already accounts for, e.g. returns

    @model_validator(mode="before")
    @classmethod
    def _blank_dates(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        for key in ("published_on", "effective_on", "net_of"):
            if cleaned.get(key) == "":
                cleaned[key] = None
        return cleaned

    def visible(self, as_of: date) -> bool:
        return all(d is None or d <= as_of for d in (self.published_on, self.effective_on))


class TestPricing(Fact):
    __test__ = False  # not a pytest test class

    per_arm_usd: float | None = None
    one_time_fees_usd: float = 0.0
    min_per_arm_usd: float | None = None


class BlockQuote(Fact):
    """A quoted, all-or-nothing block amount for an ad (EC-REQ-15)."""

    ad_id: str
    scope_id: str | None = None
    block_usd: float


class AllocationDirectives(Fact):
    single_lead: bool = False            # at most one ad funded (EC-REQ-09)
    max_placements: int | None = None    # at most this many allocations
    named_markets: tuple[str, ...] = ()  # recorded for the agent; not enforced
    fill_to_cap: bool = False            # funded pairs filled to their binding cap (EC-REQ-10)
    reserve_usd: float | None = None     # leave at least this much unallocated
    single_block: bool = False           # one complete quoted block or none (EC-REQ-15)
    other: tuple[str, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def _blank_lists(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        for key in ("named_markets", "other"):
            if cleaned.get(key) is None:
                cleaned[key] = []
        return cleaned


class RequestFacts(Fact):
    asks: tuple[Ask, ...] = ()
    value_terms: tuple[ValueTerm, ...] = ()
    test_pricing: TestPricing | None = None
    result_needed_by: date | None = None
    directives: AllocationDirectives = AllocationDirectives()
    block_quotes: tuple[BlockQuote, ...] = ()
    projection_rule: str | None = None
    counting_rule: str | None = None
    named_ads: tuple[str, ...] = ()
    named_scopes: tuple[str, ...] = ()
    stated_secondary_window_days: int | None = None

    @model_validator(mode="before")
    @classmethod
    def _blank_collections(cls, data: Any) -> Any:
        """Extraction sometimes sends null for an empty list."""
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        for key in ("asks", "value_terms", "block_quotes", "named_ads", "named_scopes"):
            if cleaned.get(key) is None:
                cleaned[key] = []
        if cleaned.get("directives") is None:
            cleaned["directives"] = {}
        for key in ("result_needed_by", "projection_rule", "counting_rule", "test_pricing"):
            if cleaned.get(key) == "":
                cleaned[key] = None
        return cleaned


# --- Output contract (dataset/output_json.md) ----------------------------------------------


class OutModel(BaseModel):
    """Base for output objects.

    Optional extra fields listed in ``_omit_if_none`` are left out of the JSON when they are
    None, as the guide asks ("leave them out rather than set them to null"). Fields that the
    guide requires stay in the JSON even when null (``value``, ``meets_limit``, ...).
    """

    model_config = ConfigDict(extra="forbid")
    _omit_if_none: ClassVar[frozenset[str]] = frozenset()

    @model_serializer(mode="wrap")
    def _drop_empty_extras(self, handler: SerializerFunctionWrapHandler, info: SerializationInfo) -> Any:
        data = handler(self)
        if isinstance(data, dict):
            for key in self._omit_if_none:
                if key in data and data[key] is None:
                    del data[key]
        return data


class ScopeRef(OutModel):
    scope_id: str


class Allocation(OutModel):
    ad_variant_id: str
    scope: ScopeRef
    allocation_usd: float  # whole dollars; check_plan rejects fractions (NON_INTEGER_AMOUNT)


class MetricValue(OutModel):
    _omit_if_none = frozenset({"numerator", "denominator"})

    name: str
    value: float | None
    unit: str
    status: Status
    numerator: float | None = None
    denominator: float | None = None


class SecondaryValue(MetricValue):
    operator: Operator
    limit: float
    meets_limit: bool | None

    @model_validator(mode="after")
    def _meets_limit_matches_status(self) -> SecondaryValue:
        # EV-C08: a boolean only when the rate is confirmed, null otherwise.
        if self.status == Status.CONFIRMED and self.meets_limit is None:
            raise ValueError("meets_limit must be true or false when the secondary is confirmed")
        if self.status != Status.CONFIRMED and self.meets_limit is not None:
            raise ValueError(f"meets_limit must be null when the secondary is {self.status.value}")
        return self


class DecisionMetric(OutModel):
    _omit_if_none = frozenset({"spend_usd", "qualifying_outcomes"})

    ad_variant_id: str
    scope: ScopeRef
    primary: MetricValue
    secondary: SecondaryValue
    spend_usd: float | None = None
    qualifying_outcomes: float | None = None


class CreativeRecommendation(OutModel):
    _omit_if_none = frozenset({"reference", "reason", "source_id"})

    ad_variant_id: str | None
    element: str
    proposed_change: str
    reference: str | None = None
    reason: str | None = None
    source_id: str | None = None


class AnalyzedComparison(OutModel):
    _omit_if_none = frozenset({"decision_rule"})

    status: Literal["analyzed"]
    comparison_id: str = Field(min_length=1)
    arms: list[str]
    varied: list[str]
    held_fixed: list[str]
    finding: str = Field(min_length=1)
    decision_rule: str | None = None


FEASIBILITY_FIELDS = ("estimated_cost_usd", "available_for_test_usd", "fits_budget")
TIMING_FIELDS = (
    "per_arm_usd", "one_time_fees_usd", "min_per_arm_usd", "per_arm_affordable_usd",
    "shortfall_usd", "shortfall_per_arm_usd", "sample_size_per_arm", "delivery_days",
    "settle_days", "start_on", "result_ready_on", "result_needed_by",
)
# Test inputs that only a priced request can supply.
PRICE_FIELDS = (
    "per_arm_usd", "one_time_fees_usd", "min_per_arm_usd", "per_arm_affordable_usd",
    "shortfall_usd", "shortfall_per_arm_usd",
)


class ProposedComparison(OutModel):
    _omit_if_none = frozenset({"finding", *FEASIBILITY_FIELDS, "fits_deadline", *TIMING_FIELDS})

    status: Literal["proposed"]
    comparison_id: None
    arms: list[str]
    varied: list[str]
    held_fixed: list[str]
    decision_rule: str = Field(min_length=1)
    finding: str | None = None
    estimated_cost_usd: float | None = None
    available_for_test_usd: float | None = None
    fits_budget: bool | None = None
    fits_deadline: bool | None = None
    per_arm_usd: float | None = None
    one_time_fees_usd: float | None = None
    min_per_arm_usd: float | None = None
    per_arm_affordable_usd: float | None = None
    shortfall_usd: float | None = None
    shortfall_per_arm_usd: float | None = None
    sample_size_per_arm: int | None = None
    delivery_days: int | None = None
    settle_days: int | None = None
    start_on: date | None = None
    result_ready_on: date | None = None
    result_needed_by: date | None = None


Comparison = Annotated[AnalyzedComparison | ProposedComparison, Field(discriminator="status")]


class EvidenceRef(OutModel):
    source_id: str = Field(min_length=1)
    detail: str


class Plan(OutModel):
    """The agent's submission. ``calc_result_ids`` lists the calculator results its numbers
    come from, for reconciliation (P5). ``unallocated_budget_usd`` is recomputed on output."""

    _omit_if_none = frozenset({"unallocated_budget_usd"})

    allocations: list[Allocation] = []
    decision_metrics: list[DecisionMetric] = []
    creative_recommendations: list[CreativeRecommendation] = []
    comparisons: list[Comparison] = []
    evidence_refs: list[EvidenceRef] = []
    rationale: str = ""
    unallocated_budget_usd: float | None = None
    calc_result_ids: list[str] = []

    def to_output_row(self, case_id: str, budget_usd: float) -> OutputRow:
        spent = sum(a.allocation_usd for a in self.allocations)
        return OutputRow(
            case_id=case_id, allocations=self.allocations,
            unallocated_budget_usd=round(budget_usd - spent, 2),
            decision_metrics=self.decision_metrics,
            creative_recommendations=self.creative_recommendations,
            comparisons=self.comparisons, evidence_refs=self.evidence_refs,
            rationale=self.rationale)


class OutputRow(OutModel):
    """One row of output.csv. The CSV cell for each list field is ``<field>_json``."""

    case_id: str = Field(min_length=1)
    allocations: list[Allocation]
    unallocated_budget_usd: float = Field(ge=0)
    decision_metrics: list[DecisionMetric]
    creative_recommendations: list[CreativeRecommendation]
    comparisons: list[Comparison]
    evidence_refs: list[EvidenceRef]
    rationale: str = Field(min_length=1)
