import pytest

from reels_downloader.models import ReelsError
from reels_downloader.proxy import https_proxy

URL = "https://www.facebook.com/x"


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ({}, None),
        ({"HTTPS_PROXY": "http://proxy:1"}, "http://proxy:1"),
        ({"HTTPS_PROXY": "proxy:1"}, "http://proxy:1"),
        ({"http_proxy": "http://proxy:2"}, "http://proxy:2"),
        ({"ALL_PROXY": "http://proxy:3"}, "http://proxy:3"),
        ({"HTTPS_PROXY": "__noproxy__", "http_proxy": "http://proxy:2"}, None),
        ({"HTTPS_PROXY": "http://proxy:1", "NO_PROXY": "facebook.com"}, None),
    ],
)
def test_matches_what_ytdlp_uses(monkeypatch, settings, expected):
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    assert https_proxy(URL) == expected


@pytest.mark.parametrize("proxy", ["socks5://proxy:1", "socks5h://proxy:1", "https://proxy:1"])
def test_other_proxy_types_never_fall_back_to_a_direct_connection(monkeypatch, proxy):
    monkeypatch.setenv("ALL_PROXY", proxy)
    with pytest.raises(ReelsError, match="type of proxy"):
        https_proxy(URL)
