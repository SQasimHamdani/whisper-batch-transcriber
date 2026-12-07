# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]
### Added
- Project set-up, continuous integration on Linux and Windows, and `wbt plan` to list media files.
- Text and SRT writers, a resume state file, and `wbt plan` showing done, to do and blocked files.
- `wbt run`: transcription with faster-whisper on the CPU, safe to stop and resume, one failing file does not stop the rest.
- WebVTT and JSON output (`--formats txt,srt,vtt,json`).
