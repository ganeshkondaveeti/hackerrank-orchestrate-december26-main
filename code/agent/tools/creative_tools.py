"""Creative tools (architecture §7, §13, implementation-plan P6).

``get_creative`` and ``get_video_segments`` read the data only. ``inspect_media`` asks the
vision model through the run's ``Inspector``; a failure there (no model, a used-up daily
quota, an unreadable file) comes back as an error result that tells the agent not to claim
visual details, and the case goes on.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from agent.calc import r2
from agent.creative.frames import FrameError, format_ms, format_range, video_info
from agent.creative.inspector import InspectionError, Inspector
from agent.llm.client import LLMError
from agent.models import MediaType
from agent.tools.common import ToolFn, async_tool, error, tool

if TYPE_CHECKING:
    from agent.context import CaseContext

NO_VISUAL_CLAIMS = "Do not claim visual details for this ad; work from its copy, CTA and results."


@tool
def get_creative(ctx: CaseContext, ad_id: str) -> dict[str, Any]:
    """Copy, CTA, media type and files for one ad of this campaign (client or peer)."""
    view = ctx.view
    ad = view.creative(ad_id)
    out: dict[str, Any] = {"ad_id": ad.ad_id, "campaign_id": ad.campaign_id, "brand": ad.brand,
                           "ad_source": ad.ad_source, "ad_copy": ad.ad_copy, "cta": ad.cta,
                           "media_type": ad.media_type.value}
    notes = []
    if ad.ad_copy is None:
        notes.append("ad_copy is null: make no copy-based claim for this ad.")
    if ad.cta is None:
        notes.append("cta is null: the ad has no CTA label.")
    if ad.media_type is MediaType.CAROUSEL:
        out["cards"] = [{"card": i, "file": Path(p).name} for i, p in enumerate(ad.media_paths, 1)]
    elif ad.media_paths:
        out["file"] = Path(ad.media_paths[0]).name
    if ad.media_type is MediaType.VIDEO:
        try:
            out["duration"] = format_ms(video_info(view.store.media_file(ad.media_paths[0])).duration_ms)
        except FrameError as exc:
            notes.append(f"video length unknown: {exc}")
    elif ad.media_type is MediaType.TEXT:
        notes.append("Text-only ad: no image or video.")
    elif ad.media_type is MediaType.MISSING:
        notes.append("The media file is not on disk: no visual detail can be claimed.")
    out["notes"] = notes
    return out


@tool
def get_video_segments(ctx: CaseContext, delivery_id: str) -> dict[str, Any]:
    """Visible segment rows for a delivery: time range, retention and CTA clicks."""
    view = ctx.view
    delivery = view.delivery(delivery_id)
    rows = view.segments(delivery_id)
    segments = []
    for s in rows:
        retention = (s.playbacks_at_end / s.playbacks_at_start * 100) if s.playbacks_at_start else None
        click_rate = (s.cta_clicks / s.playbacks_at_start * 100) if s.playbacks_at_start else None
        segments.append({
            "segment_report_id": s.segment_report_id, "range": format_range(s.segment_start_ms, s.segment_end_ms),
            "start_ms": s.segment_start_ms, "end_ms": s.segment_end_ms,
            "playbacks_at_start": s.playbacks_at_start, "playbacks_at_end": s.playbacks_at_end,
            "retention_pct": r2(retention) if retention is not None else None,
            "cta_clicks": s.cta_clicks,
            "cta_clicks_per_100_playbacks": r2(click_rate) if click_rate is not None else None,
            "reported_on": s.reported_on})
    out: dict[str, Any] = {"as_of": view.as_of, "delivery_id": delivery_id, "ad_id": delivery.ad_id,
                           "segments": segments}
    if not segments:
        out["notes"] = ["No segment rows are visible for this delivery."]
    else:
        out["notes"] = ["Ranges are offsets from the start of the original video. Engagement picks what "
                        "to test; funding follows qualifying outcomes only."]
    return out


@async_tool
async def inspect_media(ctx: CaseContext, ad_id: str, focus: str, window_start_ms: int | None = None,
                        window_end_ms: int | None = None) -> dict[str, Any]:
    """A vision reading of the ad's image, carousel cards or video frames."""
    ad = ctx.view.creative(ad_id)
    if (window_start_ms is None) != (window_end_ms is None):
        return error("bad_input", "give both window_start_ms and window_end_ms, or neither")
    window = None if window_start_ms is None else (int(window_start_ms), int(window_end_ms))  # type: ignore[arg-type]
    if window is not None and (window[0] < 0 or window[1] <= window[0]):
        return error("bad_input", "the window needs 0 <= window_start_ms < window_end_ms")
    inspector: Inspector = getattr(ctx, "inspector", None) or Inspector(llm=None, store=ctx.view.store)
    try:
        return await inspector.inspect(ad, focus, case_id=ctx.request.case_id, window_ms=window)
    except InspectionError as exc:
        return error(exc.code, f"{exc} {NO_VISUAL_CLAIMS}")
    except LLMError as exc:
        return error("vision_unavailable", f"{type(exc).__name__}: {exc}. {NO_VISUAL_CLAIMS}")


CREATIVE_TOOLS: Mapping[str, ToolFn] = {
    "get_creative": get_creative, "get_video_segments": get_video_segments, "inspect_media": inspect_media}
