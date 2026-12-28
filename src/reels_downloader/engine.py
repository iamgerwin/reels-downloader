"""Downloads one video with yt-dlp, from reading formats to the finished file."""

from __future__ import annotations

import os
import re
import shutil
import socket
import tempfile
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from yt_dlp import YoutubeDL
from yt_dlp.networking.exceptions import CertificateVerifyError, TransportError
from yt_dlp.utils import YoutubeDLError

from . import formats, media
from .models import (
    UPDATE_COMMAND,
    Platform,
    ReelsError,
    Result,
    Selection,
    Status,
    VideoLink,
    connection_problem,
    readable_size,
)
from .proxy import check_proxy

Progress = Callable[[int, int | None], None]
Log = Callable[[str], None]

# yt-dlp otherwise runs any plugin it finds in its config folders or on the Python path.
# It reads this setting whenever a downloader is created.
os.environ["YTDLP_NO_PLUGINS"] = "1"

_EXTRACTORS = ["youtube", "facebook", "facebook:reel"]
# What yt-dlp says when it found nothing to download. The reason is only in its warnings.
_NOTHING_FOUND = ("Requested format is not available", "No video formats found")
# What yt-dlp says when a download keeps breaking. This is the only trace of the reason.
_DOWNLOAD_BROKE = "[download] Got error"
# Pages and media files come from different hosts, and NO_PROXY may cover only one of them.
_MEDIA_SITES = {
    Platform.YOUTUBE: "https://www.googlevideo.com",
    Platform.FACEBOOK: "https://www.fbcdn.net",
}
# YouTube names sizes after a 16:9 frame. Facebook has no such names (decision 32).
_MEASURES = {Platform.YOUTUBE: formats.frame_size, Platform.FACEBOOK: formats.short_side}
_LIMITED_FORMAT = "18"  # YouTube's basic 360p file, often dubbed
_DOWNLOAD_RETRIES = 3


class _AlreadySaved(Exception):
    """Stops early because the right file is already on disk."""

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.path = path


class _Logger:
    """Keeps yt-dlp quiet and remembers warnings, which can hold the real cause."""

    def __init__(self, log: Log | None) -> None:
        self.messages: list[str] = []
        self._log = log

    def debug(self, message: str) -> None:
        if self._log and not message.startswith("[debug]"):
            self._log(redact(message))

    info = debug

    def warning(self, message: str) -> None:
        self.messages.append(message)
        if self._log:
            self._log(redact(f"warning: {message}"))

    def error(self, message: str) -> None:
        self.messages.append(message)


# Page links are useful in logs. Any other link may carry a signature or IP address in its path.
_PAGE_HOSTS = ("youtube.com", "youtu.be", "facebook.com", "fb.watch", "github.com")


def _redact_link(match: re.Match[str]) -> str:
    try:
        parts = urlsplit(match.group())
        host = (parts.hostname or "").lower()
    except ValueError:
        return "[hidden link]"
    is_page = any(host == page or host.endswith(f".{page}") for page in _PAGE_HOSTS)
    if not is_page or host.startswith("manifest."):
        return f"{parts.scheme}://{host}/[hidden]"
    return f"{parts.scheme}://{host}{parts.path}" + ("?[hidden]" if parts.query else "")


def redact(text: str) -> str:
    """Hide the private parts of every link, since signed media links work like passwords."""
    return re.sub(r"https?://[^\s\"'<>]+", _redact_link, text)


def has_ipv4() -> bool:
    """True if the system has an IPv4 route. Sends no traffic."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
        except OSError:
            return False
    return True


def file_name(link: VideoLink, quality: int) -> str:
    return f"{link.platform}_{link.id}_{quality}p.mp4"


def _is_saved(path: Path) -> bool:
    """True if a video is already there. An empty file is not one, so it is simply replaced."""
    return path.is_file() and path.stat().st_size > 0


def _is_connection_problem(text: str, cause: object) -> bool:
    if isinstance(cause, TransportError):
        return True
    # The site did answer if there is an HTTP status, so its own message says more.
    return _DOWNLOAD_BROKE in text and "HTTP Error" not in text


def _explain(link: VideoLink, error: Exception, messages: Iterable[str]) -> str:
    """Turn a yt-dlp failure into one short message."""
    text = redact(str(error))
    cause = (getattr(error, "exc_info", None) or (None, None))[1]
    if _is_connection_problem(text, cause):
        untrusted = isinstance(cause, CertificateVerifyError)
        return connection_problem(link.platform, untrusted=untrusted)
    nothing_found = any(phrase in text for phrase in _NOTHING_FOUND)
    causes = [text, *messages] if nothing_found else [text]
    if any("HTTP Error 403" in cause for cause in causes):
        return (
            f"{link.platform.label} refused the connection (HTTP 403). This is often "
            "temporary: wait 20 minutes or more, then try again. If it continues, update with:\n"
            f"{UPDATE_COMMAND}"
        )
    if nothing_found:
        return "No downloadable video was found."
    text = re.sub(r"^(ERROR:\s*)?(\[[^\]]+\]\s*)?([\w-]+:\s+)?", "", text, count=1)
    # The rest of these messages is advice about yt-dlp options this app does not have.
    text = re.split(
        r"\s*(?:Use --cookies|; please report|, please report|Otherwise, if the post)", text
    )[0]
    text = re.sub(r"\s*If it is not, then use --cookies.*", "", text)
    return text.strip() or "The download failed."


def _probe_unknown(link: VideoLink, available: list[formats.Format]) -> dict[str, Any]:
    """Read the formats whose size the site does not give.

    Raises ReelsError if the connection is lost. Leaving a format out for that reason would
    quietly save a different one, or claim that there is no video.
    """
    probed = {}
    for fmt in available:
        if formats.needs_probe(fmt) and str(fmt.get("url", "")).startswith("https://"):
            try:
                probed[fmt["format_id"]] = media.probe(fmt["url"])
            except media.ConnectionLost as lost:
                message = connection_problem(link.platform, untrusted=lost.untrusted)
                raise ReelsError(message) from lost
            except ReelsError:
                continue  # unreadable formats are simply not offered
    return probed


def _without_limited(available: list[formats.Format]) -> list[formats.Format]:
    """Drop YouTube's basic 360p file, whose language cannot be trusted (decision 33).

    Raises ReelsError if it is the only source of video or sound, which happens when YouTube
    limits a connection.
    """
    basic = [f for f in available if f["format_id"].split("-")[0] == _LIMITED_FORMAT]
    others = [f for f in available if f not in basic]
    for kind in ("vcodec", "acodec"):
        if any(_has(f, kind) for f in basic) and not any(_has(f, kind) for f in others):
            raise ReelsError(
                "YouTube only offered a limited 360p version, which may be dubbed. Try again later."
            )
    return others


def _has(fmt: formats.Format, kind: str) -> bool:
    return fmt.get(kind) not in (None, "none")


def _check_space(folder: Path, selection: Selection) -> None:
    """Refuse a download that would fill the disk. Regular videos can be tens of gigabytes."""
    if selection.expected_size is None:
        return
    # Separate tracks are merged into a new file before they are removed.
    needed = selection.expected_size * (2 if selection.audio else 1)
    free = shutil.disk_usage(folder).free
    if needed > free:
        raise ReelsError(
            f"This video needs about {readable_size(needed)} while it is being saved, but only "
            f"{readable_size(free)} is free. Choose a lower quality or another folder."
        )


def _check_video(link: VideoLink, info: dict[str, Any]) -> None:
    """Refuse anything other than the one finished video that was asked for."""
    if info.get("_type", "video") != "video":
        return
    if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming", "post_live"):
        raise ReelsError("This is a live stream, which has no finished video to download yet.")
    if info.get("id") != link.id:
        raise ReelsError(
            f"{link.platform.label} returned a different video than the one asked for."
        )


def download(
    link: VideoLink,
    quality: int,
    folder: Path,
    *,
    runtimes: Iterable[str],
    overwrite: bool = False,
    dry_run: bool = False,
    progress: Progress | None = None,
    notify: Log | None = None,
    log: Log | None = None,
) -> Result:
    """Download one video. Raises ReelsError if it cannot be saved correctly."""
    logger = _Logger(log)
    chosen: Selection | None = None

    def choose(context: dict[str, Any]) -> Iterator[dict[str, Any]]:
        nonlocal chosen
        available = list(context["formats"])
        if link.platform is Platform.YOUTUBE:
            available = _without_limited(available)
        measure = _MEASURES[link.platform]
        chosen = formats.select(available, quality, _probe_unknown(link, available), measure)
        if chosen is None:
            return
        target = folder / file_name(link, chosen.quality)
        if target.is_dir():
            raise ReelsError(f"A folder has the name of this video: {target}. Rename or move it.")
        if not overwrite and _is_saved(target):
            raise _AlreadySaved(target)
        if not dry_run:
            _check_space(folder, chosen)
        yield chosen.as_format()

    def check(info: dict[str, Any], *, incomplete: bool = False) -> None:
        _check_video(link, info)

    def report(status: dict[str, Any]) -> None:
        if progress and status.get("status") == "downloading":
            total = status.get("total_bytes") or status.get("total_bytes_estimate")
            progress(status.get("downloaded_bytes") or 0, int(total) if total else None)

    def wait(n: int) -> int:
        """Seconds until a broken download resumes: 1, 2, then 4. yt-dlp passes n by name."""
        if notify:
            notify(f"The download was interrupted. Trying again ({n + 1}/{_DOWNLOAD_RETRIES})...")
        return 2**n

    options: dict[str, Any] = {
        "logger": logger,
        "noprogress": True,
        "progress_hooks": [report],
        "allowed_extractors": _EXTRACTORS,
        "js_runtimes": {name: {} for name in runtimes},
        "noplaylist": True,
        # yt-dlp's command retries broken downloads, but its library does not unless told to.
        # Refused requests (HTTP 403) are not repeated.
        "retries": _DOWNLOAD_RETRIES,
        "retry_sleep_functions": {"http": wait},
        # A missing piece of a segmented video would otherwise be left out without an error, and
        # the gap keeps its timing, so the duration check cannot notice it.
        "skip_unavailable_fragments": False,
        "match_filter": check,
        "format": choose,
        "merge_output_format": "mp4",
        "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
    }
    if link.platform is Platform.YOUTUBE and has_ipv4():
        # YouTube blocks IPv6 addresses far more readily (decision 14). This only picks the
        # outgoing address family; nothing listens for connections.
        options["source_address"] = "0.0.0.0"  # nosec B104

    try:
        # The requested quality is always the first choice, so if it is already here there is
        # nothing to ask the site. Other sizes are only known after reading the formats.
        requested = folder / file_name(link, quality)
        if not overwrite and _is_saved(requested):
            raise _AlreadySaved(requested)

        for site in (link.url, _MEDIA_SITES[link.platform]):
            check_proxy(site)
        if dry_run:
            with YoutubeDL(options) as ydl:
                ydl.extract_info(link.url, download=False)
            if chosen is None:
                raise ReelsError("No downloadable video was found.")
            return Result(
                Status.PLANNED,
                str(link),
                folder / file_name(link, chosen.quality),
                selection=chosen,
                size=chosen.expected_size,
            )

        folder.mkdir(parents=True, exist_ok=True)
        # Work in a hidden folder so an unfinished file never has a final name.
        with tempfile.TemporaryDirectory(prefix=".reels-dl-", dir=folder) as work:
            options["outtmpl"] = {"default": str(Path(work) / "video.%(ext)s")}
            with YoutubeDL(options) as ydl:
                info = ydl.extract_info(link.url, download=True)
            finished = Path(work) / "video.mp4"
            if chosen is None or not finished.is_file():
                raise ReelsError("No downloadable video was found.")
            media.verify(finished, chosen, info.get("duration"))
            target = folder / file_name(link, chosen.quality)
            finished.replace(target)
        return Result(Status.SAVED, str(link), target, chosen, target.stat().st_size)
    except _AlreadySaved as found:
        return Result(Status.SKIPPED, str(link), found.path, chosen, found.path.stat().st_size)
    except YoutubeDLError as error:
        raise ReelsError(_explain(link, error, logger.messages)) from error
    except OSError as error:
        raise ReelsError(f"Could not save the video: {error.strerror or error}") from error
