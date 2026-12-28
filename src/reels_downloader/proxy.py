"""Finds the proxy yt-dlp would use, so every request takes the same route."""

from __future__ import annotations

from urllib.parse import urlsplit
from urllib.request import getproxies, proxy_bypass

from .models import ReelsError


def _is_address(proxy: str) -> bool:
    try:
        parts = urlsplit(proxy)
        _ = parts.port  # raises ValueError unless it is a number in range
    except ValueError:
        return False
    # An unencoded / ? or # cuts the password in two, which leaves an @ after the address.
    # For HTTP proxies the network libraries also cut at a \, which Python does not.
    rest = parts.path + parts.query + parts.fragment
    cut = "@" in rest or ("\\" in proxy and not parts.scheme.startswith("socks"))
    return bool(parts.hostname) and not cut


def _configured_proxy(url: str) -> str | None:
    if proxy_bypass(urlsplit(url).hostname or ""):
        return None
    proxies = getproxies()
    proxy = proxies.get("https") or proxies.get("http") or proxies.get("all")
    if not proxy or proxy == "__noproxy__":  # yt-dlp's way of switching the proxy off
        return None
    if "://" not in proxy:
        proxy = f"http://{proxy.removeprefix('//')}"
    if not _is_address(proxy):
        # Never quote the setting: it can hold a password.
        raise ReelsError(
            "The proxy setting is not a valid address. Check HTTPS_PROXY, HTTP_PROXY and "
            "ALL_PROXY. Special characters in a password must be encoded, such as %2F for /."
        )
    return proxy


def check_proxy(url: str) -> None:
    """Raise ReelsError if the proxy for a link is not a valid address.

    Network libraries would otherwise quote the part they cannot read, which can be the password.
    """
    _configured_proxy(url)


def https_proxy(url: str) -> str | None:
    """The proxy for an HTTPS link, or None for a direct connection.

    Raises ReelsError for proxy types that only yt-dlp supports, such as SOCKS. Connecting
    directly instead would reveal the address the proxy is meant to hide.
    """
    proxy = _configured_proxy(url)
    if proxy and not proxy.lower().startswith("http://"):
        raise ReelsError(
            "Share links do not work with this type of proxy. Use the full video link instead."
        )
    return proxy
