"""Quality and audio selection. Pure logic: no network and no subprocesses."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .models import MediaInfo, Selection

# The value yt-dlp gives to audio that YouTube marks as original.
_ORIGINAL = 10

# Lets Facebook's 540p satisfy a 480p request.
TOLERANCE = 1.15

Format = dict[str, Any]
Measure = Callable[[int, int], int]


def short_side(width: int, height: int) -> int:
    return min(width, height)


def frame_size(width: int, height: int) -> int:
    """The size YouTube names a video after: the 16:9 frame it fits in, upright or on its side.

    A 1280x546 film is YouTube's 720p, because it fills the width of a 1280x720 frame.
    """
    return max(min(width, height), round(max(width, height) * 9 / 16))


@dataclass(frozen=True)
class _Video:
    format: Format
    width: int
    height: int
    codec: str
    has_audio: bool


def needs_probe(fmt: Format) -> bool:
    """True for video formats whose size yt-dlp does not know (Facebook's sd and hd)."""
    return fmt.get("vcodec") != "none" and not (fmt.get("width") and fmt.get("height"))


def _is_audio_only(fmt: Format) -> bool:
    return fmt.get("vcodec") == "none" and fmt.get("acodec") not in (None, "none")


def _language_rank(fmt: Format | None) -> int:
    """Higher is closer to the original. yt-dlp uses 10 for original, 5 for default, -1 for dubs."""
    if fmt is None:
        return -100
    rank = fmt.get("language_preference")
    return -1 if rank is None else rank


def _best_audio(formats: Sequence[Format]) -> Format | None:
    ranked = [
        (
            _language_rank(fmt),
            (fmt.get("acodec") or "").startswith("mp4a"),
            # YouTube's volume-compressed copy can have a slightly higher bitrate.
            "drc" not in fmt["format_id"],
            fmt.get("abr") or fmt.get("tbr") or 0,
            index,  # yt-dlp lists formats from worst to best
        )
        for index, fmt in enumerate(formats)
        if _is_audio_only(fmt)
    ]
    return formats[max(ranked)[-1]] if ranked else None


def _videos(formats: Sequence[Format], probed: Mapping[str, MediaInfo]) -> list[_Video]:
    videos = []
    for fmt in formats:
        if fmt.get("vcodec") == "none":
            continue  # audio tracks and storyboard images
        info = probed.get(fmt["format_id"])
        if info:
            videos.append(_Video(fmt, info.width, info.height, info.video_codec, info.has_audio))
        elif not needs_probe(fmt):
            codec = fmt.get("vcodec") or "unknown"
            has_audio = fmt.get("acodec") != "none"
            videos.append(_Video(fmt, fmt["width"], fmt["height"], codec, has_audio))
    return videos


def _closest_size(sizes: Iterable[int], quality: int) -> int:
    allowed = [size for size in sizes if size <= quality * TOLERANCE]
    if not allowed:
        return min(sizes)
    return min(allowed, key=lambda size: (abs(size - quality), -size))


def codec_name(codec: str) -> str:
    """A readable name for a yt-dlp or ffprobe codec identifier."""
    for prefixes, name in (
        (("avc", "h264"), "H.264"),
        (("av01", "av1"), "AV1"),
        (("vp9", "vp09"), "VP9"),
        (("hev", "hvc", "h265"), "H.265"),
    ):
        if codec.lower().startswith(prefixes):
            return name
    return codec


def select(
    formats: Sequence[Format],
    quality: int,
    probed: Mapping[str, MediaInfo] | None = None,
    measure: Measure = short_side,
) -> Selection | None:
    """Choose the best video and audio for a quality, or None if there is no video."""
    videos = _videos(formats, probed or {})
    audio = _best_audio(formats)
    if audio is None and any(video.has_audio for video in videos):
        # Only combined files carry sound here, so a silent one would lose it.
        videos = [video for video in videos if video.has_audio]
    if not videos:
        return None

    sizes = [measure(video.width, video.height) for video in videos]
    size = _closest_size(set(sizes), quality)
    candidates = [video for video, own in zip(videos, sizes, strict=True) if own == size]

    def rank(index: int) -> tuple:
        video = candidates[index]
        return (
            # Language comes first: some YouTube clients offer one combined file per dub.
            _language_rank(video.format if video.has_audio else audio),
            codec_name(video.codec) == "H.264",
            video.format.get("dynamic_range") in (None, "SDR"),
            video.format.get("protocol") == "https",
            video.format.get("tbr") or 0,
            index,
        )

    chosen = candidates[max(range(len(candidates)), key=rank)]
    track = None if chosen.has_audio else audio
    source = track or chosen.format
    languages = {fmt["language"] for fmt in formats if fmt.get("language")}
    return Selection(
        video=chosen.format,
        audio=track,
        width=chosen.width,
        height=chosen.height,
        quality=size,
        codec=codec_name(chosen.codec),
        has_audio=chosen.has_audio or track is not None,
        language=source.get("language"),
        language_confirmed=len(languages) < 2 or _language_rank(source) >= _ORIGINAL,
    )
