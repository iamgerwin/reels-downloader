# Changelog

All notable changes to `reels-downloader` are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html). While the version starts with `0`, options and output may still change between releases.

## [Unreleased]

## [0.1.1] - 2026-12-28

Three small fixes. The videos you get are the same as with 0.1.0.

### Fixed

- Say so when the connection is lost while a Facebook video is being checked. Before, the app could quietly save an AV1 file instead of H.264, or claim that no video was found.
- Replace an empty file that has the name of the video. Before, it counted as already saved.
- Report a folder that has the name of the video before anything is downloaded. Before, it counted as already saved too, or failed only at the end with `--overwrite`.
- Give an update command that works for every install made with `uv`. Before, the message for an HTTP 403 and `--doctor` suggested `uv tool upgrade`, which does nothing for a version installed by its tag.

## [0.1.0] - 2026-12-28

Regular YouTube videos now work as well as Shorts. For what the app cannot do yet, see the [limitations](docs/usage.md#limitations).

### Added

- Download regular YouTube videos, not only Shorts: `youtube.com/watch?v=ID` links and, for streams that have ended, `youtube.com/live/ID`. If the link also names a playlist, only the one video is downloaded.
- Show the expected size with `--dry-run`, if the site gives it.
- Refuse a download that cannot fit on the disk before it starts. A 10-hour video can take 30 GB at 1080p, and twice that while it is being saved.

### Changed

- Wide films on YouTube now get the size that was asked for. Before, 480p could give YouTube's 720p version, and 1080p could give VP9 instead of H.264. The file name uses YouTube's number too, so a wide film saved by an earlier version may be downloaded again.

### Fixed

- Old YouTube videos that only exist in 360p or less can be downloaded. Before, they could be refused as if YouTube had blocked the connection.

## [0.0.2] - 2026-12-28

Fixes from the [first real use](docs/retrospective.md#2026-12-28-first-real-use-of-001) of 0.0.1. The known limitations of 0.0.1 still apply.

### Changed

- Skip a video straight away, without contacting the site, if the requested quality is already saved. Repeating a finished command now takes about a second and works offline. The skipped file is listed with its size only.
- Explain connection problems in plain words. The technical cause is shown with `--verbose`.

### Fixed

- Videos that were already saved are no longer reported as failed when the site cannot be reached.
- A download that loses its connection says so and continues where it stopped, up to three times. Before, one short break failed the video. In return, giving up on a server that stops answering now takes about 90 seconds instead of 20.
- A segmented (HLS) video with a missing piece is reported as failed. Before, it could be saved with a gap and no warning.

### Security

- Refuse an invalid proxy setting before contacting a site, without quoting it. Before, an error could show the proxy password if it contained an unencoded `/`, `#`, `?` or `\`.

## [0.0.1] - 2026-12-28

First release: the `reels-dl` command downloads public Facebook Reels and YouTube Shorts as MP4 files, without a login.

### Added

- Download one or more links in a single command. A failed link does not stop the others.
- Choose 480p, 720p (default) or 1080p with `--quality`. If that size does not exist, the closest suitable one is saved and reported.
- Accept Reel, Watch, Shorts and `youtu.be` links, plus Facebook share links. The same video is downloaded only once, even if it is listed in different forms.
- Keep the original audio language when a Short has dubbed tracks, and say so when the original cannot be confirmed.
- Save Reels that have no audio, with a note.
- Check the size, audio and duration of every file before it gets its final name. Stopped or failed downloads leave no partial files behind.
- Skip files that already exist, or replace them with `--overwrite`.
- Preview with `--dry-run`, check the setup with `--doctor`, and see detailed logs with `--verbose`.
- Use IPv4 for YouTube, which blocks IPv6 connections more often.

### Security

- Accept only known YouTube and Facebook links, and name files by video ID, never by title.
- Check TLS certificates on every request, and send every request through the configured HTTP proxy.
- Never load `yt-dlp` plugins or read its configuration files.
- Hide signed media links in logs and error messages, and remove control characters from output.

### Known limitations

- A YouTube block (HTTP 403) is reported but not retried automatically.
- Private and age-restricted videos cannot be downloaded, because logins are not supported yet.
- Videos are downloaded one at a time.
- Share links do not work through SOCKS proxies.
- `fb.watch` links often lead to a login page. The full link works better.
- Tested on Linux only.

[Unreleased]: https://github.com/iamgerwin/reels-downloader/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/iamgerwin/reels-downloader/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/iamgerwin/reels-downloader/compare/v0.0.2...v0.1.0
[0.0.2]: https://github.com/iamgerwin/reels-downloader/compare/v0.0.1...v0.0.2
[0.0.1]: https://github.com/iamgerwin/reels-downloader/releases/tag/v0.0.1
