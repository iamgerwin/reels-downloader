# Decisions

Status is **Proposed** until approved. Add new entries at the end; when one changes, mark it **Superseded** and link its replacement.

| # | Decision | Reason | Status |
| --- | --- | --- | --- |
| 1 | Use `yt-dlp` as the download engine | Tested on both sites and actively maintained | Proposed |
| 2 | Write the app in Python, managed with `uv` | Direct access to format data for custom selection; already installed | Proposed |
| 3 | Do not use Playwright for downloads | YouTube gives the browser no MP4; a browser adds nothing for Facebook | Proposed |
| 4 | No login by default; browser cookies only on request | Public videos work signed out; accounts risk being banned | Proposed |
| 5 | Require ffmpeg and a JavaScript runtime at startup | Without ffmpeg, quality and language degrade with only a warning | Proposed |
| 6 | Measure quality by the short side, with a 15% allowance | Videos are portrait, and Facebook may have 540p but no 480p | Proposed |
| 7 | Prefer H.264, but never lower the resolution to get it | Best compatibility while respecting the requested quality | Proposed |
| 8 | Require the original audio language | Shorts can contain many dubbed tracks | Proposed |
| 9 | Retry YouTube 403 errors with alternative clients | Failures are intermittent, and `yt-dlp` leaves this to wrappers | Proposed |
| 10 | One worker per platform by default | Reading details dominates the time, and YouTube limits request rates | Proposed |
| 11 | No upper version limit on `yt-dlp` | Site changes need quick updates | Proposed |
| 12 | Keep the repository private at first | Easy to publish later, hard to undo | Proposed |

## Open questions

1. **Facebook 1080p:** is AV1 acceptable? The default is to keep it, since converting to H.264 is slower and loses some quality. An `--h264` option is planned for a later phase.
2. **Command name:** `reels-dl` is proposed. It was unused on PyPI on 2026-12-28.
3. **Default folder:** `./downloads` is proposed; a fixed folder such as `~/Videos/reels` is the alternative.
4. **Publishing:** should the repository become public, and under which license?
