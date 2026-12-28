import pytest

from reels_downloader.models import ReelsError
from reels_downloader.proxy import check_proxy, https_proxy

URL = "https://www.facebook.com/x"


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ({}, None),
        ({"HTTPS_PROXY": "http://proxy:1"}, "http://proxy:1"),
        ({"HTTPS_PROXY": "proxy:1"}, "http://proxy:1"),
        ({"HTTPS_PROXY": "//proxy:1"}, "http://proxy:1"),
        ({"HTTPS_PROXY": "http://me:a%2Fb@proxy:1/"}, "http://me:a%2Fb@proxy:1/"),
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


@pytest.mark.parametrize(
    "proxy",
    [
        "http://me:SECRET@proxy:port",
        "http://me:SECRET@proxy:99999",
        "http://me:SECRET@[proxy:1",
        "http://me:SECRET@",
        "http://me:SECRET/x@proxy:1",
        "http://me:SECRET#x@proxy:1",
        "http://me:SECRET?x@proxy:1",
        "http://me:123/SECRET@proxy:1",
        "http://me:SECRET\\x@proxy:1",
        "me:SECRET/x@proxy:1",
        "socks5://me:SECRET/x@proxy:1",
    ],
)
def test_invalid_setting_is_refused_without_showing_it(monkeypatch, proxy):
    """Network libraries quote what they cannot read, which can be part of the password."""
    monkeypatch.setenv("HTTPS_PROXY", proxy)
    for check in (check_proxy, https_proxy):
        with pytest.raises(ReelsError, match="The proxy setting is not a valid address") as caught:
            check(URL)
        assert "SECRET" not in str(caught.value)
        assert caught.value.__cause__ is None


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"HTTPS_PROXY": "http://me:p@ss@proxy:1"},
        {"HTTPS_PROXY": "http://[::1]:1"},
        {"ALL_PROXY": "socks5://me:pass@proxy"},
        {"ALL_PROXY": "socks5://me:pa\\ss@proxy:1"},
        {"HTTPS_PROXY": "http://proxy:port", "NO_PROXY": "facebook.com"},
    ],
)
def test_settings_that_work_with_ytdlp_are_accepted(monkeypatch, settings):
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    check_proxy(URL)
