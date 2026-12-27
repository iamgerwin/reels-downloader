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


def test_share_link_redirect_loop_ends():
    fetch, seen = follow({SHARE: SHARE})
    with pytest.raises(ReelsError, match="does not lead to"):
        links.resolve_link(SHARE, fetch)
    assert len(seen) == 5


def test_share_link_network_error_is_readable():
    def fetch(url):
        raise TimeoutError("timed out")

    with pytest.raises(ReelsError, match="Could not open the share link"):
        links.resolve_link(SHARE, fetch)
