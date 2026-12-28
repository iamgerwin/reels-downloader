# reels-downloader

[![CI](https://github.com/iamgerwin/reels-downloader/actions/workflows/ci.yml/badge.svg)](https://github.com/iamgerwin/reels-downloader/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/iamgerwin/reels-downloader)](https://github.com/iamgerwin/reels-downloader/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Download YouTube videos, YouTube Shorts and Facebook Reels as MP4 files from the command line. Public videos need no login.

```console
$ reels-dl "https://www.youtube.com/watch?v=jNQXAC9IVRw" \
    "https://www.youtube.com/shorts/5DKndqOJ0c4" \
    "https://www.facebook.com/reel/1006644072202382"
[1/3] youtube jNQXAC9IVRw
  saved: downloads/youtube_jNQXAC9IVRw_240p.mp4
  320x240, H.264, 0.7 MB
  note: 720p is not available, so this is 240p
[2/3] youtube 5DKndqOJ0c4
  saved: downloads/youtube_5DKndqOJ0c4_720p.mp4
  720x1280, H.264, audio en-US, 10.6 MB
[3/3] facebook 1006644072202382
  saved: downloads/facebook_1006644072202382_720p.mp4
  720x1280, H.264, 42.4 MB

3 saved
```

- **YouTube videos and Shorts, and Facebook Reels**, several links at once
- **480p, 720p or 1080p**, with 720p as the default, or the closest suitable size if that does not exist
- **H.264 if it exists in that size**, because it plays almost everywhere
- **Original audio**, not an automatic dub
- **One link, one video**, even if a YouTube link also names a playlist
- **Checked files:** size, audio and duration are verified before a file is saved
- **Safe to repeat:** videos already saved at the quality you ask for are skipped, even offline
- **Handles short breaks:** an interrupted download continues where it stopped
- **Clear messages:** the app says whether your connection, the site or the disk is the problem

> This is an early release. See the [limitations](docs/usage.md#limitations) and the [plan](docs/implementation-plan.md) for what comes next.

## Install

You need:

- [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs the app and a suitable Python
- ffmpeg
- [Node.js](https://nodejs.org) 22+ or [Deno](https://deno.com) 2.3+, which YouTube downloads rely on

On Ubuntu or Debian:

```bash
sudo apt install ffmpeg
uv tool install git+https://github.com/iamgerwin/reels-downloader
reels-dl --doctor
```

The last command checks that everything is ready. The app has only been tested on Linux. On macOS, `brew install ffmpeg` provides ffmpeg.

To stay on this exact version, add its tag: `git+https://github.com/iamgerwin/reels-downloader@v0.1.1`. To move to a newer one later, see [Update](#update).

## Use

```bash
reels-dl "URL"                              # save to ./downloads at 720p
reels-dl "URL" "URL" "URL"                  # several links
reels-dl -q 1080 -o ~/Videos/reels "URL"    # choose the quality and folder
reels-dl --dry-run "URL"                    # preview, with the expected size if known
```

Keep links in quotes, because some contain characters your shell treats specially.

| Site | Links that work |
| --- | --- |
| YouTube | `youtube.com/watch?v=ID`, `youtu.be/ID`, `youtube.com/shorts/ID`, and `youtube.com/live/ID` for streams that have ended |
| Facebook | `facebook.com/reel/ID`, `facebook.com/watch/?v=ID`, and share links such as `facebook.com/share/r/CODE` |

Files are named after the site, the video ID and the quality that was saved, such as `youtube_5DKndqOJ0c4_720p.mp4`.

Long YouTube videos can take several gigabytes, so preview them first. If the site gives the size, a download that cannot fit on the disk is refused before it starts.

| Option | Default | Purpose |
| --- | --- | --- |
| `-q`, `--quality` | `720` | `480`, `720` or `1080` |
| `-o`, `--output` | `./downloads` | Destination folder |
| `--overwrite` | off | Replace files that already exist instead of skipping them |
| `--dry-run` | off | Show what would be saved, and the expected size if known |
| `--doctor` | off | Check what the app needs to run, and whether `yt-dlp` is old |
| `-v`, `--verbose` | off | Show detailed logs |
| `--version` | | Show the version |

The [user guide](docs/usage.md) covers how quality is chosen, use in scripts, proxies, limitations and troubleshooting.

## Update

YouTube and Facebook change often. If downloads start failing, update first:

```bash
uv tool install --upgrade git+https://github.com/iamgerwin/reels-downloader
```

This gives you the newest version of the app and of [yt-dlp](https://github.com/yt-dlp/yt-dlp), even if you installed a version by its tag. `uv tool upgrade` would leave a tagged version as it is.

## Develop

```bash
git clone https://github.com/iamgerwin/reels-downloader
cd reels-downloader
uv sync
uv run pytest
uv run ruff check
```

The tests need no network. Design, decisions and plans are in [`docs/`](docs/README.md), and changes are listed in the [changelog](CHANGELOG.md).

## Responsible use

Only download videos you own, have permission to save, or are otherwise legally allowed to copy. YouTube's and Facebook's terms restrict automated downloads: see [legal and account risk](docs/prerequisites.md#legal-and-account-risk).

This project is not affiliated with YouTube, Google, Facebook or Meta. It relies on [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [FFmpeg](https://ffmpeg.org).

## License

[MIT](LICENSE). The license covers this project's code, not the videos you download with it.
