# Project docs

This folder is the source of truth for plans and decisions. Update the relevant file in the same commit as any change that affects it.

| File | What it covers |
| --- | --- |
| [usage.md](usage.md) | User guide and troubleshooting |
| [requirements.md](requirements.md) | Scope, command-line options, supported links, output rules |
| [prerequisites.md](prerequisites.md) | What to install, whether a login is needed, legal and account risk |
| [research.md](research.md) | Test results behind the design, including the Playwright evaluation |
| [architecture.md](architecture.md) | Download flow, quality selection, retries, code layout |
| [decisions.md](decisions.md) | Decision log |
| [implementation-plan.md](implementation-plan.md) | Build phases, acceptance checks, risks |
| [retrospective.md](retrospective.md) | Lessons from real use, open items, edge cases and assumptions |

## Summary

- **Login:** not needed for public videos. Ten Reels and seven Shorts were downloaded without an account.
- **Engine:** Python app using `yt-dlp` as a library, with `ffmpeg` to merge video and audio.
- **Playwright:** not used for downloading. On YouTube the browser only receives a proprietary stream, not an MP4.
- **Main risk:** YouTube changes often and can block a connection with HTTP 403. The app uses IPv4, retries carefully, and needs an easy way to update `yt-dlp`.
- **Status:** Phase 1, the working downloader, is released, with fixes from its first real use in [0.0.2](../CHANGELOG.md). Phase 2 is next.

Research date: 2026-12-28 (both rounds).

## After a release, review or notable run

Add an entry to [retrospective.md](retrospective.md): what went well, what went wrong and why, what to keep, and what to improve. Then move lasting rules to the decisions and architecture, and scheduled work to the plan.

## Making a release

1. On a branch, set the version in `pyproject.toml` and run `uv lock`.
2. In `CHANGELOG.md`, move the entries under *Unreleased* to the new version, with the date, and update the links at the bottom.
3. Update the version tag shown in the README's install section.
4. Open a pull request, and merge it once CI passes.
5. On `main`, create and push an annotated tag: `git tag -a vX.Y.Z -m "vX.Y.Z"`.
6. Run `uv build`, then create the GitHub release from the tag with the changelog entry and the files in `dist/`.
7. Install the released version on a clean setup and download one video from each site.
