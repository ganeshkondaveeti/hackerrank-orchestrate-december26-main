"""P6: completed A/B tests (architecture §10.1; EC-AB-01, -02, -06, -08)."""

from __future__ import annotations

from collections import Counter

from agent.config import load_settings
from agent.llm.client import LLMError
from agent.tools.ab_tools import AbDesign, AbReader
from agent.tools.registry import dispatch


class FakeTextLLM:
    def __init__(self, design: AbDesign | None = None, fail: Exception | None = None) -> None:
        self.settings = load_settings(environ={})
        self.design = design or AbDesign(varied=["attachment"], held_fixed=["copy", "audience"],
                                         isolates_single_element=True, reason="one change", randomized=True)
        self.fail = fail
        self.calls: list[dict] = []

    async def parse(self, role, system, messages, output_model, images=None, *, case_id=None, **_):
        self.calls.append({"role": role, "text": messages[0]["content"][0]["text"], "case_id": case_id})
        if self.fail is not None:
            raise self.fail
        return self.design, None


def _first_test(ctx) -> str:
    return ctx.view.ab_arms()[0].comparison_id


async def test_the_sample_test_matches_the_worked_finding(ctx_for) -> None:
    """Video $6 with 12% uninstalls misses the 10% limit; text $9 with 4% passes."""
    ctx = ctx_for("case_01")
    result, is_error = await dispatch(ctx, "analyze_ab_test", {"comparison_id": _first_test(ctx)})
    assert not is_error
    arms = {a["deliveries"][0]["media_type"]: a["metrics"] for a in result["arms"]}
    assert arms["video"]["primary"]["value"] == 6.0 and arms["text"]["primary"]["value"] == 9.0
    assert arms["video"]["secondary"]["value"] == 12.0 and arms["video"]["secondary"]["meets_limit"] is False
    assert arms["text"]["secondary"]["value"] == 4.0 and arms["text"]["secondary"]["meets_limit"] is True
    for m in arms.values():
        assert m["result_id"] in ctx.ledger
    assert result["result_id"] in ctx.ledger
    assert result["design"] is None and "Design reading unavailable" in result["notes"][0]


async def test_the_design_is_read_once_per_test_text_across_cases(ctx_for) -> None:
    llm = FakeTextLLM()
    reader = AbReader(llm)
    for _ in range(2):
        ctx = ctx_for("case_01")
        ctx.ab_reader = reader
        result, _ = await dispatch(ctx, "analyze_ab_test", {"comparison_id": _first_test(ctx)})
        assert result["design"]["isolates_single_element"] is True
    assert len(llm.calls) == 1 and llm.calls[0]["role"] == "ab_text"
    assert "arm_01:" in llm.calls[0]["text"] and "held fixed:" in llm.calls[0]["text"]


async def test_a_multi_change_design_is_passed_through(ctx_for) -> None:
    ctx = ctx_for("case_01")
    ctx.ab_reader = AbReader(FakeTextLLM(AbDesign(varied=["image", "flavor"], isolates_single_element=False,
                                                  reason="two elements changed")))
    result, _ = await dispatch(ctx, "analyze_ab_test", {"comparison_id": _first_test(ctx)})
    assert result["design"]["isolates_single_element"] is False and result["design"]["varied"] == ["image", "flavor"]


async def test_a_design_failure_still_returns_the_arm_metrics(ctx_for) -> None:
    ctx = ctx_for("case_01")
    ctx.ab_reader = AbReader(FakeTextLLM(fail=LLMError("unusable")))
    result, is_error = await dispatch(ctx, "analyze_ab_test", {"comparison_id": _first_test(ctx)})
    assert not is_error and result["design"] is None and all("result_id" in a["metrics"] for a in result["arms"])


async def test_an_arm_with_several_deliveries_lists_each_one(store, ctx_for) -> None:
    for req in sorted(store.requests.values(), key=lambda r: r.case_id):
        ctx = ctx_for(req.case_id)
        arms = ctx.view.ab_arms()
        per_arm = Counter((a.comparison_id, a.arm_id) for a in arms)
        multi = [k for k, n in per_arm.items() if n > 1]
        if multi:
            break
    else:
        raise AssertionError("no visible multi-delivery arm in the dataset")
    cid, arm_id = multi[0]
    result, _ = await dispatch(ctx, "analyze_ab_test", {"comparison_id": cid})
    arm = next(a for a in result["arms"] if a["arm_id"] == arm_id)
    assert len(arm["deliveries"]) == len(arm["per_delivery"]) == per_arm[(cid, arm_id)]
    assert "assignment_method" in arm  # the raw text stays available (EC-AB-08)


async def test_get_ab_test_lists_by_delivery_and_hides_later_tests(ctx_for) -> None:
    ctx = ctx_for("case_01")
    arm = ctx.view.ab_arms()[0]
    result, is_error = await dispatch(ctx, "get_ab_test", {"delivery_id": arm.delivery_id})
    assert not is_error and result["comparisons"][0]["comparison_id"] == arm.comparison_id
    assert {"changed_element", "held_fixed", "assignment_method"} <= set(result["comparisons"][0]["arms"][0])
    early = ctx_for("case_01", as_of=(arm.reported_on.replace(day=1)).isoformat())
    result, is_error = await dispatch(early, "analyze_ab_test", {"comparison_id": arm.comparison_id})
    assert is_error and result["error"]["code"] == "not_visible"
