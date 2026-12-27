# reels-downloader

A command-line app that downloads Facebook Reels and YouTube Shorts as MP4 files. It takes one or more links and saves at 720p by default, with 480p and 1080p available. Public videos need no login.

> **Status: early version.** Single and multiple downloads work. Automatic retries, browser logins and parallel downloads come next: see the [plan](docs/implementation-plan.md).

## Install

You need [uv](https://docs.astral.sh/uv/), ffmpeg, and either Node.js 22+ or Deno 2.3+.

```bash
sudo apt install ffmpeg        # macOS: brew install ffmpeg
uv tool install git+https://github.com/iamgerwin/reels-downloader
reels-dl --doctor              # checks that everything is ready
```

## Use

```bash
# One or more links, saved to ./downloads at 720p
reels-dl "https://www.youtube.com/shorts/5DKndqOJ0c4" "https://www.facebook.com/reel/1006644072202382"

# Choose the quality and folder
reels-dl -q 1080 -o ~/Videos/reels URL [URL ...]

# See what would be saved, without downloading
reels-dl --dry-run URL
```

Put links in quotes, because some contain characters your shell treats specially. Facebook share links work too.

Good to know:

- If the requested quality does not exist, the closest suitable one is saved and the app tells you.
- Facebook 1080p usually comes as AV1 or VP9, which some older players cannot open.
- Live streams are refused until they have ended and YouTube has processed them.
- An HTTP proxy set in `HTTPS_PROXY` is used for every request. With a SOCKS proxy, use full video links, because share links are not supported.
- Files that already exist are skipped. Use `--overwrite` to replace them.

## Update

YouTube and Facebook change often. If downloads start failing, update first:

```bash
uv tool upgrade reels-downloader
```

If YouTube reports HTTP 403, it is limiting your connection. Wait 20 minutes or more before trying again.

## Develop

```bash
uv sync
uv run pytest
uv run ruff check
```

Plans and decisions are in [`docs/`](docs/README.md).

## Responsible use

Only download videos you own, have permission to save, or are otherwise legally allowed to copy. See [Legal and account risk](docs/prerequisites.md#legal-and-account-risk).

## License

[MIT](LICENSE). The license covers this project's code, not the videos you download with it.
