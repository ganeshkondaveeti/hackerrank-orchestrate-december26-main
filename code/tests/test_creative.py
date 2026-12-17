"""P6: creative tools and the inspector with a scripted vision model (EC-MEDIA-01 to -04, -10)."""

from __future__ import annotations

from agent.config import load_settings
from agent.creative.frames import resize_image
from agent.creative.inspector import Inspector, VisionReading, prewarm, unique_readings
from agent.llm.client import LLMError
from agent.models import MediaType
from agent.tools.registry import SPECS, dispatch


class FakeVisionLLM:
    """Records each parse call and returns a fixed reading."""

    def __init__(self, reading: VisionReading | None = None, fail: Exception | None = None) -> None:
        self.settings = load_settings(environ={})
        self.calls: list[dict] = []
        self.reading = reading or VisionReading(summary="a product shot", elements=["product"])
        self.fail = fail

    async def parse(self, role, system, messages, output_model, images=None, *, case_id=None, **_):
        self.calls.append({"role": role, "messages": messages, "images": list(images or []), "case_id": case_id})
        if self.fail is not None:
            raise self.fail
        return self.reading, None


def _ad_of(store, media_type: str, cards: int | None = None):
    ads = sorted((a for a in store.creatives.values() if a.media_type.value == media_type),
                 key=lambda a: a.ad_id)
    if cards is not None:
        ads = [a for a in ads if len(a.media_paths) == cards]
    return ads[0]


def _ctx_with(ctx_for, store, llm, case_id: str = "case_01", **kw):
    ctx = ctx_for(case_id)
    ctx.inspector = Inspector(llm, store, **kw)
    return ctx


def test_the_registry_lists_the_creative_and_comparison_tools_before_the_calculator() -> None:
    names = [s.name for s in SPECS]
    for name in ("get_creative", "get_video_segments", "inspect_media", "get_ab_test", "analyze_ab_test"):
        assert names.index(name) < names.index("compute_metrics")
    assert names.index("estimate_test") < names.index("check_plan")


async def test_a_text_only_ad_makes_no_vision_call(store) -> None:
    llm = FakeVisionLLM()
    ad = _ad_of(store, "text")
    out = await Inspector(llm, store).inspect(ad, "is there an offer?")
    assert llm.calls == [] and out["reading"] is None and out["media_type"] == "text"
    assert "copy" in out["notes"][0]


async def test_a_missing_file_makes_no_vision_call(store) -> None:
    llm = FakeVisionLLM()
    ad = _ad_of(store, "image").model_copy(update={"media_type": MediaType.MISSING})
    out = await Inspector(llm, store).inspect(ad, "product visible?")
    assert llm.calls == [] and out["reading"] is None and "not on disk" in out["notes"][0]


async def test_a_carousel_goes_in_one_call_with_every_card_in_order(store) -> None:
    llm = FakeVisionLLM()
    ad = _ad_of(store, "carousel", cards=3)
    out = await Inspector(llm, store).inspect(ad, "which card shows the price?")
    assert len(llm.calls) == 1
    call = llm.calls[0]
    assert call["role"] == "inspect_media"
    expected = [resize_image(store.media_file(p))[0] for p in ad.media_paths]
    assert [i.data for i in call["images"]] == expected
    intro = call["messages"][0]["content"][0]["text"]
    assert "card 1, card 2, card 3" in intro
    assert [c["card"] for c in out["cards"]] == [1, 2, 3]
    assert "focus" in out and "is which" not in intro  # the focus is not sent to the vision model


async def test_ads_sharing_a_file_reuse_one_reading(store) -> None:
    from collections import defaultdict
    by_file = defaultdict(list)
    for a in store.creatives.values():
        if a.media_type is MediaType.IMAGE:
            by_file[a.media_paths].append(a)
    first, second = next(v for v in by_file.values() if len(v) > 1)[:2]
    llm = FakeVisionLLM()
    inspector = Inspector(llm, store)
    await inspector.inspect(first, "store named?", case_id="case_01")
    await inspector.inspect(second, "product visible?", case_id="case_02")
    assert len(llm.calls) == 1 and inspector.calls == 1
    assert unique_readings(inspector, [first, second]) == [first]


async def test_video_frames_are_labeled_and_scenes_get_ranges(store, tmp_path) -> None:
    from agent.creative.inspector import SceneNote
    reading = VisionReading(summary="a short video", scene_timeline=[
        SceneNote(start_ms=3000, end_ms=4000, description="phone shot", on_screen_text="Order ahead")])
    llm = FakeVisionLLM(reading)
    ad = _ad_of(store, "video")
    out = await Inspector(llm, store, frames_dir=tmp_path).inspect(ad, "opening")
    intro = llm.calls[0]["messages"][0]["content"][0]["text"]
    assert "frame 1: t=00:00.000" in intro
    assert len(llm.calls[0]["images"]) == len(out["frames"])
    assert out["reading"]["scene_timeline"][0]["range"] == "00:03–00:04"
    assert any("Audio is not analyzed" in n for n in out["notes"])
    window = await Inspector(llm, store, frames_dir=tmp_path).inspect(ad, "opening", window_ms=(0, 2000))
    assert window["window"] == "00:00–00:02" and len(llm.calls) == 2


async def test_get_creative_keeps_null_copy_and_cta_null(ctx_for, store) -> None:
    ad = next(a for a in sorted(store.creatives.values(), key=lambda a: a.ad_id) if a.ad_copy is None)
    case = next(r.case_id for r in store.requests.values() if r.campaign_id == ad.campaign_id)
    result, is_error = await dispatch(ctx_for(case), "get_creative", {"ad_id": ad.ad_id})
    assert not is_error and result["ad_copy"] is None
    assert any("no copy-based claim" in n for n in result["notes"])


async def test_get_video_segments_formats_ranges_and_retention(ctx_for) -> None:
    ctx = ctx_for("case_01")
    deliveries = [d for d in ctx.view.deliveries() if ctx.view.segments(d.delivery_id)]
    result, is_error = await dispatch(ctx, "get_video_segments", {"delivery_id": deliveries[0].delivery_id})
    assert not is_error
    seg = result["segments"][0]
    assert seg["range"].count("–") == 1
    assert seg["retention_pct"] == round(seg["playbacks_at_end"] / seg["playbacks_at_start"] * 100, 2)
    assert seg["segment_report_id"] in ctx.view.seen_ids


async def test_get_video_segments_gives_clicks_per_100_playbacks(ctx_for) -> None:
    # Sample case_34 asks for CTA clicks per 100 playbacks; the gold row quotes 5.28 and 0.71.
    ctx = ctx_for("case_34")
    deliveries = [d for d in ctx.view.deliveries() if ctx.view.segments(d.delivery_id)]
    rates = {}
    for delivery in deliveries:
        result, is_error = await dispatch(ctx, "get_video_segments", {"delivery_id": delivery.delivery_id})
        assert not is_error
        for seg in result["segments"]:
            assert seg["cta_clicks_per_100_playbacks"] == round(seg["cta_clicks"] / seg["playbacks_at_start"] * 100, 2)
            rates[seg["segment_report_id"]] = seg["cta_clicks_per_100_playbacks"]
    assert rates.get("video-segment_473") == 5.28
    assert rates.get("video-segment_443") == 0.71


async def test_vision_failures_come_back_as_tool_errors(ctx_for, store) -> None:
    ad = next(a for a in sorted(store.creatives.values(), key=lambda a: a.ad_id)
              if a.campaign_id == store.requests["case_01"].campaign_id and a.media_type is MediaType.IMAGE)
    ctx = _ctx_with(ctx_for, store, FakeVisionLLM(fail=LLMError("daily cap is full")))
    result, is_error = await dispatch(ctx, "inspect_media", {"ad_id": ad.ad_id, "focus": "x"})
    assert is_error and result["error"]["code"] == "vision_unavailable"
    assert "Do not claim visual details" in result["error"]["message"]
    no_model = ctx_for("case_01")
    result, is_error = await dispatch(no_model, "inspect_media", {"ad_id": ad.ad_id, "focus": "x"})
    assert is_error and result["error"]["code"] == "vision_unavailable"
    result, is_error = await dispatch(no_model, "inspect_media", {"ad_id": ad.ad_id, "focus": "x",
                                                                  "window_start_ms": 5})
    assert is_error and result["error"]["code"] == "bad_input"


async def test_each_case_may_start_only_so_many_new_readings(ctx_for, store) -> None:
    by_campaign: dict = {}
    for a in sorted(store.creatives.values(), key=lambda a: a.ad_id):
        if a.media_type is MediaType.IMAGE:
            by_campaign.setdefault(a.campaign_id, {}).setdefault(a.media_paths, a)
    campaign, files = next((c, f) for c, f in sorted(by_campaign.items()) if len(f) > 1)
    first, second = list(files.values())[:2]
    case = min((r.case_id for r in store.requests.values() if r.campaign_id == campaign))
    llm = FakeVisionLLM()
    ctx = _ctx_with(ctx_for, store, llm, case_id=case, max_fresh_per_case=1)
    ok, _ = await dispatch(ctx, "inspect_media", {"ad_id": first.ad_id, "focus": "x"})
    over, is_error = await dispatch(ctx, "inspect_media", {"ad_id": second.ad_id, "focus": "x"})
    assert ok["reading"] and is_error and over["error"]["code"] == "inspection_budget"
    again, is_error = await dispatch(ctx, "inspect_media", {"ad_id": first.ad_id, "focus": "y"})
    assert not is_error and len(llm.calls) == 1  # a cached reading is free


async def test_prewarm_reads_each_distinct_file_once_and_stops_on_a_transport_error(store) -> None:
    from agent.llm.client import LLMCallError
    ads = [a for a in sorted(store.creatives.values(), key=lambda a: a.ad_id)
           if a.media_type is MediaType.IMAGE][:6]
    llm = FakeVisionLLM()
    read, left = await prewarm(Inspector(llm, store), ads, progress=lambda _m: None)
    assert left == 0 and read == len(llm.calls) == len(unique_readings(Inspector(None, store), ads))
    failing = FakeVisionLLM(fail=LLMCallError("rate_limit", "free daily request cap of 20 is full"))
    read, left = await prewarm(Inspector(failing, store), ads, progress=lambda _m: None)
    assert read == 0 and left == len(unique_readings(Inspector(None, store), ads))
