"""Checks on how ffprobe is called, using real files and a local HTTPS server."""

import http.server
import shutil
import socket
import ssl
import subprocess
import threading

import pytest

from reels_downloader import media
from reels_downloader.models import ReelsError

INVALID, NOT_BUILT_IN = -1094995529, -1330794744  # ffprobe's error codes

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "video.mp4"
    source = ["-f", "lavfi", "-i", "testsrc=size=72x128:rate=10:duration=1"]
    subprocess.run(["ffmpeg", "-v", "error", *source, str(path)], check=True)
    return path


@pytest.fixture
def server(tmp_path, video):
    """Serve the test folder over HTTPS with a certificate nobody trusts by default."""
    if not shutil.which("openssl"):
        pytest.skip("openssl is not installed")
    key, certificate = tmp_path / "key.pem", tmp_path / "certificate.pem"
    command = ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1"]
    command += ["-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"]
    command += ["-keyout", str(key), "-out", str(certificate)]
    subprocess.run(command, check=True, capture_output=True)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(tmp_path))

        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path not in ("/broken.mp4", "/silent.mp4"):
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Length", str(video.stat().st_size))
            self.end_headers()
            if self.path == "/broken.mp4":
                self.wfile.write(video.read_bytes()[:20])
            else:
                stopped.wait(20)

    stopped = threading.Event()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as running:
        running.socket = context.wrap_socket(running.socket, server_side=True)
        threading.Thread(target=running.serve_forever, daemon=True).start()
        yield f"https://localhost:{running.server_port}/video.mp4", certificate
        stopped.set()
        running.shutdown()


def test_reads_a_local_file(video):
    info = media.probe(video)
    assert (info.width, info.height, info.video_codec) == (72, 128, "h264")
    assert not info.has_audio


def test_untrusted_certificate_is_refused(server):
    with pytest.raises(media.ConnectionLost) as caught:
        media.probe(server[0])
    assert caught.value.untrusted


def test_trusted_certificate_is_accepted(server, monkeypatch):
    url, certificate = server
    monkeypatch.setattr(media.certifi, "where", lambda: str(certificate))
    assert media.probe(url).width == 72


@pytest.mark.parametrize(
    ("name", "lost"),
    [("broken.mp4", True), ("silent.mp4", True), ("missing.mp4", False), ("text.mp4", False)],
)
def test_lost_connection_is_told_apart_from_a_bad_file(server, tmp_path, monkeypatch, name, lost):
    url, certificate = server
    (tmp_path / "text.mp4").write_text("<html>not a video</html>" * 50)
    monkeypatch.setattr(media.certifi, "where", lambda: str(certificate))
    monkeypatch.setattr(media, "_PROBE_TIMEOUT", 2)
    with pytest.raises(ReelsError) as caught:
        media.probe(url.replace("video.mp4", name))
    assert isinstance(caught.value, media.ConnectionLost) is lost
    assert not getattr(caught.value, "untrusted", False)


@pytest.mark.parametrize("reads_first", [True, False])
def test_proxy_that_hangs_up_is_a_lost_connection(monkeypatch, reads_first):
    """Reading the request first gives "End of file", and not reading it a reset connection."""

    def hang_up():
        connection = proxy.accept()[0]
        if reads_first:
            connection.recv(4096)
        connection.close()

    with socket.create_server(("127.0.0.1", 0)) as proxy:
        threading.Thread(target=hang_up, daemon=True).start()
        monkeypatch.setenv("HTTPS_PROXY", f"http://127.0.0.1:{proxy.getsockname()[1]}")
        with pytest.raises(media.ConnectionLost):
            media.probe("https://x.fbcdn.net/v.mp4")


@pytest.mark.parametrize(
    ("code", "message", "expected"),
    [
        (-5, "[tls @ 0x1] error:0A000086:SSL routines::certificate verify failed", (True, True)),
        (INVALID, "[tls @ 0x1] error:0A000126:SSL routines::unexpected eof", (True, False)),
        (-5, "[tcp @ 0x1] Failed\nhttps://x/certificate.mp4: Input/output error", (True, False)),
        (INVALID, "[mov,mp4 @ 0x1] no moov\nhttps://x/v.mp4: Invalid data", (False, False)),
        (NOT_BUILT_IN, "https://x/v.mp4: Protocol not found", (False, False)),
    ],
)
def test_other_builds_of_ffprobe(monkeypatch, code, message, expected):
    """Some use OpenSSL, which words its messages differently, or have no HTTPS at all."""
    output = f'{{"error": {{"code": {code}, "string": "x"}}}}'
    done = subprocess.CompletedProcess([], 1, stdout=output, stderr=message)
    monkeypatch.setattr(media.subprocess, "run", lambda *_, **__: done)
    with pytest.raises(ReelsError) as caught:
        media.probe("https://x.fbcdn.net/v.mp4")
    lost = isinstance(caught.value, media.ConnectionLost)
    assert (lost, getattr(caught.value, "untrusted", False)) == expected


def test_disk_error_is_not_a_connection_problem(tmp_path, monkeypatch):
    output = '{"error": {"code": -5, "string": "Input/output error"}}'
    done = subprocess.CompletedProcess([], 1, stdout=output, stderr="")
    monkeypatch.setattr(media.subprocess, "run", lambda *_, **__: done)
    with pytest.raises(ReelsError) as caught:
        media.probe(tmp_path / "video.mp4")
    assert not isinstance(caught.value, media.ConnectionLost)


def test_remote_check_uses_the_proxy_without_exposing_it(monkeypatch):
    seen = {}

    def run(command, env, **_):
        seen.update(command=command, env=env)
        raise OSError

    monkeypatch.setattr(media.subprocess, "run", run)
    monkeypatch.setenv("HTTPS_PROXY", "http://user:SECRET@proxy:1")
    with pytest.raises(ReelsError):
        media.probe("https://x.fbcdn.net/v.mp4")
    assert seen["env"]["http_proxy"] == "http://user:SECRET@proxy:1"
    assert "SECRET" not in " ".join(seen["command"])


def test_plain_http_is_refused():
    with pytest.raises(ReelsError):
        media.probe("http://127.0.0.1:9/video.mp4")


@pytest.mark.parametrize(
    "text",
    [
        "ffconcat version 1.0\nfile other.ts\n",
        "#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nother.ts\n#EXT-X-ENDLIST\n",
    ],
)
def test_playlist_posing_as_a_video_is_refused(tmp_path, video, text):
    subprocess.run(["ffmpeg", "-v", "error", "-i", video, str(tmp_path / "other.ts")], check=True)
    fake = tmp_path / "fake.mp4"
    fake.write_text(text)
    with pytest.raises(ReelsError):
        media.probe(fake)


def test_error_does_not_repeat_the_link():
    with pytest.raises(ReelsError) as caught:
        media.probe("https://127.0.0.1:9/video.mp4?sig=SECRET")
    assert "SECRET" not in f"{caught.value} {caught.value.__cause__}"


@pytest.mark.parametrize(
    ("output", "version"),
    [
        ("ffmpeg version 8.0.1-3ubuntu2 Copyright", "8.0.1-3ubuntu2"),
        (
            "ffmpeg version N-130957-gd1fe912794 Copyright\nbuilt with gcc 15.2.0",
            "N-130957-gd1fe912794",
        ),
        ("v26.15.1", "26.15.1"),
        ("deno 2.9.8 (stable)", "2.9.8"),
    ],
)
def test_tool_version(monkeypatch, output, version):
    monkeypatch.setattr(media.shutil, "which", lambda name: name)
    done = subprocess.CompletedProcess([], 0, stdout=output)
    monkeypatch.setattr(media.subprocess, "run", lambda *_, **__: done)
    assert media.tool_version("tool") == version
