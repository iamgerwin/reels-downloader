"""Finds the proxy yt-dlp would use, so every request takes the same route."""

from __future__ import annotations

from urllib.parse import urlsplit
from urllib.request import getproxies, proxy_bypass

from .models import ReelsError


def https_proxy(url: str) -> str | None:
    """The proxy for an HTTPS link, or None for a direct connection.

    Raises ReelsError for proxy types that only yt-dlp supports, such as SOCKS. Connecting
    directly instead would reveal the address the proxy is meant to hide.
    """
    if proxy_bypass(urlsplit(url).hostname or ""):
        return None
    proxies = getproxies()
    proxy = proxies.get("https") or proxies.get("http") or proxies.get("all")
    if not proxy or proxy == "__noproxy__":  # yt-dlp's way of switching the proxy off
        return None
    if "://" not in proxy:
        proxy = f"http://{proxy}"
    if not proxy.lower().startswith("http://"):
        raise ReelsError(
            "Share links do not work with this type of proxy. Use the full video link instead."
        )
    return proxy
