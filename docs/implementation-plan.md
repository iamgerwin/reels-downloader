# Implementation plan

The [decisions](decisions.md) are approved and the design has been [tested twice](research.md). Phase 1 is released as 0.0.1, with fixes in 0.0.2. Regular YouTube videos were added in 0.1.0, with small fixes in 0.1.1. Phase 2 is next. Each phase ends in a usable, tested state.

## Before Phase 1 (done)

- [x] Install ffmpeg: `sudo apt install ffmpeg`
- [x] Confirm that this version merges the sample videos correctly

## Phase 1: Working downloader (done 2026-12-28)

- Project setup, command-line options and prerequisite checks
- Link validation, Facebook share links and deduplication
- Quality and audio selection inside a single `yt-dlp` pass
- IPv4 for YouTube
- Download, merge, verification and result summary

**Done when**

- [x] Both sample links download in one command at 480, 720 and 1080
- [x] Output sizes match the table in [architecture.md](architecture.md#quality-selection)
- [x] The sample Short is saved with `en-US` audio
- [x] A Reel link and its share link in one command produce one file
- [x] A silent Reel is saved with a note, not an error
- [x] Running without ffmpeg stops with install instructions
- [x] Running the same command again skips finished files

Also checked: Ctrl-C leaves no partial files, verbose logs contain no signed links, offline tests pass on Python 3.11, 3.13 and 3.14, and a built package installs and runs on its own. A security review followed; its rules are in [architecture.md](architecture.md#security).

## 0.0.2: Fixes from first real use (done 2026-12-28)

The reasons are in the [retrospective](retrospective.md), under the first real use of 0.0.1 and the review of 0.0.2.

**Done when**

- [x] Repeating a finished command works without a connection and makes no requests
- [x] A download that breaks halfway continues where it stopped
- [x] A segmented video with a missing piece is never saved
- [x] Connection problems are explained without technical text, which `--verbose` still shows
- [x] Each retry is announced, also without `--verbose`
- [x] An invalid proxy setting is refused without showing any of it

## 0.1.0: Regular YouTube videos (done 2026-12-28)

**Goal:** a `youtube.com/watch?v=ID` link works as well as a Shorts link.

The engine can already download these videos, but its rules were made for Shorts. [Round 3 of the research](research.md#round-3-regular-youtube-videos) shows what had to change.

| Step | Change |
| --- | --- |
| 1. Links | Accept `watch?v=ID` and `live/ID`. Take only that video, even if the link names a playlist |
| 2. Quality | Measure YouTube videos the way YouTube does, so that wide films get the size that was asked for |
| 3. Old videos | Stop mistaking a low-resolution video for a blocked connection |
| 4. Large files | Show the expected size in the preview, and refuse a download that cannot fit on the disk |
| 5. Docs and release | Describe regular videos everywhere, and set the version to 0.1.0 |

**Not included:** whole playlists and channels, sizes above 1080p, audio-only files, subtitles, embed links, and anything that needs a login. Facebook keeps its current rules.

**Done when**

- [x] A `watch?v=ID` link, a `youtu.be` link and a Shorts link to the same video in one command produce one file
- [x] A link with a playlist downloads one video, and a link with only a playlist is refused
- [x] A 2.35:1 film gives YouTube's own 480p, 720p and 1080p versions
- [x] A video from 2005 that only exists in 240p is saved
- [x] A response with only the basic 360p file is still refused
- [x] A dubbed regular video is saved with its original audio
- [x] A download that cannot fit is refused before it starts
- [x] The sample Reel and Short give the same files as 0.0.2

## 0.1.1: Three small fixes (done 2026-12-28)

**Goal:** the app never blames the wrong thing, never mistakes something else for a saved video, and gives update advice that works.

These were found while testing 0.0.2 and 0.1.0, and approved from the [open items](retrospective.md#open-items).

| Fix | Before | After |
| --- | --- | --- |
| 1. Lost connection while checking a Facebook video | Quietly saves AV1 instead of H.264, or says that no video was found | Says that the connection failed, and saves nothing |
| 2. Empty file or folder with the name of the video | Counts as already saved | An empty file is replaced. A folder is reported before anything is downloaded |
| 3. Update advice | Suggests a command that does nothing for a version installed by its tag | One command that works for every install made with `uv` |

**Not included:** trying again after a lost connection while reading a Facebook page. That stays in Phase 2.

**Done when**

- [x] A refused, broken, silent or untrusted connection during the check is reported as such, with the cause under `--verbose`
- [x] A file that the site refuses or that cannot be read is still left out, and the next best one is used
- [x] An empty file is replaced without `--overwrite`, and a real one is still skipped offline
- [x] The update command moves both a tagged and an untagged install to the newest version
- [x] The sample videos give the same files as 0.1.0

## Phase 2: Reliability

- YouTube retry sequence and clear error categories
- Browser cookies and cookie files
- Retry connection errors while reading a Facebook page; only the download itself is retried so far
- Parallel platforms, input files and `--json`

**Done when**

- [ ] Simulated 403 errors trigger each retry step in order, then stop the YouTube batch
- [ ] With the `web_embedded` client, the sample Short still selects `en-US`
- [ ] Each message in the [error table](architecture.md#errors) maps to its category
- [ ] An `fb.watch` link that leads to a login page gives a clear message
- [ ] Logs contain no cookies

## Phase 3: Wider support

The user guide and first tagged release were planned here and were completed with 0.0.1.

- CI on macOS and Windows, if those are to be supported (Linux CI was added in Phase 1)
- Scheduled check against live videos, separate from pull requests

**Done when**

- [ ] A clean machine, not only a clean folder, can install and run the app from the README
- [ ] The update command picks up a newer `yt-dlp`

## Phase 4: Optional, based on need

- `--h264` conversion for AV1 and VP9 files
- PO token provider support, if YouTube starts requiring it. This needs an exception to the no-plugins rule
- Other sites, such as Instagram Reels

## Test approach

| Level | Covers | Network |
| --- | --- | --- |
| Unit | Links, quality selection, file names, error mapping | No |
| Integration | Merging and verification with a fake extractor and tiny local media; broken downloads with the real `yt-dlp` downloader and a local server | No |
| Live | Sample links on both sites | Yes, manual or scheduled |

Live tests can fail because of site changes or blocked CI addresses, so they must not block merges.

## Risks

| Risk | Likelihood | Response |
| --- | --- | --- |
| YouTube blocks the connection (403) | High during heavy use | IPv4, one request at a time, limited retries, then stop |
| YouTube changes break downloads | High | Easy updates, retries, scheduled live check |
| YouTube requires PO tokens for default clients | Medium | Optional provider in Phase 4 |
| Connection breaks during a download | Medium | Resume up to 3 times, then explain and leave no partial file |
| Facebook page structure changes | Medium | Update `yt-dlp`; clear error message |
| Wrong quality or language saved unnoticed | Medium without checks | Verify every file before giving it its final name |
| A very long video fills the disk | Medium with regular videos | Compare the expected size with the free space first |
| Account banned when using cookies | Low by default | Off unless requested; recommend a secondary account |
| Terms or copyright violation | Depends on use | Clear notice; no bypassing of DRM or access controls |
