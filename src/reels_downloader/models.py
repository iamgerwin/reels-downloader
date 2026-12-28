"""Data types shared by the other modules."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

QUALITIES = (480, 720, 1080)
DEFAULT_QUALITY = 720

# "uv tool upgrade" does nothing for a version installed by its tag. This works for every install.
UPDATE_COMMAND = "uv tool install --upgrade git+https://github.com/iamgerwin/reels-downloader"


class ReelsError(Exception):
    """A problem with one link, worded for the person running the command."""


class PrerequisiteError(ReelsError):
    """Something the app depends on is not installed."""


class Platform(StrEnum):
    YOUTUBE = "youtube"
    FACEBOOK = "facebook"

    @property
    def label(self) -> str:
        return "YouTube" if self is Platform.YOUTUBE else "Facebook"


def connection_problem(platform: Platform, *, untrusted: bool = False) -> str:
    """What to tell the user when a site could not be reached safely."""
    if untrusted:
        return (
            f"The secure connection to {platform.label} could not be verified. Check the date and "
            "time on this computer, and any proxy or security software that inspects connections."
        )
    return (
        f"The connection to {platform.label} failed. Check your internet connection and any "
        "proxy settings, then try again."
    )


@dataclass(frozen=True)
class VideoLink:
    platform: Platform
    id: str

    @property
    def url(self) -> str:
        """A clean link built from the ID, without tracking parameters."""
        if self.platform is Platform.YOUTUBE:
            # yt-dlp only takes the ID from this, so it works for regular videos too. Unlike a
            # watch link, it keeps the ID visible in logs, where everything after a ? is hidden.
            return f"https://www.youtube.com/shorts/{self.id}"
        return f"https://www.facebook.com/reel/{self.id}"

    def __str__(self) -> str:
        return f"{self.platform} {self.id}"


@dataclass(frozen=True)
class ShareLink:
    """A short Facebook link that has to be followed to learn the video ID."""

    url: str


@dataclass(frozen=True)
class MediaInfo:
    """What ffprobe reports about a file or remote link."""

    width: int
    height: int
    video_codec: str
    has_audio: bool
    duration: float | None = None


@dataclass(frozen=True)
class Selection:
    """The formats chosen for one video."""

    video: dict[str, Any]
    audio: dict[str, Any] | None
    width: int
    height: int
    quality: int  # the number in names such as 720p
    codec: str
    has_audio: bool
    language: str | None
    # False when several languages are offered and none is marked as the original.
    language_confirmed: bool = True

    @property
    def expected_size(self) -> int | None:
        """The download size in bytes, or None if the site does not give it."""
        tracks = [track for track in (self.video, self.audio) if track]
        sizes = [track.get("filesize") or track.get("filesize_approx") for track in tracks]
        return int(sum(sizes)) if all(sizes) else None

    def as_format(self) -> dict[str, Any]:
        """The value yt-dlp expects back from a format selection function."""
        if self.audio is None:
            return self.video
        return {
            "format_id": f"{self.video['format_id']}+{self.audio['format_id']}",
            "ext": "mp4",
            "requested_formats": [self.video, self.audio],
            "protocol": f"{self.video['protocol']}+{self.audio['protocol']}",
        }


def readable_size(size: int) -> str:
    return f"{size / 1e9:.1f} GB" if size >= 1e9 else f"{size / 1e6:.1f} MB"


class Status(StrEnum):
    SAVED = "saved"
    SKIPPED = "skipped"
    PLANNED = "planned"
    FAILED = "failed"


@dataclass(frozen=True)
class Result:
    status: Status
    source: str
    path: Path | None = None
    selection: Selection | None = None
    size: int | None = None
    error: str | None = None
    cause: str | None = None  # technical details, shown only with --verbose
