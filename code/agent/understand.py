"""Turn a request question into checked RequestFacts (architecture §6A).

The model extracts. This module then drops an ad that is not in the campaign,
a scope or market that is not in the case, and a value term that is not yet
visible. The structured budget column wins when the question names a different
dollar amount. When the question states no test price, a visible ad-limit record of
the case that states one per-arm price and its setup fee supplies it (``limit_test_pricing``).
Dropped and added items are written as notes on the case trace.
"""

from __future__ import annotations

import re

from agent.data.asof import AsOfView
from agent.llm.client import LLM
from agent.llm.prompts import load_prompt
from agent.models import BlockQuote, Brief, Request, RequestFacts, TestPricing, ValueTerm

_MONEY = re.compile(r"(?<![A-Za-z0-9])\$(\d+(?:\.\d+)?)(?![A-Za-z0-9])")
_NUMBER = re.compile(r"(?<![A-Za-z0-9$])(\d+(?:\.\d+)?%?)(?![A-Za-z0-9])")
_DATE = re.compile(
    r"\b(\d{4}-\d{2}-\d{2})\b"
    r"|\b(\d{1,2}/\d{1,2}/\d{2,4})\b"
    r"|\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:,\s*\d{4})?)\b",
    re.IGNORECASE,
)
_MONEY_EPS = 0.005
# A signed test price in an ad-limit record: "$22 for each arm", "Media is $23 per arm".
_LIMIT_PER_ARM = re.compile(r"\$(\d+(?:\.\d+)?)\s+(?:per arm|for each arm)\b", re.IGNORECASE)
_LIMIT_FEE = re.compile(
    r"\bsetup\s+(?:is|costs|of)\s+\$(\d+(?:\.\d+)?)|\$(\d+(?:\.\d+)?)\s+(?:one[-\s]time\s+)?setup\b",
    re.IGNORECASE,
)
_LIMIT_NO_FEE = re.compile(r"\bno setup (?:charge|fee|cost)\b", re.IGNORECASE)
_LIMIT_FLOOR = re.compile(r"\b(?:floor|minimum|at least)\b", re.IGNORECASE)
_DIMENSIONS = ("country", "region", "audience", "platform", "channel", "device", "os", "language", "age_band")


def question_literals(question: str) -> tuple[str, ...]:
    """Dollar amounts, standalone numbers and dates. Digits inside a word do not count."""
    found = [f"${match.group(1)}" for match in _MONEY.finditer(question)]
    found.extend(match.group(1) for match in _NUMBER.finditer(question))
    for match in _DATE.finditer(question):
        found.append(next(group for group in match.groups() if group))
    return tuple(found)


def missing_literals(question: str, facts: RequestFacts) -> tuple[str, ...]:
    """Literals from the question that do not appear in the facts."""
    blob = facts.model_dump_json()
    missing: list[str] = []
    for token in question_literals(question):
        core = token[1:] if token.startswith("$") else token.rstrip("%")
        if not re.search(rf"(?<!\d){re.escape(core)}(?!\d)", blob):
            missing.append(token)
    return tuple(missing)


def check_facts(facts: RequestFacts, req: Request, view: AsOfView) -> tuple[RequestFacts, tuple[str, ...]]:
    """Drop facts the case cannot support. The returned notes are what the trace records."""
    notes: list[str] = []
    ads = _campaign_ad_ids(view)
    with view.unrecorded():
        scopes = view.scopes()
    scope_ids = {scope.scope_id for scope in scopes}

    def keep_ad(ad_id: str, where: str) -> bool:
        if ad_id in ads:
            return True
        notes.append(f"dropped {where} {ad_id}: not an ad of this campaign")
        return False

    terms: list[ValueTerm] = []
    for term in facts.value_terms:
        if not keep_ad(term.ad_id, "value term"):
            continue
        if term.published_on is not None and term.published_on > req.as_of:
            notes.append(
                f"dropped value term for {term.ad_id}: published {term.published_on.isoformat()} "
                f"is after {req.as_of.isoformat()}"
            )
            continue
        if term.effective_on is not None and term.effective_on > req.as_of:
            notes.append(
                f"value term for {term.ad_id} effective {term.effective_on.isoformat()} is after "
                f"{req.as_of.isoformat()}; not used for today's ranking; what would change the plan"
            )
            continue
        terms.append(term)

    named_ads = tuple(ad_id for ad_id in _unique(facts.named_ads) if keep_ad(ad_id, "named ad"))
    named_scopes: list[str] = []
    for scope_id in _unique(facts.named_scopes):
        if scope_id in scope_ids:
            named_scopes.append(scope_id)
        else:
            notes.append(f"dropped scope {scope_id}: not a scope of this case")

    markets: list[str] = []
    for market in _unique(facts.directives.named_markets):
        if _market_in_scopes(market, scopes):
            markets.append(market)
        else:
            notes.append(f"dropped market {market}: not a dimension of this case")

    quotes: list[BlockQuote] = []
    for quote in facts.block_quotes:
        if not keep_ad(quote.ad_id, "block quote"):
            continue
        if quote.scope_id is not None and quote.scope_id not in scope_ids:
            notes.append(f"dropped block quote for {quote.ad_id}: scope {quote.scope_id} is not in this case")
            continue
        quotes.append(quote)

    notes.extend(_budget_notes(req, facts))
    pricing = facts.test_pricing
    if pricing is None:
        pricing, note = limit_test_pricing(view)
        if note:
            notes.append(note)
    directives = facts.directives.model_copy(update={"named_markets": tuple(markets)})
    checked = facts.model_copy(update={
        "value_terms": tuple(terms),
        "named_ads": named_ads,
        "named_scopes": tuple(named_scopes),
        "block_quotes": tuple(quotes),
        "directives": directives,
        "test_pricing": pricing,
    })
    return checked, tuple(notes)


def limit_test_pricing(view: AsOfView) -> tuple[TestPricing | None, str | None]:
    """The test price a visible ad-limit record of the case states, when the question gives none.

    A record counts only when it states a per-arm price ("$22 for each arm", "$23 per arm") and
    either a setup fee or "no setup charge". A price called a floor or minimum is also the minimum
    per arm. Records that disagree, or a per-arm figure with no word on the fee, give nothing:
    the agent must not invent test inputs.
    """
    with view.unrecorded():
        limits = view.ad_limits()
    found: dict[tuple[float, float, bool], list[str]] = {}
    for lim in limits:
        per_arm = _LIMIT_PER_ARM.search(lim.reason)
        if not per_arm:
            continue
        fee = _LIMIT_FEE.search(lim.reason)
        if fee:
            fee_usd = float(fee.group(1) or fee.group(2))
        elif _LIMIT_NO_FEE.search(lim.reason):
            fee_usd = 0.0
        else:
            continue
        key = (float(per_arm.group(1)), fee_usd, bool(_LIMIT_FLOOR.search(lim.reason)))
        found.setdefault(key, []).append(lim.limit_id)
    if len(found) != 1:
        if found:
            return None, f"ad-limit records state different test prices ({sorted(found)}); none used"
        return None, None
    (per_arm_usd, fee_usd, floor), ids = next(iter(found.items()))
    pricing = TestPricing(per_arm_usd=per_arm_usd, one_time_fees_usd=fee_usd,
                          min_per_arm_usd=per_arm_usd if floor else None)
    return pricing, (f"test price from {', '.join(sorted(ids))}: ${per_arm_usd:g} per arm, "
                     f"${fee_usd:g} one-time{' (minimum per arm)' if floor else ''}; the question states none")


async def understand(
    req: Request,
    brief: Brief,
    view: AsOfView,
    *,
    llm: LLM | None = None,
) -> RequestFacts:
    """Extract RequestFacts for one request and drop anything the case cannot use."""
    if llm is None:
        from agent.config import load_settings

        llm = LLM(load_settings(), run_id="understand")
    raw, _record = await llm.parse(
        "understand",
        load_prompt("understand.md"),
        [{"role": "user", "content": case_packet(req, brief, view)}],
        RequestFacts,
        case_id=req.case_id,
    )
    checked, notes = check_facts(raw, req, view)
    if notes:
        trace = llm.case_trace(req.case_id)
        for note in notes:
            trace.add_note(note)
        trace.write(llm.traces_dir)
    return checked


def case_packet(req: Request, brief: Brief, view: AsOfView) -> str:
    """The user message. Ids come from the case, not from the prompt file."""
    value = "null" if req.outcome_value_usd is None else f"{req.outcome_value_usd:g}"
    lines = [
        f"as_of: {req.as_of.isoformat()}",
        f"budget_usd: {req.budget_usd:g}",
        f"objective: {req.objective}",
        f"decision_deadline: {req.decision_deadline.isoformat()}",
        f"outcome_value_usd: {value}",
        f"secondary_metric: {req.secondary_metric}",
        f"secondary_operator: {req.secondary_operator}",
        f"secondary_limit_pct: {req.secondary_limit_pct:g}",
        f"qualifying_outcome: {brief.qualifying_outcome}",
        "ads:",
    ]
    ads = [ad for ad in view.store.creatives.values() if ad.campaign_id == req.campaign_id]
    for ad in sorted(ads, key=lambda item: item.ad_id):
        lines.append(f"- {ad.ad_id} | {ad.ad_source}")
    lines.append("scopes:")
    with view.unrecorded():
        scopes = view.scopes()
        delivered = {
            scope.scope_id: [item.ad_id for item in view.deliveries(scope.scope_id)]
            for scope in scopes
        }
    for scope in scopes:
        dims = " | ".join(getattr(scope, name) or "" for name in _DIMENSIONS)
        ad_ids = ", ".join(delivered[scope.scope_id])
        lines.append(f"- {scope.scope_id} | {dims} | ads: {ad_ids}")
    lines.append("question:")
    lines.append(req.question)
    return "\n".join(lines)


def _campaign_ad_ids(view: AsOfView) -> set[str]:
    return {
        ad.ad_id for ad in view.store.creatives.values()
        if ad.campaign_id == view.request.campaign_id
    }


def _unique(items: tuple[str, ...]) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            ordered.append(item)
    return tuple(ordered)


def _norm(text: str) -> str:
    return re.sub(r"[\s_\-–—]+", " ", text.casefold()).strip()


def _market_in_scopes(market: str, scopes) -> bool:
    needle = _norm(market)
    if not needle:
        return False
    for scope in scopes:
        for name in _DIMENSIONS:
            raw = getattr(scope, name)
            if not raw:
                continue
            hay = _norm(raw)
            if hay == needle or re.search(rf"(?<!\w){re.escape(needle)}(?!\w)", hay):
                return True
    return False


def _close(left: float, right: float) -> bool:
    return abs(left - right) <= _MONEY_EPS


def _accounted_amounts(req: Request, facts: RequestFacts) -> list[float]:
    amounts = [req.budget_usd]
    amounts.extend(term.value_usd for term in facts.value_terms)
    pricing = facts.test_pricing
    if pricing is not None:
        amounts.extend(value for value in (pricing.per_arm_usd, pricing.one_time_fees_usd, pricing.min_per_arm_usd) if value is not None)
    amounts.extend(quote.block_usd for quote in facts.block_quotes)
    if facts.directives.reserve_usd is not None:
        amounts.append(facts.directives.reserve_usd)
    return amounts


def _budget_notes(req: Request, facts: RequestFacts) -> tuple[str, ...]:
    """A dollar figure in the question that is not the budget column and not another extracted amount."""
    accounted = _accounted_amounts(req, facts)
    notes: list[str] = []
    seen: set[str] = set()
    for match in _MONEY.finditer(req.question):
        amount = float(match.group(1))
        label = match.group(1)
        if label in seen or any(_close(amount, known) for known in accounted):
            continue
        seen.add(label)
        notes.append(
            f"question states ${label}; budget_usd {req.budget_usd:g} is the budget that wins"
        )
    return tuple(notes)
