"""Download YouTube videos, YouTube Shorts and Facebook Reels as MP4 files."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("reels-downloader")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0"
