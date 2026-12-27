# reels-downloader

A command-line app that downloads Facebook Reels and YouTube Shorts as MP4 files. It takes one or more links and saves at 720p by default, with 480p and 1080p available.

> **Status: planning.** There is no code yet. The design is in [`docs/`](docs/README.md).

Planned usage:

```bash
reels-dl "https://www.youtube.com/shorts/5DKndqOJ0c4" "https://www.facebook.com/reel/1006644072202382"
reels-dl -q 1080 -o ~/Videos/reels URL [URL ...]
```

Only download videos you own, have permission to save, or are otherwise legally allowed to copy. See [Legal and account risk](docs/prerequisites.md#legal-and-account-risk).
