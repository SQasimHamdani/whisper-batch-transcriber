# whisper-batch-transcriber: transcribe a whole folder of audio and video

[![CI](https://github.com/SQasimHamdani/whisper-batch-transcriber/actions/workflows/ci.yml/badge.svg)](https://github.com/SQasimHamdani/whisper-batch-transcriber/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)

**Drop a folder in, get transcripts and subtitles out, on your own computer.**

> **Status: just started. It does not transcribe yet.** Today `wbt plan` lists the audio and video
> files in a folder and shows which are done, to do or blocked. The writers and resume state are in
> place; the transcription step is next.

## Vision

People with many recordings (lectures, interviews, voice notes) want them all turned into text and
subtitles without uploading them anywhere and without a powerful graphics card. Good looks like: point
at a folder, walk away, stop it whenever you like, and run it again to finish only what is left. A
broken file is reported and the rest carry on. Existing files are never overwritten.

It will **not** upload your recordings, label speakers, translate, record from a microphone or ship
model weights. Other tools, such as [whisply](https://github.com/tsmdt/whisply), do much more; this one
aims to stay small.

## Quick start

```bash
git clone https://github.com/SQasimHamdani/whisper-batch-transcriber.git
cd whisper-batch-transcriber
pip install -e ".[dev]"
wbt plan recordings
```

Replace `recordings` with your folder. Requires Python 3.12 or newer. File types looked for:
`.mp3 .wav .m4a .flac .ogg .opus .mp4 .mkv .webm`. Linked folders are not followed, and folders you
have no permission to read are reported on standard error.

## How resuming will work

Outputs go beside each file (`talk.mp3` gives `talk.mp3.txt` and `talk.mp3.srt`) or, with `--out DIR`,
into a mirror of the folder tree. A small state file, `.wbt-state.json`, in the output folder records
the size and modified time of each finished file, so a rerun skips finished files and redoes any file
that changed. Files are written to a temporary name and renamed, so a stopped run never leaves a half
file. An output file that wbt did not write is never overwritten: that source shows as `blocked`
unless you pass `--force`. A damaged state file is reported and left alone.

```bash
wbt plan recordings --formats txt,srt
wbt plan recordings --out transcripts
```

## Privacy

`wbt plan` only reads file names and the state file. It makes no network requests and writes nothing.

## Roadmap

- [x] Find media files in a folder
- [x] Text and subtitle writers, and a state file so a run can be resumed
- [ ] Transcription with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) on the CPU
- [ ] VTT and JSON output
- [ ] First release

Transcription will need a one-time model download. Model licences will be listed here when it arrives.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Be respectful: [Code of Conduct](CODE_OF_CONDUCT.md).

## Licence

[MIT](LICENSE)
