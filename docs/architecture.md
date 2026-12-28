# Architecture

## Flow

```text
links -> validate -> follow share links -> deduplicate -> skip if already saved
      -> read formats + select + download (one yt-dlp pass) -> merge -> verify -> save
                          ^                       |
                          +---- retry on 403 -----+
```

1. **Check prerequisites.** Stop with install instructions if ffmpeg, ffprobe or a supported JavaScript runtime is missing.
2. **Validate links.** Accept only the known Facebook and YouTube forms.
3. **Follow share links.** See [Share links](#share-links).
4. **Deduplicate** by platform and video ID. This must come after step 3, because a share link and a Reel link can be the same video.
5. **Skip** the video if the requested quality is already saved. See [Already saved](#already-saved).
6. **Read, select and download** in one `yt-dlp` pass, to a temporary name in the output folder.
7. **Merge** into MP4 without re-encoding.
8. **Verify** with `ffprobe`, then rename to the final name. An incomplete file never has a final name.

### Already saved

File names contain the quality that was actually saved, which is normally known only after reading the formats. The requested quality is the exception: whenever it exists it is the first choice, so a file with that name means there is nothing left to do. The app checks for it before contacting the site.

If a different size was saved, such as 540p for a 480p request, the app still has to read the formats before it can skip the video.

Only a file with something in it counts. An empty one is replaced, because there is nothing to lose. A folder with that name is never touched: the video fails before the download starts. The content of a file is not checked again.

### One pass only

Selection runs as a function passed to `yt-dlp`'s `format` option. Do not read the formats first and then reuse that data with a different format: in testing this made Facebook's `hd` file fail with 403 every time, while the single pass worked every time.

### Free space

Once the formats are chosen, the app compares their expected size with the free space and refuses a download that cannot fit. Separate video and audio count twice, because they are merged into a new file before they are removed. If the site gives no size, as with Facebook's `sd` and `hd` files, there is no check.

### Only the requested video

Before choosing a format, the app refuses live streams, which would download without end, and any video whose ID differs from the link. Without the second check, a page with several videos could save the wrong one under the requested name.

### Verification

| Check | Rule |
| --- | --- |
| Video | One video stream whose size matches the selected format |
| Audio | Present if the source offered audio; some Reels are silent |
| Duration | Within 1 second or 1% of the reported duration, whichever is larger |
| Language | Checked when selecting, because saved files do not label it reliably |

For segmented (HLS) videos, a missing piece fails the download. `yt-dlp` would otherwise leave it out without an error, and the checks above cannot notice, because the gap keeps its timing.

## Share links

Facebook's `facebook.com/share/...` links redirect to the full link. The app resolves them itself:

1. Send a `HEAD` request with the User-Agent `reels-dl/VERSION`. A browser-style one returned HTTP 400, and sending none led to an "unsupported browser" page.
2. Accept the result only if it is a supported `facebook.com` video link.
3. Extract the video ID and discard everything else. Facebook adds tracking parameters to the redirect.
4. If it leads to a login page, report that the link needs a login or has expired.

`yt-dlp` can follow these links too, but only through its generic extractor, which accepts any website. That extractor stays disabled.

## Quality selection

Every video format gets one size, the number in names such as 720p:

| Site | Size | Example |
| --- | --- | --- |
| YouTube | The short side of the 16:9 frame the video fits in, upright or on its side | 1280x546 is 720p |
| Facebook | The short side of the video | 720x1280 is 720p |

For normal upright and landscape videos both give the same number. They differ for wide films, where YouTube fills the width of the frame and leaves the height smaller. If Facebook gives no dimensions, read them with `ffprobe` first. Never assume a size from the names `sd` and `hd`: one tested Reel's `hd` was 480p.

1. Keep formats where `size <= requested x 1.15`.
2. Choose the size closest to the request.
3. If nothing qualifies, use the smallest size available.
4. Within that size, choose by this order:
   1. Original language, for formats that already include audio
   2. H.264
   3. Standard dynamic range
   4. Direct HTTPS over HLS
   5. Higher bitrate
5. If the video has no audio of its own, add the best separate track: original language, then AAC, then the normal track over YouTube's volume-compressed (`drc`) copy, then higher bitrate.
6. If there are no separate tracks but some formats include audio, choose only among those, so sound is not lost.
7. If the source has no audio at all, save the video without it and say so.

If several languages are offered and none is marked as the original, the video is saved with a note saying so.

**Language must come before codec.** With the `web_embedded` client, YouTube offers one combined file per language. The first version of these rules picked an Arabic dub there; checking language first picks the original.

The 15% allowance lets Facebook's 540p satisfy a 480p request.

Results for the sample videos, all confirmed by download:

| Requested | YouTube | Facebook |
| --- | --- | --- |
| 480 | 480x854, H.264 | 540x960, AV1 |
| 720 | 720x1280, H.264 | 720x1280, H.264 (`hd`) |
| 1080 | 1080x1920, H.264 | 1080x1920, AV1 |

Size takes priority over codec. The app reports when a file uses AV1 or VP9.

## Retries

### Broken downloads

If the connection breaks while a file is downloading, `yt-dlp` continues from where it stopped, up to 3 times, after waiting 1, 2 and then 4 seconds. Server errors (HTTP 5xx) are treated the same way. Refused requests, such as a 403, and untrusted certificates are not retried.

Each retry is announced on standard error, also without `--verbose`. A server that stops answering is given 20 seconds per attempt, so giving up takes up to about 90 seconds.

This must be set explicitly: the `yt-dlp` command retries 10 times by default, but the library does not retry at all.

### Refused requests

> The IPv4 rule and the 360p rule are built. The retry sequence is planned for Phase 2; for now a 403 is reported straight away.

**YouTube requests use IPv4 from the first attempt** (`source_address` set to `0.0.0.0`). In testing, IPv6 was blocked while IPv4 kept working. If the machine has no IPv4 connection, the app uses the system default.

Each retry starts again from reading formats, because a 403 needs a fresh set of links.

| Attempt | YouTube clients | Wait before |
| --- | --- | --- |
| 1 | `yt-dlp` defaults | none |
| 2 | `default,-visionos` | 5 s |
| 3 | `web_embedded` | 30 s |

- All three worked over IPv4 when tested separately. `web_embedded` only works for videos that allow embedding.
- If all three fail, stop sending YouTube requests for the rest of the batch and suggest trying again later. A blocked address can stay blocked for 20 minutes or more, and further requests may prolong it.
- If YouTube offers only its basic 360p file (format `18`), that counts as a failed attempt. That file is never used, because nothing in the response shows whether its audio is a dub. If other formats have both video and sound, it is simply left out. This matters for old videos, where it is as large as the best proper version.
- Facebook retries network errors only. A login or "not available" response fails immediately.
- Cookies are never used unless requested on the command line.

Client names will change over time, so they belong in one configuration constant.

## Parallel downloads

> Planned for Phase 2. For now, videos are downloaded one at a time.

One worker per platform by default, so YouTube and Facebook run side by side while each site gets one request at a time. Large YouTube batches add a 5 s delay between videos. Each worker uses its own `YoutubeDL` instance.

`--jobs` raises the limit, but the gain is modest and more requests raise the risk of a block.

## Errors

`yt-dlp` reports most failures as the same exception type, so the app has to match message text. For now it recognises 403 errors and shortens the other messages; the full table is planned for Phase 2. Keep the patterns in one place with a test for each. An unrecognised message is shown as it is. An unexpected error fails only that video, and the rest continue.

Connection problems are the exception. `yt-dlp` keeps the original error, so they are recognised by type and not by text. Only a download that keeps breaking has to be recognised by its text, because no cause is kept there.

`ffprobe` runs as a separate program, so its error codes are used instead. The one exception is a connection that breaks after it was opened: `ffprobe` reports that as invalid data, and only the source of its messages (`tcp`, `tls`, `https`) shows that the network was the cause. If the connection is lost during this check, the video fails instead of falling back to another format. A file that the site refuses, or that is not a video, is still left out.

The technical cause of any failure is shown with `--verbose`, with links redacted.

| Observed message | Category | What the app should say |
| --- | --- | --- |
| `age-restricted and requires authentication`, `Sign in to confirm your age` | Login needed | How to use `--cookies-from-browser` |
| `Private video` | Private | Needs an account that can view it |
| `This video is unavailable` | Removed or wrong link | Check that it opens in a browser |
| Facebook `No video found` | Unclear | Removed, private or login needed; Facebook does not say which |
| `HTTP Error 403` | Blocked | Retries were used; try again later, then update |
| Any connection error (by type) | Connection | Check the internet connection and proxy settings |
| Untrusted certificate (by type) | Connection | Check the computer's clock and anything that inspects connections |
| Invalid proxy setting (checked first) | Settings | Which variables to check, without quoting them |
| Not enough free space (checked first) | Disk | How much is needed and free, and to choose a lower quality or another folder |
| `No video formats found` | Nothing to download | No downloadable video was found |
| `No suitable extractor` | Unsupported link | Which link forms are accepted |

A YouTube block can also surface as `Requested format is not available`, with the 403 only in an earlier warning. The app must collect warnings to classify this correctly, but only use them when the final message gives no reason itself.

## Security

- Restrict `yt-dlp` with `allowed_extractors` to `youtube`, `facebook` and `facebook:reel`.
- Ignore the user's global `yt-dlp` configuration, and never load `yt-dlp` plugins. Plugins are code that `yt-dlp` would otherwise run from its config folders or the Python path.
- Send every request through the proxy `yt-dlp` uses. Share links and `ffprobe` need this set separately, and a direct connection would reveal the user's address. If the proxy type is not supported, that request is not made.
- Check that the proxy setting is a valid address before using it, and never quote it in a message. Network libraries quote the part they cannot read, which can be the password if it contains an unencoded `/`, `#`, `?` or `\`.
- Pass the proxy to `ffprobe` in the environment, not as an argument, because it can contain a password.
- Check TLS certificates when `ffprobe` opens a remote link. It does not do this by default, so the app passes a certificate list.
- Make `ffprobe` read every file as MP4. If it guessed the type, a playlist posing as a video could make it open other files or links.
- Build file names from the platform and validated ID, never the video title.
- Never log cookies or signed media links, including in verbose mode. Only YouTube, Facebook and GitHub page links keep their path, because some media links carry the signature in the path.
- Replace control characters in all output, so text from a link or website cannot alter the terminal.

Accepted risk: while `ffprobe` checks a Facebook file, its temporary link is visible in the process list to other users of the same computer.

## Code layout

```text
src/reels_downloader/
  cli.py        options, output, exit codes
  links.py      validation, share links, deduplication
  formats.py    quality and audio selection
  engine.py     yt-dlp integration and error messages
  media.py      ffmpeg and ffprobe checks
  proxy.py      proxy settings shared by all requests
  models.py     shared data types
tests/
  fixtures/     saved format lists with signed links removed
```

`formats.py` receives any probed sizes as input, so it needs no network and can be tested with saved format lists.

## Installation and updates

```bash
uv tool install git+https://github.com/iamgerwin/reels-downloader
uv tool install --upgrade git+https://github.com/iamgerwin/reels-downloader
```

`yt-dlp` gets a minimum version but no maximum, so updating the app also picks up extractor fixes. The second command is the one the app and the docs suggest, because it updates both the app and `yt-dlp` for every install. The shorter `uv tool upgrade` leaves an app installed by its version tag as it is, and a plain install without `--upgrade` keeps an old `yt-dlp`. A lock file keeps development and CI repeatable.
