# Requirements

## Goal

Pass one or more Facebook Reel, YouTube Shorts or regular YouTube video links to a command and get one playable MP4 per link in a local folder.

## Command

```text
reels-dl [OPTIONS] URL [URL ...]
```

| Option | Default | Purpose |
| --- | --- | --- |
| `-q`, `--quality {480,720,1080}` | `720` | Target quality |
| `-o`, `--output DIR` | `./downloads` | Destination folder, created if missing |
| `-i`, `--input FILE` (Phase 2) | none | Read links from a file, one per line; `-` reads standard input |
| `--cookies-from-browser NAME` (Phase 2) | off | Use an existing browser login for restricted videos |
| `--cookies FILE` (Phase 2) | off | Use an exported cookie file instead |
| `--jobs N` (Phase 2) | `1` per platform | Parallel downloads per platform |
| `--overwrite` | off | Replace existing files instead of skipping them |
| `--dry-run` | off | Show what would be downloaded, with the expected size if the site gives it |
| `--json` (Phase 2) | off | Print machine-readable results |
| `--doctor` | off | Check ffmpeg, the JavaScript runtime and the `yt-dlp` version, and say how to update an old one |
| `-v`, `--verbose` | off | Show detailed logs |
| `--version` | | Show the version |

Exit codes: `0` every link succeeded or was skipped, `1` at least one failed (including unsupported links), `2` invalid usage or missing prerequisite, `130` stopped with Ctrl-C, `143` asked to stop by the system.

## Supported links

| Form | Status |
| --- | --- |
| `youtube.com/watch?v=ID` | Tested |
| `m.youtube.com/watch?v=ID`, `music.youtube.com/watch?v=ID` | Tested |
| `youtube.com/live/ID` | Tested, for streams that have ended |
| `youtube.com/shorts/ID` | Tested |
| `m.youtube.com/shorts/ID?feature=share` | Tested |
| `youtu.be/ID` | Tested |
| `facebook.com/reel/ID` | Tested |
| `m.facebook.com/reel/ID/?s=...` | Tested |
| `facebook.com/watch/?v=ID` | Tested |
| `facebook.com/share/v/CODE` | Tested |
| `facebook.com/share/r/CODE` | Tested: redirects to the full link |
| `fb.watch/CODE` | Best effort: both links tried led to a login page |

Share links are [resolved to the full link](architecture.md#share-links) first. Any other site is rejected.

A YouTube link can also name a playlist. Only the video is downloaded, and a link that names nothing but a playlist is rejected.

## Output rules

1. **MP4 with video and, if the source has it, audio.** H.264 video and AAC audio are preferred because they play almost everywhere. Some Reels are silent; those are saved with a note.
2. **Quality means the short side.** Reels and Shorts are portrait, so 720p is 720x1280, and regular videos are landscape, so it is 1280x720. Square videos work the same way. For wide films on YouTube, it is the size YouTube itself calls 720p. See [quality selection](architecture.md#quality-selection).
3. **No upscaling.** If the requested quality does not exist, the closest suitable one is saved and the app reports the actual size. This is common on Facebook, where available sizes vary by Reel.
4. **Original audio language.** YouTube videos can carry many auto-dubbed tracks. A dubbed track must never be saved silently.
5. **Predictable names:** `{platform}_{id}_{quality}p.mp4`, for example `youtube_5DKndqOJ0c4_720p.mp4`. The quality in the name is the actual one.
6. **Safe to rerun.** Duplicate links are downloaded once, even when one is a share link, and finished files are skipped. An empty file does not count as finished. If the requested quality is already saved, the site is not contacted.
7. **Independent links.** One failure does not stop the rest. A summary lists each result.
8. **One link, one video.** A playlist named in the link is ignored.
9. **Never fill the disk.** If the expected size is known and cannot fit, the download is refused before it starts.

## Out of scope for v1

- Whole channels, profiles, pages or playlists
- Live streams that have not finished
- Other sites
- Editing, captions or watermark removal
- A graphical or hosted version
- Bypassing DRM or access controls
