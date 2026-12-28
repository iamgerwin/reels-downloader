# Decisions

Add new entries at the end. When a decision changes, mark it **Superseded** and link its replacement.

Decisions 1-11 were approved on 2026-12-28. Decisions 13-19 come from that approval and the second round of testing. Decisions 20-25 were made while building and reviewing Phase 1. Decisions 27-30 come from the [first retrospective](retrospective.md#2026-12-28-first-real-use-of-001), and 31 from the [review of 0.0.2](retrospective.md#2026-12-28-review-of-002). Decisions 32-36 come from [round 3 of the research](research.md#round-3-regular-youtube-videos).

| # | Decision | Reason | Status |
| --- | --- | --- | --- |
| 1 | Use `yt-dlp` as the download engine | Tested on both sites and actively maintained | Accepted |
| 2 | Write the app in Python, managed with `uv` | Direct access to format data for custom selection; already installed | Accepted |
| 3 | Do not use Playwright for downloads | YouTube gives the browser no MP4; a browser adds nothing for Facebook | Accepted |
| 4 | No login by default; browser cookies only on request | Public videos work signed out; accounts risk being banned | Accepted |
| 5 | Require ffmpeg and a JavaScript runtime at startup | Without ffmpeg, quality and language degrade with only a warning | Accepted |
| 6 | Measure quality by the short side, with a 15% allowance | Videos are portrait, and Facebook may have 540p but no 480p | Accepted, refined by 32 |
| 7 | Prefer H.264, but never lower the resolution to get it | Best compatibility while respecting the requested quality | Accepted |
| 8 | Require the original audio language | Shorts can contain many dubbed tracks | Accepted |
| 9 | Retry YouTube 403 errors with alternative clients | `yt-dlp` leaves retries to wrappers | Accepted, refined by 14 |
| 10 | One worker per platform by default | Reading details dominates the time, and YouTube limits request rates | Accepted |
| 11 | No upper version limit on `yt-dlp` | Site changes need quick updates | Accepted |
| 12 | Keep the repository private at first | Easy to publish later, hard to undo | Superseded by 13 |
| 13 | Public repository under the MIT license | Owner's choice | Accepted |
| 14 | Use IPv4 for YouTube from the first attempt | IPv4 worked 8 of 8 times while IPv6 failed 8 of 8 | Accepted |
| 15 | Select formats inside a single `yt-dlp` pass | Reusing already processed data broke Facebook's `hd` download | Accepted |
| 16 | Resolve Facebook share links in the app | Avoids enabling `yt-dlp`'s any-website extractor, and removes tracking parameters | Accepted |
| 17 | Save silent videos without treating them as errors | At least one public Reel has no audio | Accepted |
| 18 | Keep AV1 or VP9 for Facebook 1080p | No tested Reel offered 1080p in H.264; converting is slower and loses quality | Accepted |
| 19 | Command `reels-dl`, default folder `./downloads` | Short, and unused on PyPI on 2026-12-28 | Accepted |
| 20 | Never save YouTube's 360p-only response when more was requested | Its audio is often a dub, and the response does not say so | Accepted, refined by 33 |
| 21 | Avoid YouTube's volume-compressed (`drc`) audio | Its bitrate can be slightly higher, so a bitrate rule alone would pick it | Accepted |
| 22 | Never load `yt-dlp` plugins | They run code from outside the app; revisit if PO tokens are needed (Phase 4) | Accepted |
| 23 | Run CI as one job on one machine | Enough for offline tests on the oldest and newest Python, and avoids duplicate setup | Accepted |
| 24 | Never connect directly when a proxy is configured | A direct request would reveal the address the proxy hides | Accepted |
| 25 | Refuse live streams | They download without end, and an interrupted one looks complete | Accepted |
| 26 | Start at version 0.0.1, with tags such as `v0.0.1` | Early release; matches the tag style of the owner's other projects | Accepted |
| 27 | Skip a saved file of the requested quality without contacting the site | Asking first made finished files fail when a site was unreachable, and used up YouTube requests | Accepted |
| 28 | Recognise connection problems by error type, not text | The text varies by cause and network library, and is unreadable for users | Accepted |
| 29 | Resume a broken download up to 3 times | `yt-dlp` does not retry by default when used as a library, so one short break lost the whole video | Accepted |
| 30 | Fail if any piece of a segmented video is missing | `yt-dlp` leaves it out by default, and no later check can notice the gap | Accepted |
| 31 | Refuse an invalid proxy setting before contacting a site | Later errors could show part of the password, or blame the link | Accepted |
| 32 | Measure YouTube videos by the 16:9 frame they fit in | It is how YouTube names its sizes; the short side is wrong for wide films. Facebook keeps the short side, because no wide or very tall Reel has been tested | Accepted |
| 33 | Never select YouTube's basic 360p file, and refuse only if nothing else is offered | For old videos it was preferred over proper tracks of the same size, and then refused | Accepted |
| 34 | Accept `watch` and `live` links, but only ever take the one video | A link copied while a playlist plays names both; downloading hundreds of videos by surprise would be worse than ignoring the list | Accepted |
| 35 | Compare the expected size with the free space before downloading | Regular videos can need tens of gigabytes, and merging needs the space twice | Accepted |
| 36 | Release this as 0.1.0 | A new kind of video is more than a fix | Accepted |
| 37 | Fail if the connection is lost while checking a Facebook file, instead of using the next best one | The fallback is saved under the same name, so a short break would leave an AV1 file that later runs skip | Accepted |

## Open questions

None at the moment. Items still to be tested are listed in [research.md](research.md#not-yet-tested).
