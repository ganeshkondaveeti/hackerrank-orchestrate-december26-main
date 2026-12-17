"""P7 review: the judge's low scores must quote the row; rows that are absent are not judged."""

from __future__ import annotations

from evaluation.judge import _quoted, _verdict


ROW = '[[{"ad_variant_id": "ad_12", "scope": {"scope_id": "scope_110"}, "allocation_usd": 55}], "Use Boston text."]'


def test_a_quote_must_appear_in_the_row() -> None:
    assert _quoted('The rationale says "Use Boston text" but', [], ROW)
    assert not _quoted("no quote at all", [], ROW)
    misread = [{"field": "allocation", "quote": "ad_13, scope_110, allocation_usd: 55"}]
    assert not _quoted("", misread, ROW)


def test_a_low_score_on_a_misread_quote_is_not_counted() -> None:
    payload = {"case_id": "c", "scores": {
        "faithfulness": {"score": 1, "reason": "allocates to the failing ad"},
        "completeness": {"score": 5, "reason": "all asks answered"},
        "objective_fit": {"score": 4, "reason": "follows cost per outcome"}},
        "issues": [{"field": "allocation", "quote": "ad_13, scope_110, allocation_usd: 55", "problem": "x"}]}
    verdict = _verdict(payload, [], ROW)
    assert verdict["raises_warn"] is False and verdict["judge_errors"]
    assert verdict["scores"]["faithfulness"]["score"] is None


def test_absent_rows_are_not_sent_to_the_judge(monkeypatch) -> None:
    import evaluation.judge as judge_mod
    from evaluation.main import evaluate_rows
    from evaluation.rows import load_output
    from evaluation.runtime import CODE_DIR

    dataset = CODE_DIR.parent / "dataset"
    seen: list[str] = []

    class FakeJudge:
        def __init__(self, **_):
            pass

        def judge_case(self, catalog, request, *args, **kwargs):
            seen.append(request.case_id)
            return {"raises_warn": False, "scores": {}}

    monkeypatch.setattr(judge_mod, "Judge", FakeJudge)
    rows = [r for r in load_output(dataset / "sample_output.csv").rows if r.case_id == "case_01"]
    report = evaluate_rows(rows, dataset / "sample_marketing_requests.csv", dataset=dataset, judge=True)
    assert seen == ["case_01"] and len(report.rows) == 37


ROW2 = ('[[{"ad_variant_id": "ad_12", "allocation_usd": 55}], '
        '"They spent $105 for 37 downloads, or $2.84 each. Use Boston text."]')


def _scores(**given) -> dict:
    return {"case_id": "c", "scores": {name: {"score": score, "reason": reason} for name, (score, reason) in given.items()}}


def test_an_issue_quote_stands_only_for_faithfulness() -> None:
    payload = _scores(faithfulness=(5, "fine"), completeness=(1, "the figure ask is unanswered"), objective_fit=(5, "ok"))
    payload["issues"] = [{"field": "rationale", "quote": "Use Boston text", "problem": "x"}]
    verdict = _verdict(payload, [], ROW2, supported=[])
    assert verdict["scores"]["completeness"]["score"] is None and verdict["raises_warn"] is False


def test_a_faithfulness_low_score_on_figures_the_recomputation_supports_is_not_counted() -> None:
    def payload():
        return _scores(faithfulness=(1, 'says "$105 for 37 downloads, or $2.84 each" but the average differs'),
                       completeness=(5, "ok"), objective_fit=(5, "ok"))
    assert _verdict(payload(), [], ROW2, supported=[105.0, 37.0, 2.8378])["raises_warn"] is False
    assert _verdict(payload(), [], ROW2, supported=[105.0, 37.0])["raises_warn"] is True  # $2.84 unsupported
    worded = _scores(faithfulness=(1, 'says "Use Boston text" though Boston failed'), completeness=(5, "ok"))
    assert _verdict(worded, [], ROW2, supported=[105.0])["raises_warn"] is True  # no figures: the judge decides


def test_test_and_creative_criteria_are_dropped_when_they_do_not_apply() -> None:
    def payload():
        return _scores(faithfulness=(5, "ok"), creative_reasoning=(3, "no creative ask"),
                       test_design=(1, 'no test proposed "Use Boston text"'), completeness=(4, "ok"), objective_fit=(4, "ok"))
    verdict = _verdict(payload(), [], ROW2, supported=[], test_applies=False, creative_applies=False)
    assert verdict["raises_warn"] is False and verdict["mean"] == 4.33
    assert verdict["scores"]["test_design"]["score"] is None
    assert _verdict(payload(), [], ROW2, supported=[])["raises_warn"] is True


def test_a_null_score_is_allowed_by_the_schema() -> None:
    from evaluation.judge import _SCHEMA
    field = _SCHEMA["properties"]["scores"]["properties"]["test_design"]["properties"]["score"]
    assert "null" in field["type"]


def test_packet_carries_cited_records_and_pair_counts() -> None:
    """The judge must see what it checks: a segment cited only in creatives, secondary counts,
    settle dates and funnel counts (round-4 re-judge: faithfulness 4 for 'cannot be confirmed')."""
    from pathlib import Path

    from evaluation.catalog import Catalog
    from evaluation.checks.recompute import candidates
    from evaluation.judge import _packet
    from evaluation.rows import load_output

    dataset = Path(__file__).resolve().parents[2] / "dataset"
    catalog = Catalog(dataset, dataset / "sample_marketing_requests.csv")
    try:
        gold = {r.case_id: r for r in load_output(dataset / "sample_output.csv").rows}
        row = gold["case_34"]
        request = catalog.request("case_34")
        packet = _packet(catalog, request, row, candidates(catalog, request), [], {}, None, [])
        cited = {item["source_id"]: item["record"] for item in packet["cited_records"]}
        assert cited["video-segment_473"]["cta_clicks"] == 29  # cited in creatives
        assert all("deliveries delivery_" in line for line in packet["recomputed_pairs"])
        assert any("secondary counts" in line for line in packet["recomputed_pairs"])

        row = gold["case_13"]  # pending no-show reports with settle dates
        request = catalog.request("case_13")
        packet = _packet(catalog, request, row, candidates(catalog, request), [], {}, None, [])
        assert any(" settles 20" in line for line in packet["recomputed_pairs"])
    finally:
        catalog.close()


def test_packet_has_cutoff_deadline_and_ab_design() -> None:
    from pathlib import Path

    from evaluation.catalog import Catalog
    from evaluation.checks.recompute import candidates
    from evaluation.judge import _packet
    from evaluation.rows import load_output

    dataset = Path(__file__).resolve().parents[2] / "dataset"
    catalog = Catalog(dataset, dataset / "sample_marketing_requests.csv")
    try:
        gold = {r.case_id: r for r in load_output(dataset / "sample_output.csv").rows}
        row = next(r for r in gold.values() if any(c.get("comparison_id") for c in r.comparisons))
        request = catalog.request(row.case_id)
        packet = _packet(catalog, request, row, candidates(catalog, request), [], {}, None, [])
        assert packet["as_of"] == request.as_of and packet["decision_deadline"] == request.decision_deadline
        cited = {item["source_id"]: item["record"] for item in packet["cited_records"]}
        comparison_id = next(c["comparison_id"] for c in row.comparisons if c.get("comparison_id"))
        assert cited[comparison_id]["arms"][0]["assignment_method"]
    finally:
        catalog.close()


def test_judge_images_for_video_and_image_ads() -> None:
    from pathlib import Path

    from evaluation.catalog import Catalog
    from evaluation.media import MAX_PER_CASE, judge_images
    from evaluation.rows import load_output

    dataset = Path(__file__).resolve().parents[2] / "dataset"
    catalog = Catalog(dataset, dataset / "sample_marketing_requests.csv")
    try:
        gold = {r.case_id: r for r in load_output(dataset / "sample_output.csv").rows}
        video = judge_images(catalog, gold["case_34"])  # ad_13, reference 00:04–00:07.8
        captions = [image.caption for image in video]
        assert captions[0] == "ad_13 video frame at 00:00.000"
        assert "ad_13 video frame at 00:04.000" in captions
        # The range-end frame sits inside the range (00:07.8 minus 300 ms), not on the cut.
        assert "ad_13 video frame at 00:07.500" in captions
        # A frame after the referenced range, so a claim about a later scene can be checked.
        assert any(float(c.rsplit(":", 1)[1]) > 7.8 for c in captions)
        assert all(image.jpeg[:2] == b"\xff\xd8" for image in video)  # JPEG
        image_row = next(r for r in gold.values()
                         if any(isinstance(c.get("ad_variant_id"), str) and catalog.media_kind(c["ad_variant_id"]) == "image"
                                for c in r.creatives))
        stills = judge_images(catalog, image_row)
        assert any(image.caption.endswith(" image") for image in stills)
        assert len(stills) <= MAX_PER_CASE
    finally:
        catalog.close()
