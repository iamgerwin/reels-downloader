import io
from http.client import InvalidURL, RemoteDisconnected
from ssl import SSLCertVerificationError
from urllib.error import HTTPError, URLError

import pytest

from reels_downloader import links
from reels_downloader.models import Platform, ReelsError, ShareLink, VideoLink

SHORT = VideoLink(Platform.YOUTUBE, "5DKndqOJ0c4")
REEL = VideoLink(Platform.FACEBOOK, "1006644072202382")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://www.youtube.com/shorts/5DKndqOJ0c4", SHORT),
        ("https://m.youtube.com/shorts/5DKndqOJ0c4?feature=share", SHORT),
        ("https://youtu.be/5DKndqOJ0c4?si=abc", SHORT),
        ("youtube.com/shorts/5DKndqOJ0c4/", SHORT),
        ("https://www.youtube.com/watch?v=5DKndqOJ0c4", SHORT),
        ("https://m.youtube.com/watch?v=5DKndqOJ0c4&pp=abc&t=42s", SHORT),
        ("https://music.youtube.com/watch?v=5DKndqOJ0c4&si=abc", SHORT),
        ("https://www.youtube.com/watch?list=PL123&index=2&v=5DKndqOJ0c4", SHORT),
        ("https://www.youtube.com/live/5DKndqOJ0c4?si=abc", SHORT),
        ("https://youtu.be/5DKndqOJ0c4?list=PL123", SHORT),
        ("https://www.facebook.com/reel/1006644072202382", REEL),
        ("https://m.facebook.com/reel/1006644072202382/?s=single_unit", REEL),
        ("https://www.facebook.com/watch/?v=1006644072202382", REEL),
        ("  https://www.facebook.com/watch?v=1006644072202382  ", REEL),
        (
            "https://www.facebook.com/share/r/AbC123xyz/?mibextid=x",
            ShareLink("https://www.facebook.com/share/r/AbC123xyz/"),
        ),
        (
            "https://www.facebook.com/share/v/AbC123xyz",
            ShareLink("https://www.facebook.com/share/v/AbC123xyz/"),
        ),
        ("https://fb.watch/AbC_12-x/", ShareLink("https://fb.watch/AbC_12-x/")),
    ],
)
def test_accepts_documented_forms(text, expected):
    assert links.parse_link(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not a link",
        "https://vimeo.com/76979871",
        "https://www.youtube.com/@NASA/shorts",
        "https://www.youtube.com/shorts/tooshort",
        "https://www.youtube.com/playlist?list=PL123",
        "https://www.youtube.com/watch?list=PL123",
        "https://www.youtube.com/watch?v=tooshort",
        "https://www.youtube.com/watch?v=5DKndqOJ0c4/../x",
        "https://www.youtube.com/watch/5DKndqOJ0c4",
        "https://www.youtube.com/live/",
        "https://www.youtube.com/@NASA/live",
        "https://www.youtube.com.evil.example/watch?v=5DKndqOJ0c4",
        "https://www.facebook.com/somepage",
        "https://www.facebook.com/reel/../../etc/passwd",
        "https://www.facebook.com/watch/?v=abc",
        "https://www.facebook.com.evil.example/reel/1006644072202382",
        "https://evilfacebook.com/reel/1006644072202382",
        "https://facebook.com@evil.example/reel/1006644072202382",
        "file:///etc/passwd",
        "ftp://youtube.com/shorts/5DKndqOJ0c4",
        "https://[broken/reel/1006644072202382",
    ],
)
def test_rejects_everything_else(text):
    with pytest.raises(ReelsError, match="Unsupported link"):
        links.parse_link(text)


def test_clean_url_has_no_tracking():
    link = links.parse_link("https://m.facebook.com/reel/1006644072202382/?mibextid=abc")
    assert link.url == "https://www.facebook.com/reel/1006644072202382"


def test_every_form_of_a_youtube_link_is_the_same_video():
    forms = ("shorts/5DKndqOJ0c4", "live/5DKndqOJ0c4", "watch?v=5DKndqOJ0c4&list=PL123")
    found = {links.parse_link(f"https://www.youtube.com/{form}") for form in forms}
    assert found == {SHORT}
    assert "PL123" not in SHORT.url


def follow(hops):
    seen = []

    def fetch(url):
        seen.append(url)
        return hops.get(url)

    return fetch, seen


SHARE = "https://www.facebook.com/share/v/AbC123xyz/"


def test_share_link_resolves_to_the_same_video_as_a_reel_link():
    fetch, _ = follow({SHARE: "https://www.facebook.com/reel/1006644072202382?rdid=x&share_url=y"})
    assert links.resolve_link(SHARE, fetch) == REEL


def test_share_link_follows_intermediate_and_relative_redirects():
    fetch, seen = follow({SHARE: "/some/page", "https://www.facebook.com/some/page": REEL.url})
    assert links.resolve_link(SHARE, fetch) == REEL
    assert len(seen) == 2


def test_share_link_to_login_page_is_explained():
    fetch, _ = follow({"https://fb.watch/AbC123/": "https://www.fb.watch/login/?next=x"})
    with pytest.raises(ReelsError, match="login page"):
        links.resolve_link("https://fb.watch/AbC123/", fetch)


@pytest.mark.parametrize(
    "location", ["https://evil.example/", "http://www.facebook.com/x", "http://127.0.0.1/"]
)
def test_share_link_never_leaves_facebook(location):
    fetch, seen = follow({SHARE: location})
    with pytest.raises(ReelsError, match="does not lead to"):
        links.resolve_link(SHARE, fetch)
    assert seen == [SHARE]


@pytest.mark.parametrize("location", ["https://[broken/", "https://www.facebook.com:x/a"])
def test_share_link_with_malformed_redirect_is_handled(location):
    fetch, _ = follow({SHARE: location})
    with pytest.raises(ReelsError, match="does not lead to"):
        links.resolve_link(SHARE, fetch)


class Opener:
    """Stands in for urllib and records the request."""

    def __init__(self, status, location):
        self.status, self.location = status, location

    def __call__(self, *handlers):
        self.proxies = handlers[0].proxies
        return self

    def open(self, request, timeout):
        self.request, self.timeout = request, timeout
        headers = {"Location": self.location} if self.location else {}
        if self.status != 200:
            raise HTTPError(request.full_url, self.status, "", headers, io.BytesIO())
        return io.BytesIO()


@pytest.mark.parametrize(
    ("status", "location", "expected"),
    [(302, REEL.url, REEL.url), (200, None, None), (404, REEL.url, None)],
)
def test_fetch_redirect_only_reads_the_header(monkeypatch, status, location, expected):
    opener = Opener(status, location)
    monkeypatch.setattr(links, "build_opener", opener)
    assert links.fetch_redirect(SHARE) == expected
    assert opener.request.get_method() == "HEAD"
    assert opener.request.get_header("User-agent").startswith("reels-dl/")
    assert opener.timeout


def test_fetch_redirect_uses_the_configured_proxy(monkeypatch):
    opener = Opener(302, REEL.url)
    monkeypatch.setattr(links, "build_opener", opener)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8080")
    links.fetch_redirect(SHARE)
    assert opener.proxies == {"https": "http://127.0.0.1:8080"}


def test_share_link_is_not_blamed_for_an_invalid_proxy(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:port")
    with pytest.raises(ReelsError, match="The proxy setting is not a valid address"):
        links.resolve_link(SHARE)


def test_share_link_with_non_ascii_redirect_is_handled():
    def fetch(url):
        return links.fetch_redirect(url) if "caf" in url else "/caf\u00e9/x"

    with pytest.raises(ReelsError, match="does not lead to"):
        links.resolve_link(SHARE, fetch)


def test_share_link_redirect_loop_ends():
    fetch, seen = follow({SHARE: SHARE})
    with pytest.raises(ReelsError, match="does not lead to"):
        links.resolve_link(SHARE, fetch)
    assert len(seen) == 5


@pytest.mark.parametrize(
    ("error", "shown"),
    [
        (TimeoutError("timed out"), "The connection to Facebook failed"),
        (URLError(OSError(-3, "Name resolution")), "The connection to Facebook failed"),
        (RemoteDisconnected("closed"), "The connection to Facebook failed"),
        (URLError(SSLCertVerificationError("self-signed")), "The secure connection to Facebook"),
        (InvalidURL("contains a space"), "does not lead to"),
    ],
)
def test_share_link_network_error_is_readable(error, shown):
    def fetch(url):
        raise error

    with pytest.raises(ReelsError, match=shown) as caught:
        links.resolve_link(SHARE, fetch)
    assert "urlopen" not in str(caught.value)
