"""Images the judge sees for the ads a plan's creative recommendations name.

The judge checks visual claims ("opens on a rising shutter", "the image names Parbhani")
against these images instead of taking the agent's media reading on trust. This module
does its own decoding and frame extraction: it imports nothing from ``agent``.

For an image ad: the image. For a carousel: the card a reference names, else the first
cards. For a video: the opening frame, the start, middle and end of the referenced time range,
and frames at 50 % and 85 % of the video when they fall outside that range, so a claim about
a later scene ("move the product shot from the end into the opening") can be checked. With no
range: 25/50/75 % of the video. Frames are cached on disk.
"""

from __future__ import annotations

import hashlib
import io
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from evaluation.catalog import Catalog
from evaluation.checks.reasoning import _span_ms

CODE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = CODE_DIR / ".cache" / "judge_media"
MAX_SIDE = 768
MAX_PER_AD = 6
MAX_PER_CASE = 8
_CARD = re.compile(r"card\s*(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class JudgeImage:
    caption: str  # e.g. "<ad_id> video frame at 00:02.680"
    jpeg: bytes

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.jpeg).hexdigest()[:16]


def judge_images(catalog: Catalog, row) -> list[JudgeImage]:
    """Images for the ads named in ``row.creatives``, at most MAX_PER_CASE. Unreadable media is skipped."""
    out: list[JudgeImage] = []
    seen: set[tuple[str, str]] = set()
    for item in row.creatives:
        ad_id = item.get("ad_variant_id")
        if not isinstance(ad_id, str):
            continue
        reference = str(item.get("reference") or "")
        for image in _for_ad(catalog, ad_id, reference)[:MAX_PER_AD]:
            if (ad_id, image.caption) in seen:
                continue
            seen.add((ad_id, image.caption))
            out.append(image)
            if len(out) >= MAX_PER_CASE:
                return out
    return out


def _paths(catalog: Catalog, ad_id: str) -> list[Path]:
    ad = catalog.ad(ad_id) or {}
    lines = [line.strip() for line in (ad.get("media_path") or "").splitlines() if line.strip()]
    return [(catalog.dataset / line).resolve() for line in lines]


def _for_ad(catalog: Catalog, ad_id: str, reference: str) -> list[JudgeImage]:
    kind = catalog.media_kind(ad_id)
    paths = _paths(catalog, ad_id)
    try:
        if kind == "image":
            return [JudgeImage(f"{ad_id} image", _still(paths[0]))]
        if kind == "carousel":
            card = _CARD.search(reference)
            numbers = [int(card.group(1))] if card and 1 <= int(card.group(1)) <= len(paths) else range(1, min(len(paths), 3) + 1)
            return [JudgeImage(f"{ad_id} carousel card {n}", _still(paths[n - 1])) for n in numbers]
        if kind == "video":
            return [JudgeImage(f"{ad_id} video frame at {_clock(ms)}", _frame(paths[0], ms))
                    for ms in _video_times(paths[0], reference)]
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return []
    return []


def _video_times(path: Path, reference: str) -> list[int]:
    duration = _duration_ms(path)
    span = _span_ms(reference)
    if span:
        start, end = span
        end = min(end, duration - 1) if duration else end
        # The last frame sits a little inside the range: a range usually ends on a cut, and a
        # frame on the boundary already shows the next shot.
        inset = max(1, min(300, (end - start) // 5))
        times = [0, start, (start + end) // 2, max(end - inset, start)]
        if duration:
            times += [ms for ms in (duration // 2, duration * 85 // 100) if not start <= ms <= end]
    elif duration:
        times = [0, duration // 4, duration // 2, duration * 3 // 4]
    else:
        times = [0]
    unique: list[int] = []
    for ms in times:
        if ms >= 0 and (not duration or ms < duration) and all(abs(ms - other) >= 200 for other in unique):
            unique.append(ms)
    return unique


def _duration_ms(path: Path) -> int | None:
    import imageio_ffmpeg

    try:
        _frames, seconds = imageio_ffmpeg.count_frames_and_secs(str(path))
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return None
    return int(seconds * 1000) if seconds else None


def _frame(path: Path, ms: int) -> bytes:
    key = hashlib.sha256(f"{path}\n{path.stat().st_size}\n{ms}\n{MAX_SIDE}".encode()).hexdigest()
    cached = CACHE_DIR / f"{key}.jpg"
    if cached.is_file():
        return cached.read_bytes()
    import imageio_ffmpeg

    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-ss", f"{ms / 1000:.3f}", "-i", str(path),
           "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"]
    done = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
    if done.returncode != 0 or not done.stdout:
        raise ValueError(f"no frame at {ms} ms in {path.name}")
    jpeg = _jpeg(done.stdout)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(jpeg)
    return jpeg


def _still(path: Path) -> bytes:
    return _jpeg(path.read_bytes())


def _jpeg(data: bytes) -> bytes:
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=80)
        return buffer.getvalue()


def _clock(ms: int) -> str:
    return f"{ms // 60000:02d}:{(ms % 60000) / 1000:06.3f}"
