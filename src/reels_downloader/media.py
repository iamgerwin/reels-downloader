"""Checks that rely on ffmpeg, ffprobe and the JavaScript runtime."""

from __future__ import annotations

import errno
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import certifi

from .models import MediaInfo, PrerequisiteError, ReelsError, Selection
from .proxy import https_proxy

# yt-dlp's name for each supported runtime, with the oldest version it accepts.
_RUNTIMES = {"deno": (2, 3), "node": (22, 0)}

_PROBE_TIMEOUT = 60  # seconds
# ffprobe's error codes for a lost connection: its own "End of file" and the system's codes.
_NETWORK_CODES = {
    -541478725,
    -errno.EIO,
    -errno.EPIPE,
    -errno.ECONNABORTED,
    -errno.ECONNREFUSED,
    -errno.ECONNRESET,
    -errno.EHOSTUNREACH,
    -errno.ENETDOWN,
    -errno.ENETUNREACH,
    -errno.ETIMEDOUT,
}
# A connection that breaks later is reported as invalid data. Only the messages show the reason.
_INVALID_DATA = -1094995529
_NETWORK_MESSAGE = re.compile(r"^\[(?:tcp|tls|https|httpproxy) @.*", re.MULTILINE)


class ConnectionLost(ReelsError):
    """A link could not be reached safely, so nothing is known about the video behind it."""

    def __init__(self, cause: str, *, untrusted: bool = False) -> None:
        super().__init__(f"ffprobe: {cause}")
        self.untrusted = untrusted


def _install_hint(linux: str, mac: str, windows: str) -> str:
    if sys.platform == "darwin":
        return mac
    return windows if sys.platform == "win32" else linux


def tool_version(command: str, flag: str = "-version") -> str | None:
    """The version a tool prints, or None if it cannot run."""
    path = shutil.which(command)
    if not path:
        return None
    try:
        output = subprocess.run([path, flag], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    # ffmpeg development builds have names like N-130957 instead of a dotted number.
    match = re.search(r"\bversion (\S+)", output) or re.search(r"(\d+(?:\.\d+)+)", output)
    return match.group(1) if match else "unknown"


def js_runtimes() -> dict[str, str]:
    """Installed JavaScript runtimes that yt-dlp supports, with their versions."""
    found = {}
    for name, minimum in _RUNTIMES.items():
        version = tool_version(name, "--version")
        if version and version != "unknown":
            major, minor = (int(part) for part in version.split(".")[:2])
            if (major, minor) >= minimum:
                found[name] = version
    return found


def check_prerequisites() -> dict[str, str]:
    """Return the usable JavaScript runtimes, or raise with install instructions."""
    missing = []
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        hint = _install_hint(
            "sudo apt install ffmpeg", "brew install ffmpeg", "winget install Gyan.FFmpeg"
        )
        missing.append(f"ffmpeg and ffprobe are required. Install them with: {hint}")
    runtimes = js_runtimes()
    if not runtimes:
        missing.append(
            "Node.js 22+ or Deno 2.3+ is required for YouTube. "
            "Install one from https://nodejs.org or https://deno.com"
        )
    if missing:
        raise PrerequisiteError("\n".join(missing))
    return runtimes


def _check_connection(error: dict[str, Any], messages: str) -> None:
    """Raise ConnectionLost if ffprobe failed because of the network.

    Any other failure, such as an HTTP 403, means that the site did answer. The messages can
    contain a signed link, so only ffprobe's short description is kept.
    """
    network = " ".join(_NETWORK_MESSAGE.findall(messages))
    if error["code"] in _NETWORK_CODES or (error["code"] == _INVALID_DATA and network):
        if "certificate" in network.lower():
            raise ConnectionLost("the certificate is not trusted", untrusted=True)
        raise ConnectionLost(f"the connection was lost ({error['string']})")


def probe(source: str | Path) -> MediaInfo:
    """Read the size, codec and audio of a local file or an HTTPS link.

    Raises ConnectionLost if a link could not be reached, and ReelsError for anything else.
    """
    environment = dict(os.environ)
    # Always read the file as MP4. If ffprobe guessed the type, a playlist posing as a
    # video could make it open other files or links.
    command = ["ffprobe", "-v", "error", "-f", "mov"]
    if isinstance(source, str):
        # ffprobe does not check certificates unless told to.
        command += ["-tls_verify", "1", "-ca_file", certifi.where()]
        command += ["-protocol_whitelist", "https,tls,tcp,httpproxy"]
        # It also only knows http_proxy. The value can hold a password, so it is passed in the
        # environment and not as an argument, which other users could see.
        environment.pop("http_proxy", None)
        if proxy := https_proxy(source):
            environment["http_proxy"] = proxy
    command += [
        "-show_error",
        "-show_entries",
        "stream=codec_type,codec_name,width,height:format=duration",
        "-of",
        "json",
        source if isinstance(source, str) else str(source.resolve()),
    ]
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, timeout=_PROBE_TIMEOUT, env=environment
        )
        data = json.loads(done.stdout)
        if isinstance(source, str) and "error" in data:
            _check_connection(data["error"], done.stderr)
        video = next(s for s in data["streams"] if s["codec_type"] == "video")
        duration = data.get("format", {}).get("duration")
        return MediaInfo(
            width=video["width"],
            height=video["height"],
            video_codec=video["codec_name"],
            has_audio=any(s["codec_type"] == "audio" for s in data["streams"]),
            duration=float(duration) if duration else None,
        )
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, StopIteration) as error:
        if isinstance(source, str) and isinstance(error, subprocess.TimeoutExpired):
            raise ConnectionLost(f"no answer within {_PROBE_TIMEOUT} seconds") from None
        # Deliberately generic: ffprobe's own message can contain a signed link.
        raise ReelsError("ffprobe could not read the video.") from None


def verify(path: Path, selection: Selection, expected_duration: float | None) -> None:
    """Raise if a finished file does not match what was selected."""
    info = probe(path)
    if (info.width, info.height) != (selection.width, selection.height):
        raise ReelsError(
            f"The saved video is {info.width}x{info.height}, "
            f"expected {selection.width}x{selection.height}."
        )
    if selection.has_audio and not info.has_audio:
        raise ReelsError("The saved video has no audio, but the source does.")
    if expected_duration and info.duration is not None:
        allowed = max(1.0, expected_duration * 0.01)
        if abs(info.duration - expected_duration) > allowed:
            raise ReelsError(
                f"The saved video lasts {info.duration:.1f} s, expected {expected_duration:.1f} s."
            )
