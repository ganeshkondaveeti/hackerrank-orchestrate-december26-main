"""Request understanding: visibility, scope checks, and the budget column."""

from __future__ import annotations

from datetime import timedelta

from pathlib import Path

from agent.data.asof import AsOfView
from agent.io.trace import CallRecord, CaseTrace
from agent.llm.prompts import load_prompt
from agent.models import AllocationDirectives, Ask, RequestFacts, ValueTerm
from agent.understand import check_facts, missing_literals, question_literals, understand


class _FakeLLM:
    def __init__(self, facts: RequestFacts, traces_dir) -> None:
        self.facts = facts
        self.traces_dir = traces_dir
        self.prompts: list[str] = []
        self._traces: dict[str, CaseTrace] = {}

    async def parse(self, role, system, messages, output_model, **kwargs):
        self.prompts.append(system)
        assert role == "understand"
        assert kwargs["case_id"]
        record = CallRecord(
            role=role, model="fake", case_id=kwargs["case_id"],
            input_tokens=1, output_tokens=1, cache_creation_input_tokens=0,
            cache_read_input_tokens=0, batch=False, cache_hit=False,
            latency_ms=1, stop_reason="end_turn", prompt_hash="p",
        )
        return output_model.model_validate(self.facts.model_dump(mode="json")), record

    def case_trace(self, case_id: str) -> CaseTrace:
        trace = self._traces.get(case_id)
        if trace is None:
            trace = CaseTrace(case_id=case_id)
            self._traces[case_id] = trace
        return trace


def test_prompt_has_two_invented_examples() -> None:
    body = load_prompt("understand.md")
    assert "Example 1" in body and "Example 2" in body
    assert "version:" not in body.splitlines()[0]


def test_literals_ignore_digits_inside_a_word() -> None:
    assert question_literals("Fold8 and the $90 buy, plus 30 requests") == ("$90", "30")
    facts = RequestFacts(asks=(Ask(kind="allocation", description="Split the $90"),))
    assert missing_literals("Split the $90 and the 30 requests", facts) == ("30",)


async def test_future_terms_dropped(view_for, tmp_path) -> None:
    view = view_for("case_01")
    ad_id = view.campaign_ads()[0].ad_id
    as_of = view.request.as_of
    facts = RequestFacts(value_terms=(
        ValueTerm(ad_id=ad_id, value_usd=4, published_on=as_of, effective_on=as_of + timedelta(days=1)),
        ValueTerm(ad_id=ad_id, value_usd=5, published_on=as_of + timedelta(days=2)),
        ValueTerm(ad_id=ad_id, value_usd=6, published_on=as_of, effective_on=as_of),
    ))
    llm = _FakeLLM(facts, tmp_path)
    checked = await understand(view.request, view.brief(), view, llm=llm)
    assert [term.value_usd for term in checked.value_terms] == [6]
    notes = " ".join(llm.case_trace(view.request.case_id).notes)
    assert "what would change the plan" in notes
    assert "published" in notes


async def test_unknown_entity(view_for, tmp_path) -> None:
    view = view_for("case_01")
    facts = RequestFacts(
        named_ads=("not-an-ad",),
        named_scopes=("not-a-scope",),
        directives=AllocationDirectives(named_markets=("Nowhereville",)),
    )
    llm = _FakeLLM(facts, tmp_path)
    brief = view.brief()
    checked = await understand(view.request, brief, view, llm=llm)
    assert checked.named_ads == ()
    assert checked.named_scopes == ()
    assert checked.directives.named_markets == ()
    notes = " ".join(llm.case_trace(view.request.case_id).notes)
    assert "not-an-ad" in notes and "not-a-scope" in notes and "Nowhereville" in notes


async def test_budget_conflict(view_for, tmp_path) -> None:
    view = view_for("case_01")
    req = view.request.model_copy(update={"question": "Use a budget of $999 for this buy."})
    llm = _FakeLLM(RequestFacts(), tmp_path)
    checked = await understand(req, view.brief(), view, llm=llm)
    assert checked.value_terms == ()
    assert req.budget_usd == view.request.budget_usd
    notes = " ".join(llm.case_trace(req.case_id).notes)
    assert "$999" in notes and "budget_usd" in notes and "wins" in notes


def test_sample_facts_keep_the_numbers(store) -> None:
    root = Path(__file__).resolve().parent / "fixtures" / "facts"
    samples = sorted((req for req in store.requests.values() if req.request_set == "sample"), key=lambda req: req.case_id)
    assert len(samples) == 37
    total = missed = 0
    for req in samples:
        facts = RequestFacts.model_validate_json((root / f"{req.case_id}.json").read_text(encoding="utf-8"))
        view = AsOfView(store, req)
        again, _notes = check_facts(facts, req, view)
        assert again == facts
        literals = question_literals(req.question)
        total += len(literals)
        missed += len(missing_literals(req.question, facts))
    assert total == 14
    assert (total - missed) / total >= 0.95


async def test_matching_budget_is_not_a_conflict(view_for, tmp_path) -> None:
    view = view_for("case_01")
    amount = f"{view.request.budget_usd:g}"
    req = view.request.model_copy(update={"question": f"Split the ${amount} across the bookable placements."})
    llm = _FakeLLM(RequestFacts(asks=(Ask(kind="allocation", description=f"Split the ${amount}"),)), tmp_path)
    await understand(req, view.brief(), view, llm=llm)
    assert llm.case_trace(req.case_id).notes == []


# --- test price from a signed ad-limit record (P9: the question points to the record) ------------

def test_limit_record_supplies_the_test_price(view_for) -> None:
    from agent.understand import limit_test_pricing

    pricing, note = limit_test_pricing(view_for("case_50"))  # "$22 for each arm ... setup is $6 once"
    assert (pricing.per_arm_usd, pricing.one_time_fees_usd, pricing.min_per_arm_usd) == (22.0, 6.0, 22.0)
    assert "ad-limit_10" in note
    pricing, _note = limit_test_pricing(view_for("case_138"))  # "$23 per arm with no setup charge"
    assert (pricing.per_arm_usd, pricing.one_time_fees_usd, pricing.min_per_arm_usd) == (23.0, 0.0, None)
    assert limit_test_pricing(view_for("case_433")) == (None, None)  # slot totals, not a per-arm price


def test_check_facts_fills_only_a_missing_test_price(store, view_for) -> None:
    from agent.models import TestPricing

    view = view_for("case_50")
    checked, notes = check_facts(RequestFacts(), view.request, view)
    assert checked.test_pricing == TestPricing(per_arm_usd=22.0, one_time_fees_usd=6.0, min_per_arm_usd=22.0)
    assert any("test price from ad-limit_10" in n for n in notes)
    stated = TestPricing(per_arm_usd=30.0, one_time_fees_usd=0.0)
    checked, _ = check_facts(RequestFacts(test_pricing=stated), view.request, view)
    assert checked.test_pricing == stated  # the question's own price wins


class _LimitsView:
    def __init__(self, *reasons: str) -> None:
        from datetime import date

        from agent.models import AdLimit

        self._limits = [AdLimit(limit_id=f"lim_{i}", scope_id="s", ad_id="a", max_spend_usd=None,
                                remaining_capacity=None, effective_on=date(2026, 1, 1),
                                reported_on=date(2026, 1, 1), reason=text)
                        for i, text in enumerate(reasons)]

    def unrecorded(self):
        from contextlib import nullcontext

        return nullcontext()

    def ad_limits(self):
        return self._limits


def test_limit_pricing_refuses_block_prices_conflicts_and_unstated_fees() -> None:
    from agent.understand import limit_test_pricing

    block = "Signed indivisible booking: $131 total. This is the full block price, not a per-arm test fee."
    assert limit_test_pricing(_LimitsView(block)) == (None, None)
    assert limit_test_pricing(_LimitsView("Media is $23 per arm."))[0] is None  # fee not stated
    pricing, note = limit_test_pricing(_LimitsView("Media is $23 per arm with no setup charge.",
                                                   "Media is $25 per arm with no setup charge."))
    assert pricing is None and "different test prices" in note
    same = "Media is $23 per arm with no setup charge."
    assert limit_test_pricing(_LimitsView(same, same))[0].per_arm_usd == 23.0
