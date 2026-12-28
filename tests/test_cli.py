import io
import signal

import pytest

from reels_downloader import cli, engine, links, media
from reels_downloader.models import UPDATE_COMMAND, ReelsError, Result, Selection, Status

SHORT = "https://www.youtube.com/shorts/5DKndqOJ0c4"
REEL = "https://www.facebook.com/reel/1006644072202382"
SHARE = "https://www.facebook.com/share/v/AbC123xyz/"
REEL_LINK = links.parse_link(REEL)


def selection(width=720, height=1280, codec="H.264", has_audio=True, language=None):
    size = min(width, height)
    return Selection({"format_id": "x"}, None, width, height, size, codec, has_audio, language)


@pytest.fixture
def calls(monkeypatch):
    """Pretend every prerequisite is present and every download succeeds."""
    made = []

    def download(link, quality, folder, **extra):
        made.append((str(link), quality, extra))
        return Result(Status.SAVED, str(link), folder / f"{link.id}.mp4", selection(), 1_000_000)

    monkeypatch.setattr(cli, "check_prerequisites", lambda: {"node": "26.0.0"})
    monkeypatch.setattr(engine, "download", download)
    return made


def test_downloads_each_link_at_720_by_default(calls, tmp_path, capsys):
    assert cli.main([SHORT, REEL, "-o", str(tmp_path)]) == 0
    assert [(name, quality) for name, quality, _ in calls] == [
        ("youtube 5DKndqOJ0c4", 720),
        ("facebook 1006644072202382", 720),
    ]
    assert "2 saved" in capsys.readouterr().out


def test_share_link_and_reel_link_download_once(calls, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "resolve_link", lambda u: links.resolve_link(u, lambda _: REEL))
    assert cli.main([REEL, SHARE, REEL + "?mibextid=1", "-o", str(tmp_path)]) == 0
    assert len(calls) == 1


def test_one_failure_does_not_stop_the_rest(calls, tmp_path, monkeypatch, capsys):
    good = engine.download

    def flaky(link, *args, **extra):
        if link.platform == "youtube":
            raise ReelsError("refused")
        return good(link, *args, **extra)

    monkeypatch.setattr(engine, "download", flaky)
    assert cli.main([SHORT, "https://vimeo.com/1", REEL, "-o", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert "1 saved, 2 failed" in captured.out
    assert "failed: refused" in captured.err
    assert "Unsupported link: https://vimeo.com/1" in captured.err


@pytest.mark.parametrize("verbose", [True, False])
def test_technical_cause_is_shown_only_with_verbose(calls, tmp_path, monkeypatch, capsys, verbose):
    cause = OSError("Failed to resolve https://x.fbcdn.net/v.mp4?oh=SECRET")

    def unreachable(*_, **__):
        raise ReelsError("The connection failed.") from cause

    monkeypatch.setattr(engine, "download", unreachable)
    monkeypatch.setattr(cli, "resolve_link", lambda u: unreachable() if u == SHARE else REEL_LINK)
    assert cli.main([SHARE, REEL, "-o", str(tmp_path), *(["-v"] if verbose else [])]) == 1
    error = capsys.readouterr().err
    assert error.count("failed: The connection failed.") == 2
    assert error.count("cause: Failed to resolve https://x.fbcdn.net/") == (2 if verbose else 0)
    assert "SECRET" not in error


def test_retry_is_announced_without_verbose(calls, tmp_path, monkeypatch, capsys):
    good = engine.download

    def interrupted(*args, **extra):
        extra["progress"](1, 4)
        extra["notify"]("Trying again")
        return good(*args, **extra)

    monkeypatch.setattr(engine, "download", interrupted)
    monkeypatch.setattr(cli.sys.stderr, "isatty", lambda: True, raising=False)
    assert cli.main([REEL, "-o", str(tmp_path)]) == 0
    captured = capsys.readouterr()
    assert "\r\033[K  Trying again\n" in captured.err  # on a line of its own
    assert "Trying again" not in captured.out


@pytest.mark.parametrize("arguments", [[], ["-q", "999", SHORT], ["--nope", SHORT]])
def test_invalid_usage_exits_2(arguments, calls):
    with pytest.raises(SystemExit) as stopped:
        cli.main(arguments)
    assert stopped.value.code == 2


def test_output_path_that_is_a_file_exits_2(calls, tmp_path):
    (tmp_path / "file").touch()
    with pytest.raises(SystemExit) as stopped:
        cli.main([SHORT, "-o", str(tmp_path / "file")])
    assert stopped.value.code == 2


def test_missing_ffmpeg_exits_2_with_instructions(monkeypatch, capsys):
    monkeypatch.setattr(media.shutil, "which", lambda _: None)
    monkeypatch.setattr(media.sys, "platform", "linux")
    assert cli.main([SHORT]) == 2
    error = capsys.readouterr().err
    assert "sudo apt install ffmpeg" in error
    assert "Node.js 22+ or Deno 2.3+" in error


def test_doctor_reports_missing_tools(monkeypatch, capsys):
    monkeypatch.setattr(media.shutil, "which", lambda _: None)
    assert cli.main(["--doctor"]) == 2
    assert "missing" in capsys.readouterr().out


@pytest.mark.parametrize(("version", "old"), [("2020.01.01", True), ("2999.01.01", False)])
def test_doctor_explains_how_to_update_an_old_ytdlp(monkeypatch, capsys, version, old):
    monkeypatch.setattr("yt_dlp.version.__version__", version)
    cli.main(["--doctor"])
    lines = capsys.readouterr().out.splitlines()
    assert (f"yt-dlp      {version} (old)" in lines) is old
    assert (UPDATE_COMMAND in lines) is old


@pytest.mark.parametrize(
    ("version", "accepted"), [("26.15.1", True), ("22.0.0", True), ("20.19.0", False)]
)
def test_node_version_limit(monkeypatch, version, accepted):
    monkeypatch.setattr(media, "tool_version", lambda name, _: version if name == "node" else None)
    assert ("node" in media.js_runtimes()) is accepted


def test_unexpected_error_does_not_stop_the_rest(calls, tmp_path, monkeypatch, capsys):
    good = engine.download

    def broken(link, *args, **extra):
        if link.platform == "youtube":
            raise KeyError("https://x.fbcdn.net/v.mp4?oh=SECRET")
        return good(link, *args, **extra)

    monkeypatch.setattr(engine, "download", broken)
    assert cli.main([SHORT, REEL, "-v", "-o", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert "1 saved, 1 failed" in captured.out
    assert "Unexpected problem (KeyError)" in captured.err
    assert "SECRET" not in captured.err


def test_control_characters_never_reach_the_terminal(calls, tmp_path, capsys):
    assert cli.main(["https://evil.example/\x1b]0;title\x07\x1b[2J", "-o", str(tmp_path)]) == 1
    captured = capsys.readouterr()
    assert "\x1b" not in captured.out + captured.err
    assert "\x07" not in captured.out + captured.err


def test_output_that_cannot_show_a_character_does_not_crash(calls, tmp_path, monkeypatch):
    output = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
    monkeypatch.setattr(cli.sys, "stdout", output)
    monkeypatch.setattr(cli.sys, "stderr", io.TextIOWrapper(io.BytesIO(), encoding="ascii"))
    assert cli.main([SHORT, "https://evil.example/\x1b", "-o", str(tmp_path / "vid\u00e9os")]) == 1
    output.flush()
    assert b"vid?os" in output.buffer.getvalue()


def test_stop_request_exits_normally_and_restores_the_handler():
    before = signal.getsignal(signal.SIGTERM)
    with pytest.raises(SystemExit) as stopped, cli._clean_exit_when_stopped():
        signal.raise_signal(signal.SIGTERM)
    assert stopped.value.code == 128 + signal.SIGTERM
    assert signal.getsignal(signal.SIGTERM) is before


def test_unconfirmed_language_is_mentioned():
    chosen = Selection({"format_id": "x"}, None, 720, 1280, 720, "H.264", True, "ar", False)
    text = cli._describe(Result(Status.SAVED, "x", selection=chosen), 720)
    assert "could not confirm" in text


def test_notes_explain_surprises():
    text = cli._describe(
        Result(Status.SAVED, "x", size=5, selection=selection(540, 960, "AV1", has_audio=False)),
        480,
    )
    assert "480p is not available, so this is 540p" in text
    assert "cannot open AV1" in text
    assert "no audio in the source" in text


def test_file_skipped_without_asking_the_site_shows_its_size():
    text = cli._describe(Result(Status.SKIPPED, "x", "a.mp4", size=58_600_000), 720)
    assert text == "  skipped: a.mp4\n  58.6 MB"


@pytest.mark.parametrize(
    ("status", "size", "shown"),
    [
        (Status.PLANNED, 89_800_000, "about 89.8 MB"),
        (Status.PLANNED, 29_708_000_000, "about 29.7 GB"),
        (Status.SAVED, 89_800_000, "H.264, 89.8 MB"),
        (Status.PLANNED, None, "720x1280, H.264"),
    ],
)
def test_sizes_are_readable_and_marked_as_estimates(status, size, shown):
    text = cli._describe(Result(status, "x", "a.mp4", selection(), size), 720)
    assert text.endswith(shown)
