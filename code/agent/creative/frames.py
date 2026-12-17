"""Video frames and image resizing for creative inspection (architecture §13).

Frames come from the ffmpeg binary that ``imageio-ffmpeg`` bundles, so no system ffmpeg is
needed. A frame is taken at an exact offset from the start of the original video
(EC-MEDIA-05), resized to at most 768 px on the long side (EC-MEDIA-11) and cached on disk
by the file's content hash and the offset, so a rerun never decodes the same frame twice.
An offset past the end is clamped to the last frame and the clamp is reported (EC-MEDIA-06).
"""

from __future__ import annotations

import functools
import hashlib
import io
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

MAX_SIDE = 768
OPENING_MS = (0, 1500, 3000)
END_CARD_BEFORE_MS = 500
GRID_MS = 2000
MIN_GAP_MS = 250
MAX_FRAMES = 32
WINDOW_STEP_MS = 500
MAX_WINDOW_FRAMES = 12


class FrameError(RuntimeError):
    """ffmpeg could not read the file or produce a frame."""


@dataclass(frozen=True)
class VideoInfo:
    duration_ms: int
    frame_ms: int  # length of one frame, at least 1

    @property
    def last_frame_ms(self) -> int:
        return max(0, self.duration_ms - self.frame_ms)


@dataclass(frozen=True)
class Frame:
    ms: int  # the offset actually decoded
    requested_ms: int
    png: bytes

    @property
    def clamped(self) -> bool:
        return self.ms != self.requested_ms


@functools.lru_cache(maxsize=512)
def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@functools.lru_cache(maxsize=128)
def video_info(path: Path) -> VideoInfo:
    """Duration and frame length, read by decoding the stream once (an ffprobe stand-in)."""
    try:
        nframes, secs = imageio_ffmpeg.count_frames_and_secs(str(path))
    except (RuntimeError, OSError) as exc:
        raise FrameError(f"cannot read video {Path(path).name}: {exc}") from exc
    duration = int(round(secs * 1000))
    frame = max(1, int(round(duration / nframes))) if nframes else 40
    return VideoInfo(duration_ms=duration, frame_ms=frame)


def clamp_ms(ms: int, info: VideoInfo) -> int:
    """An offset inside the video: negative goes to 0, past the end to the last frame."""
    return min(max(0, int(ms)), info.last_frame_ms)


def format_ms(ms: int) -> str:
    """``MM:SS`` with the fraction only when there is one: 3000 -> 00:03, 7800 -> 00:07.8."""
    minutes, rest = divmod(int(ms), 60_000)
    seconds, millis = divmod(rest, 1000)
    text = f"{minutes:02d}:{seconds:02d}"
    if millis:
        text += f".{millis:03d}".rstrip("0")
    return text


def format_range(start_ms: int, end_ms: int) -> str:
    return f"{format_ms(start_ms)}–{format_ms(end_ms)}"


def frame_label(ms: int) -> str:
    minutes, rest = divmod(int(ms), 60_000)
    return f"t={minutes:02d}:{rest / 1000:06.3f}"


def plan_frames(info: VideoInfo, segments: Iterable[tuple[int, int]] = (),
                window_ms: tuple[int, int] | None = None, max_frames: int = MAX_FRAMES) -> list[int]:
    """Offsets to decode, in time order, after clamping and dropping near-duplicates.

    With a window: its start and end and a step of 0.5 s between them. Otherwise, by priority:
    the opening (0, 1.5 and 3 s), the end card, each segment's boundaries and midpoint, then a
    2 s grid to cover the rest. Lower-priority offsets are dropped first when over the cap.
    """
    if max_frames < 1:
        raise ValueError("max_frames must be at least 1")
    if window_ms is not None:
        start, end = sorted((clamp_ms(window_ms[0], info), clamp_ms(window_ms[1], info)))
        wanted = list(range(start, end, WINDOW_STEP_MS)) + [end]
        return _thin(_dedupe(wanted), min(max_frames, MAX_WINDOW_FRAMES))
    tiers: list[list[int]] = [
        [*OPENING_MS, info.duration_ms - END_CARD_BEFORE_MS],
        [t for s, e in segments for t in (s, (s + e) // 2, e)],
        list(range(0, info.duration_ms, GRID_MS)),
    ]
    chosen: list[int] = []
    for tier in tiers:
        for ms in tier:
            ms = clamp_ms(ms, info)
            if all(abs(ms - c) >= MIN_GAP_MS for c in chosen):
                if len(chosen) >= max_frames:
                    return sorted(chosen)
                chosen.append(ms)
    return sorted(chosen)


def _dedupe(offsets: Sequence[int]) -> list[int]:
    out: list[int] = []
    for ms in sorted(set(offsets)):
        if not out or ms - out[-1] >= MIN_GAP_MS:
            out.append(ms)
    return out


def _thin(offsets: list[int], cap: int) -> list[int]:
    """Keep the first and last and spread the rest evenly."""
    if len(offsets) <= cap:
        return offsets
    if cap == 1:
        return [offsets[0]]
    step = (len(offsets) - 1) / (cap - 1)
    return [offsets[round(i * step)] for i in range(cap)]


def extract_frames(path: Path, timestamps_ms: Sequence[int], cache_dir: Path | None = None,
                   max_side: int = MAX_SIDE) -> list[Frame]:
    """One PNG per requested offset, in the order given. Offsets are clamped to the video."""
    path = Path(path)
    info = video_info(path)
    folder = None
    if cache_dir is not None:
        folder = Path(cache_dir) / file_sha256(path)[:16] / str(max_side)
        folder.mkdir(parents=True, exist_ok=True)
    frames = []
    for requested in timestamps_ms:
        ms = clamp_ms(requested, info)
        cached = folder / f"{ms:08d}.png" if folder is not None else None
        if cached is not None and cached.is_file():
            got, png = _cached(cached)
        else:
            got, png = _decode_near_end(path, ms, info, max_side)
            if cached is not None:
                tmp = cached.with_suffix(".tmp")
                tmp.write_bytes(got.to_bytes(4, "big") + png)
                tmp.replace(cached)
        frames.append(Frame(ms=got, requested_ms=int(requested), png=png))
    return frames


def _cached(path: Path) -> tuple[int, bytes]:
    data = path.read_bytes()
    return int.from_bytes(data[:4], "big"), data[4:]


def _decode_near_end(path: Path, ms: int, info: VideoInfo, max_side: int) -> tuple[int, bytes]:
    """Decode at ``ms``. Close to the end the container can stop a frame or two early, so
    step back one frame at a time (up to 0.5 s) and return the offset that worked."""
    last_error: FrameError | None = None
    step = max(info.frame_ms, 1)
    for back in range(0, 500 + step, step):
        at = max(0, ms - back)
        try:
            return at, _decode(path, at, max_side)
        except FrameError as exc:
            last_error = exc
            if at == 0:
                break
    assert last_error is not None
    raise last_error


def _decode(path: Path, ms: int, max_side: int) -> bytes:
    scale = (f"scale='min({max_side},iw)':'min({max_side},ih)':force_original_aspect_ratio=decrease")
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-ss", f"{ms / 1000:.3f}", "-i", str(path),
           "-frames:v", "1", "-vf", scale, "-f", "image2pipe", "-vcodec", "png", "-"]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FrameError(f"ffmpeg failed on {path.name} at {ms} ms: {exc}") from exc
    if done.returncode != 0 or not done.stdout:
        detail = done.stderr.decode("utf-8", "replace").strip()[-300:]
        raise FrameError(f"no frame from {path.name} at {ms} ms: {detail or 'empty output'}")
    return done.stdout


def resize_image(path: Path, max_side: int = MAX_SIDE) -> tuple[bytes, str]:
    """The image as JPEG bytes, shrunk to ``max_side`` on the long side; returns (bytes, media type)."""
    with Image.open(path) as img:
        img = img.convert("RGB")
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85)
    return out.getvalue(), "image/jpeg"
