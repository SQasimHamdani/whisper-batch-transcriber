# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.1] - 2026-12-29
### Fixed
- Renaming or moving the recordings folder (or the `--out` folder) no longer blocks every finished file. A state record is also accepted when the recorded source name, size and modified time match the file found now, and the next run points it at the new place. A different recording with the same name is still blocked.
- `wbt run` now checks that every output (and the state file) can be created before the model is loaded. An `--out` that is a file, or an output name that is a folder, stops the run at once instead of failing every file after it was transcribed.

## [0.1.0] - 2026-12-08
### Added
- Project set-up, continuous integration on Linux and Windows, and `wbt plan` to list media files.
- Text and SRT writers, a resume state file, and `wbt plan` showing done, to do and blocked files.
- `wbt run`: transcription with faster-whisper on the CPU, safe to stop and resume, one failing file does not stop the rest.
- WebVTT and JSON output (`--formats txt,srt,vtt,json`).

### Fixed (found by a review before this release)
- An output file is only replaced if wbt wrote it from the same source and it has not been edited since;
  before, ownership went by file name, so your own file or a hand-corrected transcript could be replaced.
- Two input folders sharing one `--out` folder no longer replace each other's transcripts.
- Changing `--formats`, or running on a subfolder and then its parent, no longer leaves files `blocked`.
- A model that is already on disk is loaded without any network request.
- Damaged state-file entries are reported; names that differ only in case count as one file; `run` lists
  blocked files; an unknown `--language` is a single usage error; a model that cannot load exits 1.
