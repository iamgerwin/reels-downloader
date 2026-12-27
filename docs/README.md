# Project docs

This folder is the source of truth for plans and decisions. Update the relevant file in the same commit as any change that affects it.

| File | What it covers |
| --- | --- |
| [requirements.md](requirements.md) | Scope, command-line options, supported links, output rules |
| [prerequisites.md](prerequisites.md) | What to install, whether a login is needed, legal and account risk |
| [research.md](research.md) | Test results behind the design, including the Playwright evaluation |
| [architecture.md](architecture.md) | Download flow, quality selection, retries, code layout |
| [decisions.md](decisions.md) | Decision log and open questions |
| [implementation-plan.md](implementation-plan.md) | Build phases, acceptance checks, risks |

## Summary

- **Login:** not needed for public videos. Both sample links downloaded at 480p, 720p and 1080p settings without an account.
- **Engine:** Python app using `yt-dlp` as a library, with `ffmpeg` to merge video and audio.
- **Playwright:** not used for downloading. On YouTube the browser only receives a proprietary stream, not an MP4.
- **Main risk:** YouTube changes often and sometimes rejects requests with HTTP 403. The app needs retries and an easy way to update `yt-dlp`.

Research date: 2026-12-28.
