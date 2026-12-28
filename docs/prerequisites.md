# Prerequisites

## What to install

| Requirement | Why | Development machine (2026-12-28) |
| --- | --- | --- |
| Python 3.11+ | Minimum for current `yt-dlp` | Ready: 3.14.4 |
| `uv` | Installs and updates the app | Ready: 0.13.15 |
| `ffmpeg` and `ffprobe` | Merge separate video and audio, check the result | Ready: 8.0.1 |
| Node.js 22+ or Deno 2.3+ | Solves YouTube's JavaScript challenges | Ready: Node 26.15.1 |

To install ffmpeg on Ubuntu:

```bash
sudo apt install ffmpeg
```

Notes:

- **ffmpeg is mandatory.** Without it, the test Short was selected at 360p with an Arabic dub, and only a warning was shown. The app does not start if ffmpeg is missing.
- **Node must be enabled explicitly**, because `yt-dlp` only turns on Deno by default. The app does this.
- **Bun is not a substitute.** `yt-dlp` has deprecated it and supports versions only up to 1.3.14.
- **IPv4 is recommended for YouTube.** IPv6 requests were blocked during testing while IPv4 worked. The app chooses IPv4 automatically.
- `yt-dlp`, `yt-dlp-ejs` and `curl_cffi` are Python dependencies and install with the app.

## Do I need an account?

**No, not for public videos.** No API key, developer app or login is required.

| Situation | Login needed? |
| --- | --- |
| Public Reel, Short or YouTube video | No |
| Age-restricted video | Yes |
| Private, friends-only, group or members-only video | Yes, from an account that can already view it |
| Facebook says "No video found" | Perhaps; the video may also be private or removed |
| YouTube asks to "confirm you're not a bot" | Possibly; wait and retry first |

### If a login is needed (Phase 2)

This is planned and not available yet. The app will never ask for or store a password. It will reuse a session from a browser where you are already signed in:

```bash
reels-dl --cookies-from-browser firefox URL
```

- **Prefer a secondary account.** The `yt-dlp` project warns that using an account can get it banned, temporarily or permanently.
- **Treat cookie files like passwords.** Anyone holding one can use the session. `.gitignore` excludes common names, but keep them outside the repository.
- **YouTube rotates cookies** in open tabs, so exported files can stop working. The [yt-dlp guide](https://github.com/yt-dlp/yt-dlp/wiki/Extractors#exporting-youtube-cookies) explains how to export one that lasts.
- YouTube sign-in through OAuth no longer works with `yt-dlp`.

## Legal and account risk

This is a summary, not legal advice.

- **YouTube:** the [Terms of Service](https://www.youtube.com/t/terms) prohibit downloading content or using automated access unless the service permits it, YouTube and any relevant rights holders give written permission, or the law allows it.
- **Facebook:** Meta's terms prohibit automated access or data collection without prior permission. The live terms page could not be retrieved during research, so check the [current text](https://www.facebook.com/legal/terms).
- **Copyright** applies separately. Being able to view a video does not grant the right to copy or repost it.

The safest uses are your own uploads, videos you have permission to save, and openly licensed content.
