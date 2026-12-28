"""Keeps the docs in step with the app, so a release cannot go out with an old README."""

import re
import tomllib
from pathlib import Path

import pytest

from reels_downloader import cli
from reels_downloader.models import UPDATE_COMMAND

ROOT = Path(__file__).parent.parent
OPTIONS = {
    name
    for action in cli._parser()._actions
    for name in action.option_strings
    if name.startswith("--") and name != "--help"
}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_version_is_the_same_everywhere():
    version = tomllib.loads(read("pyproject.toml"))["project"]["version"]
    assert set(re.findall(r"@v(\d+(?:\.\d+)+)", read("README.md"))) == {version}
    assert f"\n## [{version}] - " in read("CHANGELOG.md")


def test_readme_gives_the_same_commands_as_the_app():
    install = UPDATE_COMMAND.replace(" --upgrade", "")
    assert install != UPDATE_COMMAND  # without --upgrade, an old yt-dlp can stay
    assert {install, UPDATE_COMMAND} <= set(read("README.md").splitlines())


@pytest.mark.parametrize("name", ["README.md", "docs/requirements.md"])
def test_every_option_is_documented(name):
    assert set(re.findall(r"`(--[a-z-]+)", read(name))) >= OPTIONS


def test_readme_has_no_options_that_do_not_exist():
    assert set(re.findall(r"`(--[a-z-]+)", read("README.md"))) <= OPTIONS
