# Retrospective

What real use and reviews taught us, newest first. Add an entry after each release, review or notable run.

Each entry records what was true at the time and is not rewritten later. Rules that come out of it belong in [decisions.md](decisions.md) and [architecture.md](architecture.md), and scheduled work in the [plan](implementation-plan.md). Only the [open items](#open-items) and [edge cases](#edge-cases-and-assumptions) below are kept up to date.

## Open items

| Item | Why | Status |
| --- | --- | --- |
| Retry connection errors while reading a Facebook page | Only the download itself is retried, so a short break at the start still fails the video | Phase 2 |
| Run both sites side by side | Most of the waiting is for the network | Phase 2 |
| Say so when Facebook refuses its H.264 file (HTTP 403 or 503) | The app still quietly uses the next best file, usually AV1. Only a lost connection is reported | Proposed |
| Scheduled check against live videos | One day of testing says nothing about next month | Phase 3 |
| `--log-file` option with timestamps | Logs for this review had to be captured by hand | Proposed |
| Remember when the requested quality does not exist | Would let a 540p file saved for a 480p request be skipped offline too | Proposed |
| Sizes above 1080p | YouTube often has 1440p and 2160p, but only in VP9 or AV1 | Proposed |
| Prefer 30 fps, or a smaller file, for long videos | The picture of a 10-hour video takes 7.5 GB in 60 fps and 3.2 GB in 30 fps, both at 720p | Proposed |
| Test a disk that is actually full | A limit on file size fails cleanly and leaves nothing behind, but that is only similar | Proposed |

*Proposed* items need the owner's decision before they enter the plan.

## Edge cases and assumptions

| Case | What the app does or assumes | Basis |
| --- | --- | --- |
| Requested quality is saved, site is unreachable | Skips it | Tested |
| Different size is saved, site is unreachable | Fails, because the available sizes are unknown | Known limit |
| Share link, site is unreachable | Fails, because the video ID is unknown | Known limit |
| A file has the right name but was damaged or replaced later | Trusts the name. `--overwrite` downloads it again | Assumption |
| An empty file has the right name | Replaces it, also without `--overwrite` | Tested |
| A folder has the right name | Fails before the download and leaves the folder alone | Tested |
| Connection breaks during a download | Continues where it stopped, up to 3 times | Tested |
| The site does not support continuing | `yt-dlp` starts the file again | Tested |
| A signed media link expires during a long download | Reports a 403 without trying further. Running the command again gets a new link | Tested, except the new link |
| A piece of a segmented video is missing | Fails and saves nothing | Tested |
| Connection is lost while a Facebook file is being checked | Fails and says why, even if another format could be read. A silent server takes up to 60 seconds | Tested |
| ffmpeg is built with OpenSSL, as on macOS | Recognises the same connection problems | Tested only with made-up messages |
| The certificate is not trusted | Never accepts it, and says why. Tries once, except for YouTube pages, which `yt-dlp` tries 8 times | Tested |
| The proxy setting is not a valid address | Refuses it before contacting the site, and never quotes it | Tested |
| The server stops answering during a download | Says so and tries again, then gives up after about 90 seconds | Tested |
| A Short has one audio language, not marked as original | Accepts it, since there is no other to confuse it with | Seen in real use |
| YouTube returns incomplete page data | `yt-dlp` reads it again. The warning shows only with `-v` | Seen in real use |
| A YouTube link names a video and a playlist | Downloads only the video | Tested |
| A wide or very tall video on Facebook | Measures its short side, which may not match Facebook's own name for the size | Assumption |
| A video is too large for the disk | Refuses it before the download starts, if the site gives the size | Tested |
| Something else fills the disk during a download | Fails and removes the partial file | Tested only with a file size limit |
| Two runs save the same video at once | Each uses its own hidden folder, and the last to finish wins | Tested |

## 2026-12-28: fixes for 0.1.1

Three known problems, fixed in [0.1.1](../CHANGELOG.md). Each was first reproduced with 0.1.0 and a local server, and the same script was then run against the fix.

**What went well**

- Looking at what `ffprobe` really reports came before the fix. It gives the same "invalid data" for a broken connection and for a file that is not a video, so its error code alone was not enough.
- A test with a proxy that hangs up found a kind of failure that the first version of the fix missed.
- Three update commands were tried on a tagged and an untagged install. The plain install command, which the README suggested for tagged versions, updates the app but can keep an old `yt-dlp`.

**What went wrong**

| Problem | Cause |
| --- | --- |
| The README did not show a regular YouTube link in its example, or say which links work | It was compared with the changes of a release, not read as a whole |

**What to keep:** running one script against the old and the new version.

**What to improve:** read the README from top to bottom before a release, as someone who has never seen the app.

## 2026-12-28: regular YouTube videos

A regular video was tried out of curiosity. The `watch` link was refused, but the same video worked as a `youtu.be` link. That led to [0.1.0](implementation-plan.md#010-regular-youtube-videos-done-2026-12-28).

**What went well**

- Looking at 12 real videos before planning changed the plan. Accepting the link looked like the whole job, but was the smallest part.
- The selection rules are separate from the network, so real format lists could be tried and kept as tests.

**What went wrong**

| Problem | Cause |
| --- | --- |
| Old videos were refused as if YouTube had blocked the connection | The rule was only tested on Shorts, which are never that old |
| Wide films got the wrong size | The short side was tested on upright and 16:9 videos only |
| Both could already happen with `youtu.be` links | The link form was accepted without asking what else it can lead to |

**What to keep:** trying real videos of many kinds before writing a plan.

**What to improve:** when a link form is accepted, test every kind of video it can lead to.

## 2026-12-28: release of 0.0.2

**What went well:** the tag was only created after CI passed on `main`, and the published version was installed and tried as a new user would.

**What went wrong**

| Problem | Cause |
| --- | --- |
| The README had the new version number, but nothing about what had changed | The release steps only mentioned the version tag |
| It advised `uv tool upgrade`, which does nothing for a version installed by its tag | Installing was tested, updating was not |
| Some docs still described finished work as planned | Only the files touched by each fix were checked |

**What to improve:** compare all docs with the release before tagging, and try the update steps too. The [release steps](README.md#making-a-release) now include the first, and a test checks the version tag and the options.

## 2026-12-28: review of 0.0.2

The fixes for 0.0.2 were compared with 0.0.1 under the same failures before merging. The [review](https://github.com/iamgerwin/reels-downloader/pull/3#issuecomment-8134559583) has the full comparison.

**What went well**

- Running both versions side by side showed two things that had become worse. The tests alone showed neither.
- Adding deliberate bugs found a gap in the tests.

**What went wrong**

| Problem | Cause |
| --- | --- |
| A mistyped proxy port was blamed on the share link | The fix for one invalid address caught another kind too |
| Giving up on a silent server went from 20 to 90 seconds, with nothing on screen | Retries were tested for their result, not for what the user sees |
| "Never retried" was marked as tested, but is wrong for YouTube pages | It was tested for one site and written down for both |
| The review said a proxy password is never shown. It could be | Only simple passwords were tried. This was already so in 0.0.1 |

**What to keep:** comparing with the released version, and testing the tests with deliberate bugs.

**What to improve:** claim only what was measured, and for which site. Where a secret is involved, test every special character and not just a few examples: the first fix for the proxy password still missed the backslash.

## 2026-12-28: first real use of 0.0.1

Two Reels and one Short that were not part of earlier testing, downloaded in one command. The fixes below are in [0.0.2](../CHANGELOG.md).

| Run | Result | Time |
| --- | --- | --- |
| 720p (default) | 3 of 3 saved | 43.7 s |
| 480p | 3 of 3 saved, both Reels as 540p AV1 | 15.5 s |
| 1080p | 3 of 3 saved, both Reels as AV1 | 17.2 s |
| 720p again | 3 of 3 skipped | 11.2 s |
| 720p again, site unreachable | **3 of 3 failed, with all files on disk** | 1.1 s |

All nine saved files decoded from start to finish without errors.

### What went well

- Every download worked the first time, with no 403.
- Quality selection matched the [documented results](architecture.md#quality-selection) on videos it had never seen.
- YouTube returned incomplete page data once, and `yt-dlp` recovered by itself.
- The logs contained no signed links.

### What went wrong

The downloads worked. These problems appeared when repeating them and when looking for the causes.

| Problem | Cause | Why it was missed |
| --- | --- | --- |
| Saved videos were reported as failed when the site was unreachable | The check for an existing file ran only after reading the formats | "Running it again skips finished files" was only checked online |
| Connection errors showed raw Python text | Only messages from the sites had been cleaned up | The failure cases in [research](research.md#failure-cases) did not include a lost connection |
| One short break would fail a whole download | `yt-dlp` retries 10 times as a command, but not at all as a library | The default was assumed, not checked |
| A segmented video could be saved with a gap | `yt-dlp` leaves out missing pieces by default | The duration check looked sufficient, but the gap keeps its timing |

The last two did not happen in real use. They were found by reading `yt-dlp`'s code and confirmed with a local server. In that test, a video missing 20 of its 200 frames was reported as saved.

The guide also mentioned AV1 only for Facebook's 1080p, not for the 540p that a 480p request returns.

### What to keep

- **Verify before naming.** No partial or wrong file appeared in any run, including the failed ones.
- **One `yt-dlp` pass**, IPv4 for YouTube, and no login.
- **Redacted logs**, so they can be shared safely.
- **Checking the result, not the exit code.** Decoding every file and repeating the run is what turned a clean result into useful findings.

### What to improve

- **Test each promise under failure too.** If the docs say a run is safe to repeat, repeat it without a connection.
- **Check library defaults.** All of `yt-dlp`'s command-line defaults were compared with what the app sets. Apart from the two fixed here, the only relevant difference is `fragment_retries`. It stays off, because it would repeat refused requests, and broken connections are already covered.
- **Use the real downloader in tests where its behaviour matters.** The stand-in could not show either `yt-dlp` problem. A test with the real one also caught a mistake in the retry fix before it was committed.

### Optimizations

| Change | Before | After |
| --- | --- | --- |
| Repeat a finished command with three links | 11.2 s | 1.1 s |

Skipping also saves the YouTube requests that could lead to a block.

Download speed is not worth tuning. One 58.6 MB Reel took 21 s and the next, at 71.4 MB, took 6 s, so the network decides. The three runs above differ for the same reason and should not be compared by quality.
