"""Download Facebook Reels and YouTube Shorts as MP4 files."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("reels-downloader")
except PackageNotFoundError:  # running from a source tree that is not installed
    __version__ = "0.0.0"
