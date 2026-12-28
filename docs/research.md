# Research

Tested on 2026-12-28 with `yt-dlp` 2026.12.12, Node 26.15.1, Playwright 1.66.1 and a current ffmpeg build. Nothing was signed in.

Testing had two rounds before the first release. Round 1 used one video per site to choose an approach. Round 2 used more videos and failure cases to challenge the design, and changed it in several places. Round 3 looked at regular YouTube videos for 0.1.0.

**Limits:** one network and one day. The results show the approach works; they are not a long-term success rate. Findings from real use after the release are in the [retrospective](retrospective.md).

# Round 3: regular YouTube videos

Tested on 2026-12-28 with version 0.0.2, by reading the formats of 12 public videos and one live stream. `youtu.be` links were already accepted, so the selection rules could be tried as they were.

| Kind of video | Result with 0.0.2 |
| --- | --- |
| 16:9, also with 60 fps or HDR | Correct |
| 25 audio languages | Correct, original language |
| Finished live stream | Correct |
| Stream that is live now | Refused with a clear message, as intended |
| Wide film, 2.35:1 or 2.40:1 (2 tested) | **Wrong size** |
| Old video, 240p or less (3 tested) | **Refused** |
| 10 hours long | Correct, but 1080p is about **30 GB** |

### Wide films get the wrong size

The short side is a poor measure for them. YouTube fits every video into a 16:9 frame and names it after that frame, so its 720p version of a 2.35:1 film is 1280x546.

| Requested | YouTube's version | 0.0.2 chose |
| --- | --- | --- |
| 480 | 854x364 | 1280x546, its 720p |
| 720 | 1280x546 | 1920x818, its 1080p |
| 1080 | 1920x818, H.264 | 2048x872, VP9 |

Working the frame out from the width and height gave YouTube's own label for 155 of 159 formats. The four others are unusual extra sizes, such as 384x288. YouTube's label itself is not a safe basis, because HLS formats have none.

### Old videos are taken for a blocked connection

YouTube's basic file (format `18`) is refused because its audio may be a dub, and nothing in the response says so. For old videos it is as large as the best proper version and has a higher bitrate, so it was selected and then refused. The proper video and audio tracks were there all along.

### Long videos can be very large

The 10-hour video takes about 8 GB at 720p and 30 GB at 1080p, including sound. Video and audio are merged into a new file, so the disk needs that space twice for a moment. Shorts are too small for this to matter.

### Result with 0.1.0

Both samples from the earlier rounds give the same files as 0.0.2. The 2005 video, a 2.35:1 film and a video with 25 audio languages were downloaded; the first two were also decoded without errors. The other sizes, the finished stream and the 10-hour video were only previewed. The 10-hour video at 1080p was refused, because it needed 60.6 GB.

# Round 2: challenging the design

## Result

The revised design completed **20 of 20 downloads**: 10 different Reels and 6 different Shorts, with the two original samples at all three qualities. Every file decoded without errors and matched the expected duration. A seventh Short was downloaded in an earlier run on Python 3.11.

## What changed

| Finding | Design change |
| --- | --- |
| YouTube blocked IPv6 but not IPv4 | Use IPv4 for YouTube from the start |
| Reusing format data broke Facebook `hd` downloads | Select formats inside one `yt-dlp` pass |
| The `web_embedded` client led to an Arabic dub | Check language before codec |
| A share link pointed to a Reel already in the list | Remove duplicates after resolving links |
| Share links need `yt-dlp`'s any-website extractor | Resolve them in the app instead |
| One Reel had no audio | Accept silent videos |
| One Reel's `hd` was only 480p | Always read the real size |

### YouTube 403 errors follow the connection type

After a burst of test requests, YouTube started returning 403. Changing clients did not reliably help, but forcing IPv4 did. Alternating the two on the same videos:

| Connection | First 6 videos | About 15 minutes later | Total |
| --- | --- | --- | --- |
| IPv4 | 6 of 6 worked | 2 of 2 | **8 of 8** |
| IPv6 | 0 of 6 worked | 0 of 2 | **0 of 8** |

`yt-dlp` maintainers report the same pattern in [#18226](https://github.com/yt-dlp/yt-dlp/issues/18226), although one user there was blocked on both. IPv4 can probably be blocked too, so retries and pacing still matter.

Over IPv4, the default, `default,-visionos`, `visionos` and `web_embedded` clients all worked.

### Available qualities

**Shorts (10 tested, 7 channels):** all offered H.264 at 480p, 720p and 1080p. Six had 20 or more audio languages.

**Reels (10 public ones tested):** sizes varied.

| Sizes offered | Reels |
| --- | --- |
| 360, 540, 720, 1080 | 5 |
| 360, 720, 1080 | 1 |
| 480, 720 | 3, two of them square |
| 360, 480 | 1 |

- None of the six Reels with 1080p offered it in H.264. Five used AV1 and one used VP9.
- A 480p request can therefore return 360p, 480p or 540p.

### Failure cases

| Case | Response |
| --- | --- |
| Age-restricted Reel (3 tested) | Clear login message |
| Unavailable Reel (3) and invalid Reel ID (1) | The same "No video found" message for all |
| Invalid, private and age-restricted Shorts links | Three distinct, clear messages |
| Unsupported site | Rejected immediately without a request |

### Parallel YouTube requests

Reading details for six Shorts took 48.6 s one at a time and 33.2 s with three workers. Another test was running at the time, so treat this as indicative. Each video took longer in parallel, so the gain is modest.

## Not yet tested

| Item | Why | When |
| --- | --- | --- |
| Downloads with browser cookies | Needs the owner's signed-in account | Phase 2, with consent |
| A working `fb.watch` link | Both links found led to a login page | Phase 2, if one is available |
| macOS and Windows | No machine available | Phase 3, through CI |
| Reliability over days or weeks | Needs time | Phase 3, scheduled check |

Ubuntu's ffmpeg 8.0.1 package was tested at the start of Phase 1 and works.

# Round 1: choosing an approach

## Download results

Settings: `-S "lang,res:Q,vcodec:h264,acodec:aac"`, output merged to MP4.

| Source | Requested | Result | Video codec | Size | Total time |
| --- | --- | --- | --- | --- | --- |
| YouTube | 480 | 480x854 | H.264 | 6.7 MB | 16.6 s |
| YouTube | 720 | 720x1280 | H.264 | 11 MB | 12.9 s |
| YouTube | 1080 | 1080x1920 | H.264 | 24 MB | 13.8 s |
| Facebook | 480 | **720x1280** | H.264 | 41 MB | 4.3 s |
| Facebook | 720 | 720x1280 | AV1 | 38 MB | 4.5 s |
| Facebook | 1080 | 1080x1920 | AV1 | 56 MB | 3.7 s |

All six files contained video and AAC audio.

## Findings that shape the design

### 1. The usual `height<=720` filter is wrong here

Portrait 720p video is 1280 pixels high. With `bv*[height<=720]+ba/b[height<=720]`:

- YouTube selected **360x640**.
- Facebook failed with "Requested format is not available".

Quality has to be compared with the short side of the frame.

### 2. Facebook needs custom quality selection

The sample Reel offered:

| Format | Size | Codec | Audio included |
| --- | --- | --- | --- |
| `sd` | 360x640 | H.264 | Yes |
| DASH | 540x960 | AV1 | No |
| DASH (several bitrates) | 720x1280 | AV1 | No |
| `hd` | 720x1280 | H.264 | Yes |
| DASH | 1080x1920 | AV1 | No |

- There is no exact 480p version.
- In round 1, `yt-dlp` reported no dimensions or codec for `sd` and `hd`, which is why the 480p request returned 720p. `ffprobe` can read them from the remote link in about 0.2 s without downloading the video.
- 1080p was AV1 only, which some older devices and editors cannot play.

### 3. Dubbed audio can be chosen by accident

The sample Short had more than 20 audio languages; the original is `en-US`. YouTube's basic combined format (`18`, 360p) was labelled Arabic with most clients that returned it. Several clients offered nothing else, so a simple fallback can lower quality and change the language at once.

### 4. YouTube sometimes returns HTTP 403

The first of 27 requests with default settings failed with 403 from both default clients. The other 26 succeeded, as did three using the workaround below. [Round 2](#youtube-403-errors-follow-the-connection-type) explains more.

This matches open `yt-dlp` reports: [#18226](https://github.com/yt-dlp/yt-dlp/issues/18226) (403 while reading video details) and [#18323](https://github.com/yt-dlp/yt-dlp/issues/18323) (403 while downloading). Maintainers say retrying after a 403 belongs in an external wrapper, and suggest `player_client=default,-visionos` as a workaround.

Clients tested individually:

| Client | Result |
| --- | --- |
| `visionos` | All qualities, up to 1440p |
| `web_embedded` | Up to 1080p through HLS |
| `android_vr`, `mweb`, `tv_simply`, `web` | 360p only |
| `web_safari`, `ios` | No video formats |
| `tv` | DRM-protected formats only |

### 5. Time is spent on YouTube's setup, not the download

| Step | YouTube | Facebook |
| --- | --- | --- |
| Read video details | 8.9 s | 1.2 s |
| Download and merge at 720p | 1.2 s | 0.8 s |

- Solving the JavaScript challenge took about 4 s of the YouTube time.
- Skipping HLS or DASH manifests made no clear difference.
- Running both platforms in parallel cut the total from 12.0 s to 10.6 s.
- YouTube limits guests to roughly 300 videos per hour, and `yt-dlp` suggests a 5-10 s delay between downloads if limited. High parallelism would be counterproductive.

## Can Playwright do this headlessly?

**Partly for Facebook, not practically for YouTube.** Both pages loaded and played in headless Chromium without a login.

| | YouTube | Facebook |
| --- | --- | --- |
| What the browser receives | `POST` requests returning `application/vnd.yt-ump` (YouTube's SABR streaming protocol) | MP4 fragments fetched by byte range |
| Direct MP4 link | None observed | Yes, but in separate pieces |
| Quality played | 360x640 | 540x960 |
| Quality control | Chosen by the player | Chosen by the player |

Saving YouTube this way means decoding a proprietary protocol that changes. For Facebook, a browser adds nothing: the page data already lists every quality, and `yt-dlp` reads it with a normal request.

The headless browser also takes 297 MB. It could be reconsidered later for generating YouTube tokens, but not for downloading.

## Alternatives considered

| Option | Verdict |
| --- | --- |
| **`yt-dlp` as a Python library** | **Chosen.** Supports both sites, actively maintained, gives access to format data for custom selection |
| Calling the `yt-dlp` command from Node, Bun or shell | Works, but adds a second runtime and output parsing |
| Playwright | Rejected for downloading, as above |
| Official APIs | Do not solve this: YouTube's Data API offers no video download, and Meta's API requires app access and permissions |
| Third-party download sites | Rejected: privacy, reliability and malware concerns |
| Custom extractors | Rejected: would duplicate work `yt-dlp` maintains continuously |

## YouTube PO tokens

YouTube increasingly requires a "proof of origin" token for some clients. The default clients do not currently need one. If that changes, the [bgutil provider](https://github.com/Brainicism/bgutil-ytdlp-pot-provider) can generate tokens, but it needs a separate local service and does not guarantee access. It stays optional.

## Design check

A throwaway script confirmed that one Python process can handle both sites, one at a time and in parallel. Round 2 showed that its method of reusing format data is unsafe and replaced it with a [single pass](architecture.md#one-pass-only).

## Sources

- [yt-dlp releases](https://github.com/yt-dlp/yt-dlp/releases) and [README](https://github.com/yt-dlp/yt-dlp#readme)
- [JavaScript runtime setup](https://github.com/yt-dlp/yt-dlp/wiki/EJS)
- [PO Token Guide](https://github.com/yt-dlp/yt-dlp/wiki/PO-Token-Guide)
- [YouTube extractor notes](https://github.com/yt-dlp/yt-dlp/wiki/Extractors)
- [Facebook extractor source](https://github.com/yt-dlp/yt-dlp/blob/master/yt_dlp/extractor/facebook.py)
- [Facebook login errors, #18016](https://github.com/yt-dlp/yt-dlp/issues/18016)
- [YouTube API 403 errors, #18226](https://github.com/yt-dlp/yt-dlp/issues/18226)
- [YouTube SABR-only sessions, #17666](https://github.com/yt-dlp/yt-dlp/issues/17666)
