"""Creative inspection: one vision reading per media file (architecture §13).

The reading branches on the ad's media type:

- ``text``: no vision call; the copy and CTA are the whole creative (EC-MEDIA-01).
- ``missing``: no vision call; visual details are unavailable (EC-MEDIA-03).
- ``image``: one resized image.
- ``carousel``: every card in one call, in order, labeled ``card 1..n`` (EC-MEDIA-02).
- ``video``: frames at fixed offsets, each labeled with its timestamp (EC-MEDIA-05).

The vision model gets the media only. The ad copy, the CTA and the agent's focus question
are not sent, so one reading serves every ad that shares the file and every case
(EC-MEDIA-10); the agent answers its focus from the reading and the copy. That matters on a
free vision tier of about 20 requests a day. A window the agent asks for is a second, denser
reading of that span, cached the same way.

Readings are cached in memory per (file hashes, frame offsets) for the run, and on disk by
the LLM response cache across runs. Frame offsets come from the video and from the
time ranges in the segment table (timestamps only, never their counts), so they do not depend
on the case or its cutoff and the cache key stays stable.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from agent.creative.frames import (
    MAX_FRAMES, FrameError, extract_frames, file_sha256, format_ms, format_range, frame_label,
    plan_frames, resize_image, video_info,
)
from agent.data.store import DataStore
from agent.llm.client import LLM, ImageInput
from agent.llm.limits import limit_for
from agent.llm.prompts import load_prompt
from agent.models import Creative, MediaType

ROLE = "inspect_media"
AUDIO_NOTE = "Audio is not analyzed: frames cannot show voice-over, music or sound."


class SceneNote(BaseModel):
    start_ms: int
    end_ms: int
    description: str
    on_screen_text: str | None = None


class CardNote(BaseModel):
    card: int
    description: str
    on_image_text: str | None = None


class VisionReading(BaseModel):
    """What the vision model returns. Text on the media is quoted exactly."""

    summary: str
    elements: list[str] = []
    on_image_text: list[str] = []
    scene_timeline: list[SceneNote] = []
    cards: list[CardNote] = []
    product_visible: bool | None = None
    store_or_market_named: str | None = None
    people: str | None = None
    text_language: str | None = None
    notable_details: list[str] = []


class InspectionError(RuntimeError):
    """The media could not be prepared or the vision model is unavailable."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class _Request:
    """One vision call: the files, the labeled images and the cache key."""

    key: tuple[Any, ...]
    intro: str
    images: tuple[ImageInput, ...]
    frames: tuple[dict[str, Any], ...] = ()
    notes: tuple[str, ...] = ()


@dataclass
class Inspector:
    """Vision readings for one run. Shared by every case so the in-memory cache is shared."""

    llm: LLM | None
    store: DataStore
    frames_dir: Path | None = None
    max_fresh_per_case: int = 4
    _cache: dict[tuple[Any, ...], VisionReading] = field(default_factory=dict)
    _locks: dict[tuple[Any, ...], asyncio.Lock] = field(default_factory=lambda: defaultdict(asyncio.Lock))
    _fresh: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    _segments: dict[str, list[tuple[int, int]]] | None = None
    calls: int = 0  # vision requests made by this inspector (cache misses in memory)

    # -- public --

    async def inspect(self, ad: Creative, focus: str, *, case_id: str | None = None,
                      window_ms: tuple[int, int] | None = None) -> dict[str, Any]:
        """The reading for an ad, as a JSON-safe dict for the agent."""
        base = {"ad_id": ad.ad_id, "media_type": ad.media_type.value, "focus": focus,
                "ad_copy": ad.ad_copy, "cta": ad.cta}
        if ad.media_type is MediaType.TEXT:
            return {**base, "reading": None, "notes": [
                "Text-only ad: no image or video. Judge it from ad_copy and cta only."]}
        if ad.media_type is MediaType.MISSING:
            return {**base, "reading": None, "notes": [
                "The media file is not on disk: no visual detail can be claimed for this ad."]}
        if window_ms is not None and ad.media_type is not MediaType.VIDEO:
            return {**base, "error": {"code": "bad_input", "message": "window_ms applies to video ads only"}}
        request = self._request(ad, window_ms)
        reading = await self._read(request, case_id)
        notes = []
        if ad.ad_copy is None:
            notes.append("ad_copy is null: make no copy-based claim for this ad.")
        if ad.cta is None:
            notes.append("cta is null: the ad has no CTA label.")
        if ad.media_type is MediaType.VIDEO:
            notes.append(AUDIO_NOTE)
            notes.extend(request.notes)
        out = {**base, "reading": self._present(reading, ad.media_type), "notes": notes}
        if ad.media_type is MediaType.CAROUSEL:
            out["cards"] = [{"card": i, "file": Path(p).name} for i, p in enumerate(ad.media_paths, 1)]
        if request.frames:
            out["frames"] = [f["label"] for f in request.frames]
            out["duration"] = format_ms(video_info(self.store.media_file(ad.media_paths[0])).duration_ms)
        if window_ms is not None:
            out["window"] = format_range(*sorted(window_ms))
        return out

    def default_request_key(self, ad: Creative) -> tuple[Any, ...] | None:
        """The cache key of an ad's general reading, or None for text and missing media."""
        if ad.media_type in (MediaType.TEXT, MediaType.MISSING):
            return None
        return self._request(ad, None).key

    # -- building the call --

    def _max_images(self) -> int | None:
        if self.llm is None:
            return None
        settings = self.llm.settings
        limit = limit_for(settings.llm.provider, settings.role(ROLE).model)
        return None if limit is None else limit.max_images

    def _segments_for(self, relative: str) -> list[tuple[int, int]]:
        """Every segment time range reported for any delivery of an ad using this video file."""
        if self._segments is None:
            by_ad: dict[str, set[tuple[int, int]]] = defaultdict(set)
            for did, rows in self.store.segments_by_delivery.items():
                ad_id = self.store.deliveries[did].ad_id
                by_ad[ad_id].update((r.segment_start_ms, r.segment_end_ms) for r in rows)
            by_file: dict[str, set[tuple[int, int]]] = defaultdict(set)
            for ad in self.store.creatives.values():
                if ad.media_type is MediaType.VIDEO:
                    by_file[ad.media_paths[0]].update(by_ad.get(ad.ad_id, ()))
            self._segments = {k: sorted(v) for k, v in by_file.items()}
        return self._segments.get(relative, [])

    def _request(self, ad: Creative, window_ms: tuple[int, int] | None) -> _Request:
        cap = self._max_images()
        paths = [self.store.media_file(p) for p in ad.media_paths]
        hashes = tuple(file_sha256(p) for p in paths)
        if ad.media_type in (MediaType.IMAGE, MediaType.CAROUSEL):
            if cap is not None and len(paths) > cap:
                raise InspectionError("too_many_images",
                                      f"{len(paths)} cards; the vision model takes at most {cap} per request")
            images = []
            for p in paths:
                data, media_type = resize_image(p)
                images.append(ImageInput(data=data, media_type=media_type))  # type: ignore[arg-type]
            if ad.media_type is MediaType.IMAGE:
                intro = "One still image follows. Read it."
            else:
                labels = ", ".join(f"card {i}" for i in range(1, len(paths) + 1))
                intro = (f"A carousel of {len(paths)} cards follows, in order: {labels}. "
                         "Read every card and number each note by its card.")
            return _Request(key=("still", hashes), intro=intro, images=tuple(images))
        # video
        path = paths[0]
        try:
            info = video_info(path)
            offsets = plan_frames(info, self._segments_for(ad.media_paths[0]), window_ms,
                                  max_frames=min(MAX_FRAMES, cap) if cap else MAX_FRAMES)
            frames = extract_frames(path, offsets, self.frames_dir)
        except FrameError as exc:
            raise InspectionError("media_unreadable", str(exc)) from exc
        described = [{"ms": f.ms, "label": frame_label(f.ms)} for f in frames]
        notes: tuple[str, ...] = ()
        if window_ms is not None and max(window_ms) > info.last_frame_ms:
            notes = (f"window end {format_ms(max(window_ms))} is past the last frame; "
                     f"clamped to {format_ms(info.last_frame_ms)}",)
        labels = "; ".join(f"frame {i}: {d['label']}" for i, d in enumerate(described, 1))
        span = (f"These frames cover the window {format_range(*sorted(window_ms))} only. "
                if window_ms is not None else "")
        intro = (f"Frames from one video of {format_ms(info.duration_ms)} follow, in time order. {span}"
                 f"Timestamps are from the start of the video: {labels}. "
                 "Map what you see to time ranges in scene_timeline.")
        images = tuple(ImageInput(data=f.png, media_type="image/png") for f in frames)
        key = ("video", hashes, tuple(f.ms for f in frames))
        return _Request(key=key, intro=intro, images=images, frames=tuple(described), notes=notes)

    # -- calling --

    async def _read(self, request: _Request, case_id: str | None) -> VisionReading:
        if request.key in self._cache:
            return self._cache[request.key]
        async with self._locks[request.key]:
            if request.key in self._cache:
                return self._cache[request.key]
            if self.llm is None:
                raise InspectionError("vision_unavailable", "no vision model is configured for this run")
            if case_id is not None and self._fresh[case_id] >= self.max_fresh_per_case:
                raise InspectionError(
                    "inspection_budget",
                    f"this case already used its {self.max_fresh_per_case} new media readings; "
                    "work from the readings and copy you have")
            self.calls += 1
            if case_id is not None:
                self._fresh[case_id] += 1
            messages = [{"role": "user", "content": [{"type": "text", "text": request.intro}]}]
            reading, _ = await self.llm.parse(ROLE, load_prompt("inspect_media.md"), messages,
                                              VisionReading, images=list(request.images), case_id=case_id)
            self._cache[request.key] = reading
            return reading

    @staticmethod
    def _present(reading: VisionReading, media_type: MediaType) -> dict[str, Any]:
        out = reading.model_dump(mode="json")
        if media_type is MediaType.VIDEO:
            out["scene_timeline"] = [{**s, "range": format_range(s["start_ms"], s["end_ms"])}
                                     for s in out["scene_timeline"]]
            out.pop("cards", None)
        elif media_type is MediaType.CAROUSEL:
            out.pop("scene_timeline", None)
        else:
            out.pop("scene_timeline", None)
            out.pop("cards", None)
        return out


def unique_readings(inspector: Inspector, ads: Sequence[Creative]) -> list[Creative]:
    """One ad per distinct general reading, in input order: the pre-warm work list."""
    seen: set[tuple[Any, ...]] = set()
    out = []
    for ad in ads:
        key = inspector.default_request_key(ad)
        if key is not None and key not in seen:
            seen.add(key)
            out.append(ad)
    return out


async def prewarm(inspector: Inspector, ads: Sequence[Creative], *, limit: int | None = None,
                  progress=print) -> tuple[int, int]:
    """General readings for every distinct media file of ``ads``, in order, so that runtime
    inspections are cache hits. A rerun skips what the response cache holds. Stops at the
    first transport error (usually the vision model's daily cap) and returns
    ``(read, remaining)``."""
    from agent.llm.client import LLMCallError

    todo = unique_readings(inspector, ads)
    if limit is not None:
        todo = todo[:limit]
    read = 0
    for i, ad in enumerate(todo, 1):
        try:
            await inspector.inspect(ad, "general reading", case_id=None)
        except LLMCallError as exc:
            progress(f"stopped at {i}/{len(todo)} ({ad.ad_id}): {exc}")
            return read, len(todo) - read
        read += 1
        progress(f"[{i}/{len(todo)}] {ad.ad_id} {ad.media_type.value}")
    return read, 0
