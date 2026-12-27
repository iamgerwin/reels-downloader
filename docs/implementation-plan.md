# Implementation plan

Work starts once the decisions in [decisions.md](decisions.md) are approved. Each phase ends in a usable, tested state.

## Phase 1: Working downloader

- Project setup, command-line options and prerequisite checks
- Link validation and deduplication
- Quality and audio selection
- Download, merge, verification and result summary

**Done when**

- [ ] Both sample links download in one command at 480, 720 and 1080
- [ ] Output sizes match the table in [architecture.md](architecture.md#quality-selection)
- [ ] The sample Short is saved with `en-US` audio
- [ ] Running without ffmpeg stops with install instructions
- [ ] Running the same command again skips finished files

## Phase 2: Reliability

- YouTube retry sequence and clear error categories
- `facebook.com/share/r/` and `fb.watch` links
- Browser cookies and cookie files
- Parallel platforms, input files and `--json`

**Done when**

- [ ] Simulated 403 errors trigger each retry step in order
- [ ] A 360p dubbed-only response is never saved as a success
- [ ] One failed link does not stop the others, and the exit code is `1`
- [ ] Real examples of both share-link forms work
- [ ] Logs contain no cookies or signed links

## Phase 3: Release

- CI for linting and offline tests on supported Python versions
- Scheduled check against live videos, separate from pull requests
- User guide and troubleshooting
- First tagged release

**Done when**

- [ ] A clean machine can install and run the app from the README
- [ ] The update command picks up a newer `yt-dlp`

## Phase 4: Optional, based on need

- `--h264` conversion for AV1 files
- PO token provider support, if YouTube starts requiring it
- Other sites, such as Instagram Reels

## Test approach

| Level | Covers | Network |
| --- | --- | --- |
| Unit | Links, quality selection, file names, error mapping | No |
| Integration | Retries, merging and verification with a fake extractor and tiny local media | No |
| Live | Sample links on both sites | Yes, manual or scheduled |

Live tests can fail because of site changes or blocked CI addresses, so they must not block merges.

## Risks

| Risk | Likelihood | Response |
| --- | --- | --- |
| YouTube changes break downloads | High | Easy updates, retries, scheduled live check |
| YouTube requires PO tokens for default clients | Medium | Optional provider in Phase 4 |
| Facebook page structure changes | Medium | Update `yt-dlp`; clear error message |
| Wrong quality or language saved unnoticed | Medium without checks | Verify every file before giving it its final name |
| Account banned when using cookies | Low by default | Off unless requested; recommend a secondary account |
| Terms or copyright violation | Depends on use | Clear notice; no bypassing of DRM or access controls |
