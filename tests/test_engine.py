"""Engine tests with a stand-in for yt-dlp and tiny real media files."""

import http.server
import shutil
import subprocess
import sys
import threading
import time

import pytest
from yt_dlp import YoutubeDL
from yt_dlp.networking.exceptions import (
    CertificateVerifyError,
    ProxyError,
    SSLError,
    TransportError,
)
from yt_dlp.utils import DownloadError

from reels_downloader import engine, media
from reels_downloader.models import UPDATE_COMMAND, Platform, ReelsError, Status, VideoLink

SHORT = VideoLink(Platform.YOUTUBE, "5DKndqOJ0c4")
REEL = VideoLink(Platform.FACEBOOK, "1006644072202382")
VIDEO = {
    "format_id": "136",
    "vcodec": "avc1",
    "acodec": "none",
    "width": 72,
    "height": 128,
    "protocol": "https",
}
AUDIO = {"format_id": "140", "vcodec": "none", "acodec": "mp4a.40.2", "protocol": "https"}

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")


def make_media(path, size="72x128", seconds=2, audio=True):
    command = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    command += [f"testsrc=size={size}:rate=10:duration={seconds}"]
    if audio:
        command += ["-f", "lavfi", "-i", f"sine=duration={seconds}"]
    subprocess.run([*command, "-shortest", str(path)], check=True)


@pytest.fixture
def fake(monkeypatch):
    """Replace yt-dlp. Tests adjust what the pretend site returns."""

    class Fake:
        def __init__(self):
            self.formats = [VIDEO, AUDIO]
            self.media = {}
            self.duration = 2.0
            self.info = {}
            self.error = None
            self.cause = None
            self.warnings = ()
            self.options = None
            self.downloads = 0

    state = Fake()

    class FakeYoutubeDL:
        def __init__(self, options):
            self.options = state.options = options

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def extract_info(self, url, download):
            state.url = url
            for message in state.warnings:
                self.options["logger"].warning(message)
            if state.error:
                raise DownloadError(state.error, (type(state.cause), state.cause, None))
            found = {"id": url.rsplit("/", 1)[1], "duration": state.duration, **state.info}
            self.options["match_filter"](found, incomplete=False)
            if not list(self.options["format"]({"formats": state.formats})):
                raise DownloadError("ERROR: [youtube] x: Requested format is not available")
            if download:
                state.downloads += 1
                template = self.options["outtmpl"]["default"]
                make_media(template % {"ext": "mp4"}, **state.media)
            return found

    monkeypatch.setattr(engine, "YoutubeDL", FakeYoutubeDL)
    monkeypatch.setattr(engine, "has_ipv4", lambda: True)
    return state


def run(link, folder, quality=720, **extra):
    return engine.download(link, quality, folder, runtimes=["node"], **extra)


@needs_ffmpeg
def test_saves_under_the_real_quality_and_leaves_nothing_else(fake, tmp_path):
    result = run(SHORT, tmp_path / "new" / "folder")
    assert result.status is Status.SAVED
    assert result.path.name == "youtube_5DKndqOJ0c4_72p.mp4"
    assert list(result.path.parent.iterdir()) == [result.path]
    assert result.size == result.path.stat().st_size


@needs_ffmpeg
def test_skips_then_overwrites(fake, tmp_path):
    run(SHORT, tmp_path)
    assert run(SHORT, tmp_path).status is Status.SKIPPED
    assert fake.downloads == 1
    assert run(SHORT, tmp_path, overwrite=True).status is Status.SAVED
    assert fake.downloads == 2


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("quality", [480, 720, 1080])
def test_saved_quality_is_skipped_without_contacting_the_site(fake, tmp_path, quality, dry_run):
    saved = tmp_path / f"youtube_5DKndqOJ0c4_{quality}p.mp4"
    saved.write_bytes(b"12345")
    fake.error = "ERROR: the site was contacted"
    result = run(SHORT, tmp_path, quality, dry_run=dry_run)
    assert (result.status, result.path, result.size) == (Status.SKIPPED, saved, 5)
    assert fake.options is None


@pytest.mark.parametrize(
    ("name", "extra"),
    [
        ("youtube_5DKndqOJ0c4_720p.mp4", {"overwrite": True}),
        ("youtube_5DKndqOJ0c4_480p.mp4", {}),
        ("youtube_5DKndqOJ0c4_720p.mp4", {"quality": 1080}),
        ("facebook_5DKndqOJ0c4_720p.mp4", {}),
    ],
)
def test_any_other_saved_file_does_not_count(fake, tmp_path, name, extra):
    (tmp_path / name).write_bytes(b"12345")
    assert run(SHORT, tmp_path, dry_run=True, **extra).status is Status.PLANNED


@needs_ffmpeg
@pytest.mark.parametrize("quality", [72, 720])  # found before and after asking the site
def test_empty_file_does_not_count_as_saved(fake, tmp_path, quality):
    empty = tmp_path / "youtube_5DKndqOJ0c4_72p.mp4"
    empty.touch()
    assert run(SHORT, tmp_path, quality, dry_run=True).status is Status.PLANNED
    assert empty.stat().st_size == 0
    result = run(SHORT, tmp_path, quality)
    assert (result.status, result.path) == (Status.SAVED, empty)
    assert result.size == empty.stat().st_size > 0


@pytest.mark.parametrize("extra", [{}, {"overwrite": True}, {"dry_run": True}, {"quality": 72}])
def test_folder_with_the_name_of_the_video_is_reported_first(fake, tmp_path, extra):
    folder = tmp_path / "youtube_5DKndqOJ0c4_72p.mp4"
    folder.mkdir()
    (folder / "keep").touch()
    with pytest.raises(ReelsError, match="A folder has the name of this video"):
        run(SHORT, tmp_path, **extra)
    assert fake.downloads == 0
    assert (folder / "keep").exists()


def test_folder_with_another_name_is_not_in_the_way(fake, tmp_path):
    (tmp_path / "youtube_5DKndqOJ0c4_720p.mp4").mkdir()
    assert run(SHORT, tmp_path, dry_run=True).status is Status.PLANNED


@needs_ffmpeg
@pytest.mark.parametrize(
    ("media", "duration", "message"),
    [
        ({"size": "36x64"}, 2.0, "36x64, expected 72x128"),
        ({"audio": False}, 2.0, "has no audio"),
        ({}, 30.0, "expected 30.0 s"),
    ],
)
def test_wrong_result_is_never_saved(fake, tmp_path, media, duration, message):
    fake.media, fake.duration = media, duration
    with pytest.raises(ReelsError, match=message):
        run(SHORT, tmp_path)
    assert list(tmp_path.iterdir()) == []


@needs_ffmpeg
def test_failed_overwrite_keeps_the_old_file(fake, tmp_path):
    before = run(SHORT, tmp_path).path.read_bytes()
    fake.media = {"size": "36x64"}
    with pytest.raises(ReelsError):
        run(SHORT, tmp_path, overwrite=True)
    assert (tmp_path / "youtube_5DKndqOJ0c4_72p.mp4").read_bytes() == before


@needs_ffmpeg
def test_silent_video_is_saved(fake, tmp_path):
    fake.formats, fake.media = [VIDEO], {"audio": False}
    result = run(REEL, tmp_path)
    assert result.status is Status.SAVED
    assert not result.selection.has_audio


def test_dry_run_writes_nothing(fake, tmp_path):
    result = run(SHORT, tmp_path / "later", dry_run=True)
    assert result.status is Status.PLANNED
    assert not (tmp_path / "later").exists()


@pytest.mark.parametrize(
    ("video", "audio", "expected"),
    [
        ({"filesize": 900}, {"filesize": 100}, 1000),
        ({"filesize_approx": 900}, {"filesize": 100}, 1000),
        ({"filesize": 900}, {}, None),
        ({}, {}, None),
    ],
)
def test_preview_gives_the_expected_size_if_it_is_known(fake, tmp_path, video, audio, expected):
    fake.formats = [{**VIDEO, **video}, {**AUDIO, **audio}]
    assert run(SHORT, tmp_path, dry_run=True).size == expected


def disk_with(monkeypatch, free):
    usage = shutil.disk_usage("/")._replace(free=free)
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda _: usage)


@needs_ffmpeg
@pytest.mark.parametrize(
    ("formats", "needed"),
    [
        # Separate tracks are merged into a new file, so both exist for a moment.
        ([{**VIDEO, "filesize": 9_000_000_000}, {**AUDIO, "filesize": 1_000_000_000}], 20),
        ([{**VIDEO, "acodec": "mp4a", "filesize": 10_000_000_000}], 10),
    ],
)
def test_download_that_cannot_fit_is_refused_before_it_starts(
    fake, tmp_path, monkeypatch, formats, needed
):
    fake.formats = formats
    disk_with(monkeypatch, needed * 1_000_000_000 - 1)
    with pytest.raises(ReelsError, match=rf"needs about {needed}\.0 GB .* {needed}\.0 GB is free"):
        run(SHORT, tmp_path)
    assert fake.downloads == 0
    assert list(tmp_path.iterdir()) == []
    assert run(SHORT, tmp_path, dry_run=True).status is Status.PLANNED
    disk_with(monkeypatch, needed * 1_000_000_000)
    assert run(SHORT, tmp_path).status is Status.SAVED


@needs_ffmpeg
def test_unknown_size_is_not_a_reason_to_refuse(fake, tmp_path, monkeypatch):
    disk_with(monkeypatch, 1)
    assert run(REEL, tmp_path).status is Status.SAVED


@pytest.mark.parametrize(("link", "name"), [(SHORT, "720p"), (REEL, "546p")])
def test_only_youtube_is_measured_by_its_frame(fake, tmp_path, link, name):
    fake.formats = [{**VIDEO, "width": 1280, "height": 546}, AUDIO]
    result = run(link, tmp_path, dry_run=True)
    assert result.path.name.endswith(f"_{name}.mp4")
    assert (result.selection.width, result.selection.height) == (1280, 546)


def test_ytdlp_is_restricted(fake, tmp_path):
    run(SHORT, tmp_path, dry_run=True)
    assert fake.options["allowed_extractors"] == ["youtube", "facebook", "facebook:reel"]
    assert fake.options["js_runtimes"] == {"node": {}}
    assert fake.url == SHORT.url


def test_only_youtube_is_forced_to_ipv4(fake, tmp_path, monkeypatch):
    run(SHORT, tmp_path, dry_run=True)
    assert fake.options["source_address"] == "0.0.0.0"
    run(REEL, tmp_path, dry_run=True)
    assert "source_address" not in fake.options
    monkeypatch.setattr(engine, "has_ipv4", lambda: False)
    run(SHORT, tmp_path, dry_run=True)
    assert "source_address" not in fake.options


BASIC = {**VIDEO, "format_id": "18", "acodec": "mp4a", "width": 360, "height": 640, "tbr": 9000}


@pytest.mark.parametrize("others", [[], [AUDIO], [VIDEO]])
def test_limited_youtube_response_is_refused(fake, tmp_path, others):
    """The basic file may be a dub, so it cannot fill in for missing video or audio."""
    fake.formats = [{**BASIC, "language": "ar"}, *others]
    with pytest.raises(ReelsError, match="limited 360p version"):
        run(SHORT, tmp_path)


def test_old_video_uses_the_proper_tracks_and_not_the_basic_file(fake, tmp_path, load_formats):
    fake.formats = load_formats("youtube_old")
    result = run(SHORT, tmp_path, dry_run=True)
    assert result.path.name == "youtube_5DKndqOJ0c4_240p.mp4"
    assert result.selection.codec == "H.264"
    assert result.selection.video["format_id"] == "133"
    assert result.selection.audio["format_id"] == "140"


def test_silent_old_video_is_not_mistaken_for_a_limited_response(fake, tmp_path):
    fake.formats = [{**BASIC, "acodec": "none"}, {**VIDEO, "width": 360, "height": 640}]
    result = run(SHORT, tmp_path, dry_run=True)
    assert (result.selection.video["format_id"], result.selection.has_audio) == ("136", False)


def test_the_basic_file_rule_is_only_for_youtube(fake, tmp_path):
    fake.formats = [BASIC]
    assert run(REEL, tmp_path, dry_run=True).selection.video["format_id"] == "18"


@pytest.mark.parametrize(
    ("info", "message"),
    [
        ({"is_live": True}, "live stream"),
        ({"live_status": "is_upcoming"}, "live stream"),
        ({"id": "999"}, "different video"),
    ],
)
@pytest.mark.parametrize("dry_run", [True, False])
def test_only_the_requested_finished_video_is_accepted(fake, tmp_path, info, message, dry_run):
    fake.info = info
    with pytest.raises(ReelsError, match=message):
        run(REEL, tmp_path, dry_run=dry_run)
    assert fake.downloads == 0
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("link", [SHORT, REEL])
def test_invalid_proxy_stops_only_what_needs_the_site(fake, tmp_path, monkeypatch, link):
    monkeypatch.setenv("HTTPS_PROXY", "http://me:SECRET/x@proxy:1")
    with pytest.raises(ReelsError, match="The proxy setting is not a valid address"):
        run(link, tmp_path)
    assert fake.options is None
    (tmp_path / engine.file_name(link, 720)).write_bytes(b"12345")
    assert run(link, tmp_path).status is Status.SKIPPED


@pytest.mark.parametrize(
    ("link", "page", "media"),
    [(SHORT, "youtube.com", "googlevideo.com"), (REEL, "facebook.com", "fbcdn.net")],
)
def test_invalid_proxy_matters_unless_page_and_media_bypass_it(
    fake, tmp_path, monkeypatch, link, page, media
):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy:port")
    monkeypatch.setenv("NO_PROXY", page)
    with pytest.raises(ReelsError, match="The proxy setting is not a valid address"):
        run(link, tmp_path)
    monkeypatch.setenv("NO_PROXY", f"{page},{media}")
    assert run(link, tmp_path, dry_run=True).status is Status.PLANNED


def test_unrelated_403_warning_does_not_hide_the_real_reason(fake, tmp_path):
    fake.warnings = ["[youtube] x: Unable to download API page: HTTP Error 403: Forbidden"]
    fake.error = "ERROR: [youtube] x: Private video"
    with pytest.raises(ReelsError, match=r"^Private video$"):
        run(SHORT, tmp_path)


def test_nothing_found_does_not_mention_ytdlp_options(fake, tmp_path):
    fake.formats = []
    with pytest.raises(ReelsError, match=r"^No downloadable video was found\.$"):
        run(REEL, tmp_path)


def test_hidden_403_is_explained(fake, tmp_path):
    fake.warnings = ["[youtube] x: Unable to download API page: HTTP Error 403: Forbidden"]
    fake.error = "ERROR: [youtube] x: Requested format is not available"
    with pytest.raises(ReelsError, match="YouTube refused") as caught:
        run(SHORT, tmp_path)
    assert str(caught.value).endswith(f"\n{UPDATE_COMMAND}")  # on its own line, easy to copy


@pytest.mark.parametrize(
    ("cause", "shown"),
    [
        (TransportError("Failed to resolve"), r"^The connection to Facebook failed\. Check"),
        (ProxyError("Unable to connect to proxy"), r"^The connection to Facebook failed\. Check"),
        (SSLError("EOF occurred"), r"^The connection to Facebook failed\. Check"),
        (CertificateVerifyError("self-signed"), r"^The secure connection to Facebook could not"),
    ],
)
def test_connection_problems_are_explained(fake, tmp_path, cause, shown):
    fake.cause = cause
    fake.error = f"ERROR: [facebook] 1: Unable to download webpage: {cause} (caused by {cause!r})"
    with pytest.raises(ReelsError, match=shown) as caught:
        run(REEL, tmp_path)
    assert str(cause) not in str(caught.value)


HD = {"format_id": "hd", "url": "https://x.fbcdn.net/v.mp4?oh=SECRET", "protocol": "https"}
AV1 = {**VIDEO, "format_id": "av1", "vcodec": "av01", "acodec": "mp4a.40.2"}


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("others", [[], [AV1]])
@pytest.mark.parametrize(
    ("untrusted", "shown"),
    [(False, "The connection to Facebook failed"), (True, "The secure connection to Facebook")],
)
def test_lost_connection_during_the_check_is_never_hidden(
    fake, tmp_path, monkeypatch, others, dry_run, untrusted, shown
):
    """It would otherwise save AV1 without a word, or claim that there is no video."""

    def probe(_):
        raise media.ConnectionLost("Connection refused", untrusted=untrusted)

    monkeypatch.setattr(engine.media, "probe", probe)
    fake.formats = [HD, *others]
    with pytest.raises(ReelsError, match=shown) as caught:
        run(REEL, tmp_path, dry_run=dry_run)
    assert "Connection refused" in str(caught.value.__cause__)
    assert fake.downloads == 0
    assert list(tmp_path.iterdir()) == []


def test_format_that_cannot_be_read_is_left_out(fake, tmp_path, monkeypatch):
    def probe(_):
        raise ReelsError("ffprobe could not read the video.")

    monkeypatch.setattr(engine.media, "probe", probe)
    fake.formats = [HD, AV1]
    assert run(REEL, tmp_path, dry_run=True).selection.video["format_id"] == "av1"


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("1000 bytes read, 5 more expected", r"^The connection to Facebook failed\. Check"),
        ("HTTP Error 503: Service Unavailable", r"^Got error: HTTP Error 503: Service Unavail"),
    ],
)
def test_download_that_keeps_breaking_is_explained(fake, tmp_path, raw, shown):
    """yt-dlp keeps no cause here, only this text."""
    fake.error = f"ERROR: \r[download] Got error: {raw}. Giving up after 3 retries"
    with pytest.raises(ReelsError, match=shown):
        run(REEL, tmp_path)


@pytest.fixture
def serve(monkeypatch):
    """Run yt-dlp's real downloader against a local server instead of a site."""
    running = []

    def start(handler, path, **details):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        running.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        link = f"http://127.0.0.1:{server.server_port}/{path}"
        video = {**VIDEO, "acodec": "mp4a.40.2", "ext": "mp4", "url": link, **details}
        info = {"id": REEL.id, "title": "x", "extractor": "x", "formats": [video]}

        class LocalYoutubeDL(YoutubeDL):
            def extract_info(self, url, download):
                return self.process_ie_result({**info, "duration": 2.0}, download=download)

        monkeypatch.setattr(engine, "YoutubeDL", LocalYoutubeDL)

    yield start
    for server in running:
        server.shutdown()
        server.server_close()


@pytest.fixture
def unreliable(monkeypatch, serve, tmp_path):
    """A server that hangs up halfway through what is left of the file."""
    make_media(tmp_path / "source.mp4")
    content = (tmp_path / "source.mp4").read_bytes()

    class Record:
        hang_ups = 1
        starts = ()
        waits = ()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            start = int(self.headers.get("Range", "bytes=0-")[6:].split("-")[0])
            Record.starts += (start,)
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(content) - start))
            self.send_header("Content-Range", f"bytes {start}-{len(content) - 1}/{len(content)}")
            self.end_headers()
            stop = len(content)
            if len(Record.starts) <= Record.hang_ups:
                stop = (start + stop) // 2
            self.wfile.write(content[start:stop])

        def log_message(self, *_):
            pass

    real_sleep = time.sleep

    def record_wait(seconds):
        if seconds < 1:  # Python's own short waits, such as for ffmpeg to finish
            real_sleep(seconds)
        else:
            Record.waits += (seconds,)

    monkeypatch.setattr("time.sleep", record_wait)
    serve(Handler, "video.mp4", protocol="http")
    return Record


@needs_ffmpeg
def test_broken_download_resumes_where_it_stopped(unreliable, tmp_path):
    notices = []
    assert run(REEL, tmp_path / "out", notify=notices.append).status is Status.SAVED
    first, second = unreliable.starts
    assert first == 0
    assert second > 0
    assert unreliable.waits == (1,)
    assert notices == ["The download was interrupted. Trying again (1/3)..."]


@needs_ffmpeg
def test_download_that_never_recovers_fails_and_leaves_nothing(unreliable, tmp_path):
    unreliable.hang_ups = 100
    with pytest.raises(ReelsError, match="The connection to Facebook failed"):
        run(REEL, tmp_path / "out")
    assert len(unreliable.starts) == 4
    assert unreliable.waits == (1, 2, 4)
    assert list((tmp_path / "out").iterdir()) == []


@needs_ffmpeg
@pytest.mark.parametrize("complete", [True, False])
def test_segmented_video_with_a_missing_piece_is_never_saved(serve, tmp_path, complete):
    site = tmp_path / "site"
    site.mkdir()
    make_media(site / "source.mp4")
    command = ["ffmpeg", "-v", "error", "-i", str(site / "source.mp4"), "-g", "5"]
    command += ["-hls_time", "0.5", "-hls_list_size", "0", str(site / "video.m3u8")]
    subprocess.run(command, check=True)
    if not complete:
        (site / "video1.ts").unlink()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(site))

        def log_message(self, *_):
            pass

    serve(Handler, "video.m3u8", protocol="m3u8_native")
    if complete:
        assert run(REEL, tmp_path / "out").status is Status.SAVED
    else:
        with pytest.raises(ReelsError, match="HTTP Error 404"):
            run(REEL, tmp_path / "out")
        assert list((tmp_path / "out").iterdir()) == []


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("ERROR: [youtube] AAAAAAAAAAA: This video is unavailable", "This video is unavailable"),
        (
            "ERROR: [facebook] 1388064706077874: This video is age-restricted and requires "
            "authentication. Use --cookies-from-browser or --cookies for the authentication. See x",
            "This video is age-restricted and requires authentication.",
        ),
        (
            "ERROR: [facebook] 999: No video found. Check if this post is accessible in your "
            "browser without being logged-in. If it is not, then use --cookies-from-browser or "
            "--cookies for the authentication. Otherwise, if the post is accessible, report",
            "No video found. Check if this post is accessible in your browser without being "
            "logged-in.",
        ),
    ],
)
def test_messages_are_cleaned(fake, tmp_path, raw, shown):
    fake.error = raw
    with pytest.raises(ReelsError) as caught:
        run(REEL, tmp_path)
    assert str(caught.value) == shown


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        (
            "https://manifest.googlevideo.com/api/ip/203.0.113.9/sig/SECRET/index.m3u8",
            "https://manifest.googlevideo.com/[hidden]",
        ),
        ("https://manifest.youtube.com/sig/SECRET", "https://manifest.youtube.com/[hidden]"),
        ("https://www.facebook.com/watch/?v=1", "https://www.facebook.com/watch/?[hidden]"),
        ("see https://github.com/yt-dlp/yt-dlp now", "see https://github.com/yt-dlp/yt-dlp now"),
        ("https://[broken/sig/SECRET", "[hidden link]"),
    ],
)
def test_redact(text, shown):
    assert engine.redact(text) == shown


def test_plugins_are_never_loaded(tmp_path):
    """yt-dlp would otherwise run Python files found next to the user."""
    package = tmp_path / "yt_dlp_plugins" / "extractor"
    package.mkdir(parents=True)
    (package / "planted.py").write_text("open('ran', 'w').close()")
    code = "from reels_downloader.engine import YoutubeDL; YoutubeDL({'quiet': True})"
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, check=True)
    assert not (tmp_path / "ran").exists()


def test_signed_links_never_reach_the_log(fake, tmp_path):
    lines = []
    fake.warnings = ["retrying https://x.fbcdn.net/v.mp4?oh=SECRET&oe=1 now"]
    fake.error = "ERROR: failed https://x.googlevideo.com/videoplayback?sig=SECRET"
    with pytest.raises(ReelsError) as caught:
        run(REEL, tmp_path, log=lines.append)
    assert lines == ["warning: retrying https://x.fbcdn.net/[hidden] now"]
    assert "SECRET" not in str(caught.value)
