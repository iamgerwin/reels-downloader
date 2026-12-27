# Requirements

## Goal

Pass one or more Facebook Reel or YouTube Shorts links to a command and get one playable MP4 per link in a local folder.

## Command

```text
reels-dl [OPTIONS] URL [URL ...]
```

| Option | Default | Purpose |
| --- | --- | --- |
| `-q`, `--quality {480,720,1080}` | `720` | Target quality |
| `-o`, `--output DIR` | `./downloads` | Destination folder, created if missing |
| `-i`, `--input FILE` | none | Read links from a file, one per line; `-` reads standard input |
| `--cookies-from-browser NAME` | off | Use an existing browser login for restricted videos |
| `--cookies FILE` | off | Use an exported cookie file instead |
| `--jobs N` | `1` per platform | Parallel downloads per platform |
| `--overwrite` | off | Replace existing files instead of skipping them |
| `--dry-run` | off | Show what would be downloaded |
| `--json` | off | Print machine-readable results |
| `--doctor` | off | Check ffmpeg, the JavaScript runtime and the `yt-dlp` version |
| `-v`, `--verbose` | off | Show detailed logs |

Exit codes: `0` every link succeeded, `1` at least one failed, `2` invalid usage or missing prerequisite.

## Supported links

| Form | Status |
| --- | --- |
| `youtube.com/shorts/ID` | Tested |
| `m.youtube.com/shorts/ID?feature=share` | Tested |
| `youtu.be/ID` | Tested |
| `facebook.com/reel/ID` | Tested |
| `m.facebook.com/reel/ID/?s=...` | Tested |
| `facebook.com/watch/?v=ID` | Tested |
| `facebook.com/share/r/CODE` | Needs testing with a real link |
| `fb.watch/CODE` | Needs testing with a real link |

The last two matter because they are share-link formats. If `yt-dlp` does not accept them, the app will follow the redirect to the full link first. Any other site is rejected.

## Output rules

1. **MP4 containing both video and audio.** H.264 video and AAC audio are preferred because they play almost everywhere.
2. **Quality means the short side.** These videos are portrait, so 720p is 720x1280. See [quality selection](architecture.md#quality-selection).
3. **No upscaling.** If the requested quality does not exist, the closest suitable one is saved and the app reports the actual size.
4. **Original audio language.** Shorts can carry many auto-dubbed tracks. A dubbed track must never be saved silently.
5. **Predictable names:** `{platform}_{id}_{quality}p.mp4`, for example `youtube_5DKndqOJ0c4_720p.mp4`. The quality in the name is the actual one.
6. **Safe to rerun.** Duplicate links are downloaded once and finished files are skipped.
7. **Independent links.** One failure does not stop the rest. A summary lists each result.

## Out of scope for v1

- Whole channels, profiles, pages or playlists
- Other sites
- Editing, captions or watermark removal
- A graphical or hosted version
- Bypassing DRM or access controls
