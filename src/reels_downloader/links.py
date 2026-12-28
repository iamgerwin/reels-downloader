"""Link validation, Facebook share links and deduplication."""

from __future__ import annotations

import http.client
import re
import ssl
from collections.abc import Callable
from urllib.error import HTTPError
from urllib.parse import parse_qs, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from . import __version__
from .models import Platform, ReelsError, ShareLink, VideoLink, connection_problem
from .proxy import https_proxy

ACCEPTED_FORMS = (
    "youtube.com/watch?v=ID, youtube.com/shorts/ID, youtube.com/live/ID, youtu.be/ID, "
    "facebook.com/reel/ID, facebook.com/watch/?v=ID, facebook.com/share/r/CODE, "
    "facebook.com/share/v/CODE or fb.watch/CODE"
)

_YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_FACEBOOK_ID = re.compile(r"[0-9]{5,25}")
_SHARE_CODE = re.compile(r"[A-Za-z0-9_-]{4,64}")

# Facebook answers a missing User-Agent with an "unsupported browser" page, and a
# browser-style one with HTTP 400. A plain, honest name gets the redirect.
_USER_AGENT = f"reels-dl/{__version__}"
_MAX_REDIRECTS = 5
_TIMEOUT = 20

Fetch = Callable[[str], str | None]


def _is_host(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f".{domain}")


def _unsupported(text: str) -> ReelsError:
    return ReelsError(f"Unsupported link: {text}\nAccepted forms: {ACCEPTED_FORMS}")


def parse_link(text: str) -> VideoLink | ShareLink:
    """Turn user input into a video or share link, or raise ReelsError."""
    text = text.strip()
    try:
        parts = urlsplit(text if "://" in text else f"https://{text}")
        host = (parts.hostname or "").lower()
    except ValueError:
        raise _unsupported(text) from None
    if parts.scheme not in ("http", "https"):
        raise _unsupported(text)
    path = [piece for piece in parts.path.split("/") if piece]

    if _is_host(host, "youtube.com"):
        video_id = ""
        if path == ["watch"]:  # may also name a playlist, which is ignored (decision 34)
            video_id = parse_qs(parts.query).get("v", [""])[0]
        elif len(path) == 2 and path[0] in ("shorts", "live"):
            video_id = path[1]
        if _YOUTUBE_ID.fullmatch(video_id):
            return VideoLink(Platform.YOUTUBE, video_id)
    elif host == "youtu.be" and len(path) == 1:
        if _YOUTUBE_ID.fullmatch(path[0]):
            return VideoLink(Platform.YOUTUBE, path[0])
    elif _is_host(host, "facebook.com"):
        if len(path) == 2 and path[0] == "reel" and _FACEBOOK_ID.fullmatch(path[1]):
            return VideoLink(Platform.FACEBOOK, path[1])
        if path == ["watch"]:
            video_id = parse_qs(parts.query).get("v", [""])[0]
            if _FACEBOOK_ID.fullmatch(video_id):
                return VideoLink(Platform.FACEBOOK, video_id)
        if (
            len(path) == 3
            and path[0] == "share"
            and path[1] in ("r", "v")
            and _SHARE_CODE.fullmatch(path[2])
        ):
            return ShareLink(f"https://www.facebook.com/share/{path[1]}/{path[2]}/")
    elif _is_host(host, "fb.watch") and len(path) == 1 and _SHARE_CODE.fullmatch(path[0]):
        return ShareLink(f"https://fb.watch/{path[0]}/")
    raise _unsupported(text)


class _NoRedirect(HTTPRedirectHandler):
    """Reports redirects instead of following them, so each step can be checked first."""

    def redirect_request(self, *_: object) -> None:
        return None


def fetch_redirect(url: str) -> str | None:
    """Return where a Facebook link points, or None if it does not redirect."""
    proxy = https_proxy(url)
    opener = build_opener(ProxyHandler({"https": proxy} if proxy else {}), _NoRedirect)
    request = Request(url, method="HEAD", headers={"User-Agent": _USER_AGENT})
    try:
        opener.open(request, timeout=_TIMEOUT).close()
    except HTTPError as error:  # urllib reports an unfollowed redirect as an error
        with error:
            return error.headers.get("Location") if 300 <= error.code < 400 else None
    return None


def resolve_share_link(link: ShareLink, fetch: Fetch = fetch_redirect) -> VideoLink:
    """Follow a share link until it names a video. Only Facebook hosts are contacted."""
    url = link.url
    for _ in range(_MAX_REDIRECTS):
        try:
            location = fetch(url)
            if not location:
                break
            url = urljoin(url, location)
            parts = urlsplit(url)
            host = (parts.hostname or "").lower()
        except http.client.InvalidURL:  # a malformed address in the redirect
            break
        except (OSError, http.client.HTTPException) as error:
            reason = getattr(error, "reason", error)  # urllib wraps the real error
            untrusted = isinstance(reason, ssl.SSLCertVerificationError)
            raise ReelsError(connection_problem(Platform.FACEBOOK, untrusted=untrusted)) from error
        except ValueError:  # another kind of malformed address
            break
        if parts.scheme != "https" or not (
            _is_host(host, "facebook.com") or _is_host(host, "fb.watch")
        ):
            break
        if parts.path.startswith("/login"):
            raise ReelsError(
                "The share link leads to a login page. It may need a login or have expired. "
                "Open it in a browser and copy the full link instead."
            )
        try:
            target = parse_link(url)
        except ReelsError:
            continue  # an intermediate page; keep following
        if isinstance(target, VideoLink):
            return target
    raise ReelsError("The share link does not lead to a supported Facebook video.")


def resolve_link(text: str, fetch: Fetch = fetch_redirect) -> VideoLink:
    link = parse_link(text)
    return resolve_share_link(link, fetch) if isinstance(link, ShareLink) else link
