"""Command-line options, output and exit codes."""

from __future__ import annotations

import argparse
import contextlib
import os
import platform
import signal
import sys
import traceback
from collections import Counter
from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path
from types import FrameType

from . import __version__
from .links import resolve_link
from .media import check_prerequisites, js_runtimes, tool_version
from .models import (
    DEFAULT_QUALITY,
    QUALITIES,
    UPDATE_COMMAND,
    PrerequisiteError,
    ReelsError,
    Result,
    Status,
    VideoLink,
    readable_size,
)

EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_INTERRUPTED = 0, 1, 2, 130
_STALE_AFTER_DAYS = 60


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reels-dl",
        description="Download YouTube videos, YouTube Shorts and Facebook Reels as MP4 files.",
        epilog="Only download videos you own or have permission to save.",
    )
    parser.add_argument(
        "urls", nargs="*", metavar="URL", help="one or more YouTube or Facebook video links"
    )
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


def _printable(text: object) -> str:
    """Replace control characters, which could otherwise change what the terminal shows."""
    return "".join(c if c.isprintable() or c == "\n" else "?" for c in str(text))


def _allow_any_text() -> None:
    """Show "?" for characters the terminal cannot display, instead of crashing."""
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(errors="replace")  # type: ignore[union-attr]


@contextlib.contextmanager
def _clean_exit_when_stopped() -> Iterator[None]:
    """Turn a stop request or closed terminal into a normal exit, so partial files are removed."""

    def stop(number: int, _: FrameType | None) -> None:
        raise SystemExit(128 + number)

    names = [name for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)]
    before = {name: signal.signal(getattr(signal, name), stop) for name in names}
    try:
        yield
    finally:
        for name, handler in before.items():
            signal.signal(getattr(signal, name), handler)


def _say(message: str) -> None:
    print(_printable(message), flush=True)


def _error(message: str) -> None:
    print(_printable(message), file=sys.stderr)


def _doctor() -> int:
    from yt_dlp.version import __version__ as ytdlp_version

    from .engine import has_ipv4

    runtimes = ", ".join(f"{name} {version}" for name, version in js_runtimes().items())
    try:
        age = (date.today() - date(*map(int, ytdlp_version.split(".")[:3]))).days
    except (TypeError, ValueError):
        age = 0
    is_old = age > _STALE_AFTER_DAYS
    rows = {
        "reels-dl": __version__,
        "Python": platform.python_version(),
        "yt-dlp": ytdlp_version + (" (old)" if is_old else ""),
        "ffmpeg": tool_version("ffmpeg") or "missing",
        "ffprobe": tool_version("ffprobe") or "missing",
        "JavaScript": runtimes or "missing",
        "IPv4": "yes" if has_ipv4() else "no (YouTube may block IPv6)",
    }
    for name, value in rows.items():
        print(f"{name:<11} {value}")
    if is_old:
        print(f"\nyt-dlp is old, so downloads may fail. Update with:\n{UPDATE_COMMAND}")
    try:
        check_prerequisites()
    except PrerequisiteError as error:
        _error(f"\n{error}")
        return EXIT_USAGE
    print("\nReady.")
    return EXIT_OK


class _ProgressLine:
    """A single updating line, shown only when stderr is a terminal."""

    def __init__(self) -> None:
        self._enabled = sys.stderr.isatty()

    def update(self, done: int, total: int | None) -> None:
        if self._enabled:
            amount = (
                f"{done / total:4.0%} of {readable_size(total)}" if total else readable_size(done)
            )
            print(f"\r  downloading {amount}\033[K", end="", file=sys.stderr, flush=True)

    def clear(self) -> None:
        if self._enabled:
            print("\r\033[K", end="", file=sys.stderr, flush=True)


def _describe(result: Result, quality: int) -> str:
    selection = result.selection
    if selection is None:  # skipped without asking the site, so only the file is known
        size = "" if result.size is None else f"\n  {readable_size(result.size)}"
        return f"  {result.status}: {result.path}{size}"
    details = [f"{selection.width}x{selection.height}", selection.codec]
    if not selection.has_audio:
        details.append("no audio in the source")
    elif selection.language:
        details.append(f"audio {selection.language}")
    if result.size is not None:
        about = "about " if result.status is Status.PLANNED else ""
        details.append(about + readable_size(result.size))
    lines = [f"  {result.status}: {result.path}", f"  {', '.join(details)}"]
    if selection.quality != quality:
        lines.append(f"  note: {quality}p is not available, so this is {selection.quality}p")
    if not selection.language_confirmed:
        lines.append("  note: could not confirm that this is the original audio language")
    if selection.codec != "H.264":
        lines.append(f"  note: some older players cannot open {selection.codec}")
    return "\n".join(lines)


def _failure(source: str, error: ReelsError) -> Result:
    from .engine import redact

    cause = redact(str(error.__cause__)) if error.__cause__ else None
    return Result(Status.FAILED, source, error=str(error), cause=cause)


def _resolve_all(urls: Sequence[str]) -> list[VideoLink | Result]:
    """Resolve every link in order, dropping repeats of the same video."""
    items: list[VideoLink | Result] = []
    for url in dict.fromkeys(url.strip() for url in urls):
        try:
            link = resolve_link(url)
        except ReelsError as error:
            items.append(_failure(url, error))
            continue
        if link not in items:
            items.append(link)
    return items


def _run(args: argparse.Namespace, runtimes: dict[str, str]) -> int:
    from .engine import download, redact

    items = _resolve_all(args.urls)
    counts: Counter[Status] = Counter()
    for number, item in enumerate(items, 1):
        prefix = f"[{number}/{len(items)}]"
        if isinstance(item, Result):
            result = item
            _say(f"{prefix} {item.source}")
        else:
            _say(f"{prefix} {item}")
            line = _ProgressLine()

            def notify(message: str, line: _ProgressLine = line) -> None:
                line.clear()
                _error(f"  {message}")

            try:
                result = download(
                    item,
                    args.quality,
                    args.output,
                    runtimes=runtimes,
                    overwrite=args.overwrite,
                    dry_run=args.dry_run,
                    progress=line.update,
                    notify=notify,
                    log=(lambda message: _error(f"  {message}")) if args.verbose else None,
                )
            except ReelsError as error:
                result = _failure(str(item), error)
            except Exception as error:  # one bad video must not stop the others
                if args.verbose:
                    _error(redact(traceback.format_exc()))
                message = f"Unexpected problem ({type(error).__name__}). Use -v for details."
                result = Result(Status.FAILED, str(item), error=message)
            finally:
                line.clear()
        counts[result.status] += 1
        if result.status is Status.FAILED:
            _error("  failed: " + (result.error or "").replace("\n", "\n  "))
            if args.verbose and result.cause:
                _error(f"  cause: {result.cause}")
        else:
            _say(_describe(result, args.quality))

    if len(items) > 1:
        print("\n" + ", ".join(f"{counts[s]} {s}" for s in Status if counts[s]))
    return EXIT_FAILED if counts[Status.FAILED] else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    _allow_any_text()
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
        with _clean_exit_when_stopped():
            return _run(args, runtimes)
    except KeyboardInterrupt:
        _error("\nStopped.")
        return EXIT_INTERRUPTED
    except BrokenPipeError:  # the program reading the output, such as head, has closed
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return EXIT_FAILED
