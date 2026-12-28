# User guide

To install or update the app, see the [README](../README.md#install).

## Supported links

| Site | Links |
| --- | --- |
| YouTube videos | `youtube.com/watch?v=ID`, `youtu.be/ID` |
| YouTube Shorts | `youtube.com/shorts/ID` |
| YouTube streams that have ended | `youtube.com/live/ID` |
| Facebook | `facebook.com/reel/ID`, `facebook.com/watch/?v=ID` |
| Facebook share links | `facebook.com/share/r/CODE`, `facebook.com/share/v/CODE` |
| Best effort | `fb.watch/CODE`, which often leads to a login page |

Mobile links and extra tracking parameters are fine. If a YouTube link also names a playlist, only the one video is downloaded. Profiles, channels, links to a playlist alone, and other sites are rejected.

## Quality

Quality refers to the **short side** of the video, so a portrait 720p video is 720x1280 and a landscape one is 1280x720. Wide films on YouTube keep the full width and are less high, so 720p can be 1280x546. This is the same version that YouTube calls 720p.

- If the requested size does not exist, the closest suitable one is saved and the app tells you. This is common on Facebook. For example, asking for 480p may give you 540p or 360p.
- Videos are never enlarged. Old YouTube videos may only exist in 240p or 360p.
- H.264 is preferred because it plays almost everywhere. Facebook's 1080p, and the 540p you may get when asking for 480p, usually come only as AV1 or VP9, which some older players and editors cannot open. If that is a problem, use `-q 720`.

## Files

Files are named `{platform}_{id}_{quality}p.mp4`, using the quality that was actually saved. For example: `youtube_5DKndqOJ0c4_720p.mp4`.

- If the requested quality is already saved, the link is skipped without contacting the site, so this also works offline. Share links are the exception, because the app first has to look up which video they lead to. Use `--overwrite` to download it again. An empty file does not count as saved and is replaced.
- If the requested quality does not exist and a different size was saved, the app has to ask the site before it can skip the link.
- Each file is checked before it gets its final name, so a file you can see is complete.
- If the connection breaks during a download, the app says so, waits a moment and continues where it stopped, up to three times. If the connection stays silent, giving up can take about 90 seconds per link.
- Regular videos can be very large. A 10-hour video can take about 8 GB at 720p and 30 GB at 1080p. `--dry-run` shows the expected size if the site gives it.
- Before a download, the app checks that it fits on the disk. YouTube videos need about twice their size for a moment, because video and sound arrive separately and are then merged into a new file.
- During a download, a hidden `.reels-dl-...` folder holds the partial files. It is removed afterwards. If the computer loses power or the app is force-killed, you can delete that folder yourself.

## Audio

YouTube videos and Shorts can have many automatically dubbed tracks. The app picks the one YouTube marks as original. If none is marked, it saves the best match and adds a note. Some Reels have no sound at all, which is also noted.

## Many links

Put one link per line in a file, then run this on Linux:

```bash
xargs -d '\n' reels-dl < links.txt
```

Go easy on large batches, because YouTube blocks connections that make too many requests.

## Scripts

| Exit code | Meaning |
| --- | --- |
| `0` | Every video was saved or skipped |
| `1` | At least one link failed |
| `2` | Invalid options, or something the app needs is missing |
| `130`, `143` | Stopped with Ctrl-C, or asked to stop by the system |

Results go to standard output. Errors and progress go to standard error.

## Proxies

If `HTTPS_PROXY` is set, every request goes through it. HTTP proxies are supported. With a SOCKS proxy, use full video links, because share links do not work. Facebook videos may then also be saved as AV1 or VP9 instead of H.264.

Special characters in a proxy password must be encoded. For example, write `/` as `%2F`, `#` as `%23`, `?` as `%3F` and `\` as `%5C`.

## Limitations

- If YouTube blocks the connection (HTTP 403), the app reports it but does not try again by itself.
- Private and age-restricted videos cannot be downloaded, because logins are not supported yet.
- Videos are downloaded one at a time, and playlists and channels are not supported.
- The largest size is 1080p, even if YouTube offers more.
- Only the download itself continues after a break. If the connection fails while a Facebook video is being looked up, run the command again.
- Share links do not work through SOCKS proxies.
- `fb.watch` links often lead to a login page. The full link works better.
- The app has only been tested on Linux.

The [plan](implementation-plan.md) shows which of these come next.

## Troubleshooting

Start with `reels-dl --doctor`, which shows what is installed and what is missing. Then add `-v` to the failing command for detailed logs and the technical cause. Signed media links are hidden in them.

| Message | What to do |
| --- | --- |
| `The connection to YouTube failed` (or Facebook) | Check your internet connection and any proxy settings, then run the same command again. Files that are already saved are skipped. |
| `The secure connection to YouTube could not be verified` (or Facebook) | Check the date and time on your computer. Some proxies and security software also cause this by inspecting connections. |
| `The proxy setting is not a valid address` | Check `HTTPS_PROXY`, `HTTP_PROXY` and `ALL_PROXY`. See [Proxies](#proxies) for passwords with special characters. |
| `YouTube refused the connection (HTTP 403)` | Your connection is temporarily limited. Wait 20 minutes or more, then try again. If it continues, [update the app](../README.md#update). |
| `YouTube only offered a limited 360p version` | Usually temporary. Try again later. |
| `This video needs about ... but only ... is free` | Choose a lower quality with `-q`, or a folder on another disk with `-o`. |
| `A folder has the name of this video` | Rename or move that folder, or save somewhere else with `-o`. |
| `ffmpeg and ffprobe are required` | Install ffmpeg with the command shown. |
| `Node.js 22+ or Deno 2.3+ is required` | Install either one. Bun does not work. |
| `This video is age-restricted`, `Private video` | These need a login, which is not supported yet. |
| `No video found` (Facebook) | The video was removed, is private, or needs a login. Facebook does not say which. Check it in a private browser window. |
| `The share link leads to a login page` | Open it in a browser and copy the full link. |
| `This is a live stream` | Try again once the stream has ended and YouTube has processed it. |
| `Unsupported link` | Check it against the [supported links](#supported-links). |

If a public video keeps failing after an update, [open an issue](https://github.com/iamgerwin/reels-downloader/issues) with the link and the output of `reels-dl --doctor`.
