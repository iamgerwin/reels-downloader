"""Command-line options, output and exit codes."""

from __future__ import annotations

import argparse
import platform
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from . import __version__
from .links import resolve_link
from .media import check_prerequisites, js_runtimes, tool_version
from .models import (
    DEFAULT_QUALITY,
    QUALITIES,
    PrerequisiteError,
    ReelsError,
    Result,
    Status,
    VideoLink,
)

EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_INTERRUPTED = 0, 1, 2, 130
_STALE_AFTER_DAYS = 60


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reels-dl",
        description="Download Facebook Reels and YouTube Shorts as MP4 files.",
        epilog="Only download videos you own or have permission to save.",
    )
    parser.add_argument("urls", nargs="*", metavar="URL", help="one or more Reel or Shorts links")
    parser.add_argument(
        "-q",
        "--quality",
        type=int,
        choices=QUALITIES,
        default=DEFAULT_QUALITY,
        help="target quality (default: %(default)s)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("downloads"),
        metavar="DIR",
        help="destination folder (default: ./downloads)",
    )
    parser.add_argument("--overwrite", action="store_true", help="replace existing files")
    parser.add_argument("--dry-run", action="store_true", help="show what would be downloaded")
    parser.add_argument("--doctor", action="store_true", help="check what the app needs to run")
    parser.add_argument("-v", "--verbose", action="store_true", help="show detailed logs")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _error(message: str) -> None:
    print(message, file=sys.stderr)


def _doctor() -> int:
    from yt_dlp.version import __version__ as ytdlp_version

    from .engine import has_ipv4

    runtimes = ", ".join(f"{name} {version}" for name, version in js_runtimes().items())
    try:
        age = (date.today() - date(*map(int, ytdlp_version.split(".")[:3]))).days
    except (TypeError, ValueError):
        age = 0
    note = " (old: run uv tool upgrade reels-downloader)" if age > _STALE_AFTER_DAYS else ""
    rows = {
        "reels-dl": __version__,
        "Python": platform.python_version(),
        "yt-dlp": ytdlp_version + note,
        "ffmpeg": tool_version("ffmpeg") or "missing",
        "ffprobe": tool_version("ffprobe") or "missing",
        "JavaScript": runtimes or "missing",
        "IPv4": "yes" if has_ipv4() else "no (YouTube may block IPv6)",
    }
    for name, value in rows.items():
        print(f"{name:<11} {value}")
    try:
        check_prerequisites()
    except PrerequisiteError as error:
        _error(f"\n{error}")
        return EXIT_USAGE
    print("\nReady.")
    return EXIT_OK


def _megabytes(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB"


class _ProgressLine:
    """A single updating line, shown only when stderr is a terminal."""

    def __init__(self) -> None:
        self._enabled = sys.stderr.isatty()

    def update(self, done: int, total: int | None) -> None:
        if self._enabled:
            amount = f"{done / total:4.0%} of {_megabytes(total)}" if total else _megabytes(done)
            print(f"\r  downloading {amount}\033[K", end="", file=sys.stderr, flush=True)

    def clear(self) -> None:
        if self._enabled:
            print("\r\033[K", end="", file=sys.stderr, flush=True)


def _describe(result: Result, quality: int) -> str:
    selection = result.selection
    assert selection is not None
    details = [f"{selection.width}x{selection.height}", selection.codec]
    if not selection.has_audio:
        details.append("no audio in the source")
    elif selection.language:
        details.append(f"audio {selection.language}")
    if result.size is not None:
        details.append(_megabytes(result.size))
    lines = [f"  {result.status}: {result.path}", f"  {', '.join(details)}"]
    if selection.quality != quality:
        lines.append(f"  note: {quality}p is not available, so this is {selection.quality}p")
    if selection.codec != "H.264":
        lines.append(f"  note: some older players cannot open {selection.codec}")
    return "\n".join(lines)


def _resolve_all(urls: Sequence[str]) -> list[VideoLink | Result]:
    """Resolve every link in order, dropping repeats of the same video."""
    items: list[VideoLink | Result] = []
    for url in dict.fromkeys(url.strip() for url in urls):
        try:
            link = resolve_link(url)
        except ReelsError as error:
            items.append(Result(Status.FAILED, url, error=str(error)))
            continue
        if link not in items:
            items.append(link)
    return items


def _run(args: argparse.Namespace, runtimes: dict[str, str]) -> int:
    from .engine import download

    items = _resolve_all(args.urls)
    counts: Counter[Status] = Counter()
    for number, item in enumerate(items, 1):
        prefix = f"[{number}/{len(items)}]"
        if isinstance(item, Result):
            result = item
            print(f"{prefix} {item.source}", flush=True)
        else:
            print(f"{prefix} {item}", flush=True)
            line = _ProgressLine()
            try:
                result = download(
                    item,
                    args.quality,
                    args.output,
                    runtimes=runtimes,
                    overwrite=args.overwrite,
                    dry_run=args.dry_run,
                    progress=line.update,
                    log=(lambda message: _error(f"  {message}")) if args.verbose else None,
                )
            except ReelsError as error:
                result = Result(Status.FAILED, str(item), error=str(error))
            finally:
                line.clear()
        counts[result.status] += 1
        if result.status is Status.FAILED:
            _error("  failed: " + (result.error or "").replace("\n", "\n  "))
        else:
            print(_describe(result, args.quality), flush=True)

    if len(items) > 1:
        print("\n" + ", ".join(f"{counts[s]} {s}" for s in Status if counts[s]))
    return EXIT_FAILED if counts[Status.FAILED] else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.doctor:
        return _doctor()
    if not args.urls:
        parser.error("at least one URL is required")
    if args.output.exists() and not args.output.is_dir():
        parser.error(f"the output path is not a folder: {args.output}")
    try:
        runtimes = check_prerequisites()
    except PrerequisiteError as error:
        _error(str(error))
        return EXIT_USAGE
    try:
        return _run(args, runtimes)
    except KeyboardInterrupt:
        _error("\nStopped.")
        return EXIT_INTERRUPTED
