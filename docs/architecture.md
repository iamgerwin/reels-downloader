# Architecture

## Flow

```text
links -> validate and deduplicate -> read formats -> select -> download -> merge -> verify -> save
                                          ^                       |
                                          +---- retry on 403 -----+
```

1. **Check prerequisites.** Stop with install instructions if ffmpeg, ffprobe or a supported JavaScript runtime is missing.
2. **Validate links.** Accept only known Facebook and YouTube forms, extract the video ID, and remove duplicates.
3. **Read formats** through `yt-dlp` without downloading.
4. **Select** video and audio using the rules below.
5. **Download** to a temporary name in the output folder.
6. **Merge** into MP4 without re-encoding.
7. **Verify** with `ffprobe`, then rename to the final name. An incomplete file never has a final name.

## Quality selection

For each video format, `short_side = min(width, height)`. If Facebook gives no dimensions, read them with `ffprobe` first.

1. Keep formats where `short_side <= requested x 1.15`.
2. Choose the size closest to the request.
3. If nothing qualifies, use the smallest size available.
4. Within that size, prefer H.264, then direct HTTPS over HLS, then the higher bitrate.
5. For audio, require the original language when languages are labelled, then prefer AAC, then the higher bitrate.

The 15% allowance lets Facebook's 540p satisfy a 480p request.

Expected results for the sample videos:

| Requested | YouTube | Facebook |
| --- | --- | --- |
| 480 | 480x854, H.264 | 540x960, AV1 |
| 720 | 720x1280, H.264 | 720x1280, H.264 (`hd`) |
| 1080 | 1080x1920, H.264 | 1080x1920, AV1 |

Size takes priority over codec. The app reports when a file uses AV1.

## Retries

YouTube 403 errors need a fresh set of links, so each retry starts again from reading formats.

| Attempt | YouTube clients | Wait before |
| --- | --- | --- |
| 1 | `yt-dlp` defaults | none |
| 2 | `default,-visionos` | 5 s |
| 3 | `web_embedded,visionos` | 15 s |

- A result limited to 360p when more was requested counts as a failed attempt. After the last attempt it may be saved with a clear warning, but only if its audio is the original language.
- Facebook retries network errors only. A login or "not available" response fails immediately with a suggestion to check the link while signed out, then use cookies.
- Cookies are never used unless requested on the command line.

These client names will change over time, so they belong in one configuration constant.

## Parallel downloads

One worker per platform by default, so YouTube and Facebook run side by side while each site gets one request at a time. Large YouTube batches add a 5 s delay between videos. Each worker uses its own `YoutubeDL` instance.

## Errors

| Category | Message should say |
| --- | --- |
| Unsupported link | Which link forms are accepted |
| Login or age restriction | How to use `--cookies-from-browser` |
| Removed or private | Check that it opens in a browser |
| Rate limited or 403 | Retries were used; wait, then update |
| Site format changed | Run the update command |
| Missing prerequisite | The exact install command |

## Security

- Restrict `yt-dlp` to its Facebook and YouTube extractors.
- Ignore the user's global `yt-dlp` configuration so behaviour is predictable.
- Build file names from the platform and validated ID, never the video title.
- Never log cookies or signed media links, including in verbose mode.

## Code layout

```text
src/reels_downloader/
  cli.py        options, output, exit codes
  links.py      validation and deduplication
  formats.py    quality and audio selection (no network access)
  engine.py     yt-dlp integration and retries
  media.py      ffmpeg and ffprobe checks
  models.py     shared data types
tests/
  fixtures/     saved format lists with signed links removed
```

`links.py` and `formats.py` hold most of the logic and can be tested without a network.

## Installation and updates

```bash
uv tool install git+https://github.com/iamgerwin/reels-downloader
uv tool upgrade reels-downloader
```

`yt-dlp` gets a minimum version but no maximum, so upgrading the app also picks up extractor fixes. A lock file keeps development and CI repeatable.
