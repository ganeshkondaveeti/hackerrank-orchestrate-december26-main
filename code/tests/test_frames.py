"""P6: frame extraction, offsets, clamping and resizing (EC-MEDIA-05, -06, -11)."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from agent.creative.frames import (
    MAX_SIDE, extract_frames, format_ms, format_range, frame_label, plan_frames, resize_image, video_info,
)

PNG = b"\x89PNG\r\n\x1a\n"


def _videos(store) -> list[Path]:
    paths = sorted({a.media_paths[0] for a in store.creatives.values() if a.media_type.value == "video"})
    return [store.media_file(p) for p in paths[:2]]


def test_two_videos_give_one_png_per_offset_within_the_size_cap(store, tmp_path) -> None:
    for path in _videos(store):
        frames = extract_frames(path, [0, 1500, 3000], tmp_path)
        assert [f.ms for f in frames] == [0, 1500, 3000]
        for f in frames:
            assert f.png.startswith(PNG)
            with Image.open(__import__("io").BytesIO(f.png)) as img:
                assert max(img.size) <= MAX_SIDE


def test_an_offset_past_the_end_is_clamped_and_reported(store, tmp_path) -> None:
    path = _videos(store)[0]
    info = video_info(path)
    frames = extract_frames(path, [info.duration_ms + 5000, -10], tmp_path)
    assert frames[0].clamped and 0 < frames[0].ms <= info.last_frame_ms
    assert frames[1].ms == 0 and frames[1].clamped
    again = extract_frames(path, [info.duration_ms + 5000], tmp_path)  # from the disk cache
    assert again[0].ms == frames[0].ms and again[0].png == frames[0].png


def test_offsets_keep_segment_boundaries_exactly_and_respect_the_cap(store) -> None:
    info = video_info(_videos(store)[0])
    offsets = plan_frames(info, [(0, 3000), (3000, 4000)])
    assert {0, 1500, 3000, 3500, 4000} <= set(offsets)
    assert offsets == sorted(offsets) and max(offsets) <= info.last_frame_ms
    assert len(plan_frames(info, [], max_frames=5)) == 5
    window = plan_frames(info, [], window_ms=(3000, 4000))
    assert window[0] == 3000 and window[-1] == 4000 and all(3000 <= t <= 4000 for t in window)


def test_time_formats_match_the_output_guide() -> None:
    assert format_ms(3000) == "00:03"
    assert format_ms(7800) == "00:07.8"
    assert format_ms(65_250) == "01:05.25"
    assert format_range(3000, 4000) == "00:03–00:04"
    assert frame_label(3000) == "t=00:03.000"


def test_large_images_are_shrunk_to_the_long_side_cap(tmp_path) -> None:
    big = tmp_path / "big.png"
    Image.new("RGB", (2000, 1000), "white").save(big)
    data, media_type = resize_image(big)
    assert media_type == "image/jpeg"
    with Image.open(__import__("io").BytesIO(data)) as img:
        assert img.size == (MAX_SIDE, MAX_SIDE // 2)


@pytest.mark.parametrize("cap", [1, 3])
def test_window_frames_are_thinned_to_the_cap(store, cap) -> None:
    info = video_info(_videos(store)[0])
    out = plan_frames(info, [], window_ms=(0, 6000), max_frames=cap)
    assert len(out) == cap and out[0] == 0
