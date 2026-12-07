# whisper-batch-transcriber: transcribe a whole folder of audio and video

[![CI](https://github.com/SQasimHamdani/whisper-batch-transcriber/actions/workflows/ci.yml/badge.svg)](https://github.com/SQasimHamdani/whisper-batch-transcriber/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)

**Drop a folder in, get transcripts and subtitles out, on your own computer.**
No upload: after the one-time model download everything runs offline.

> **Status: early, not released yet.** `wbt run` transcribes a folder on the CPU and can be stopped and
> resumed. Text, SRT, VTT and JSON output work; a first release is still to come.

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
wbt plan recordings      # shows what would be done; changes nothing
wbt run recordings       # transcribes it
```

Replace `recordings` with your folder. Requires Python 3.12 or newer. File types looked for:
`.mp3 .wav .m4a .flac .ogg .opus .mp4 .mkv .webm`. Linked folders are not followed, and folders you
have no permission to read are reported on standard error.

## How resuming works

Outputs go beside each file (`talk.mp3` gives `talk.mp3.txt` and `talk.mp3.srt`) or, with `--out DIR`,
into a mirror of the folder tree. A small state file, `.wbt-state.json`, in the output folder records
the size and modified time of each finished file, so a rerun skips finished files and redoes any file
that changed. Files are written to a temporary name and renamed, so a stopped run never leaves a half
file. An output file that wbt did not write is never overwritten: that source shows as `blocked`
unless you pass `--force`. A damaged state file is reported and left alone.

```bash
wbt plan recordings --formats txt,srt
wbt run recordings --out transcripts
wbt run recordings --formats txt,srt,vtt,json
wbt run recordings --model base --language en
```

Press Ctrl+C at any time: finished files are kept, nothing half-written is left, and running the
same command again does the rest. A file that cannot be decoded is reported and skipped; the exit code
is 1 if any file failed. A recording with no speech found gets an empty transcript and is listed in the
summary.

## Models, speed and licences

`wbt run` uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) on the CPU with 8-bit
weights. Choose a size with `--model`: `tiny`, `base`, `small` (the default), `medium`, `large-v3`, or
the English-only `.en` versions of the first four. Bigger models are more accurate and slower. The
model files are not part of this project: they are downloaded once from Hugging Face the first time
you use a size, and are published under the MIT licence (checked on each model card on 7 Dec 2026;
the licence of the model you download is the one on its card).
The `small` download is listed at about 480 MB; `tiny` used about 75 MB on disk.

Other licences: faster-whisper MIT; CTranslate2 MIT; PyAV (audio decoding) BSD-3-Clause, and its
wheels include FFmpeg libraries that carry their own licences.

Measured, and small: on a Windows laptop CPU with `tiny`, three synthetic clips of 6 to 7 seconds
each took about 0.8 seconds each once the model was loaded. That says little about long recordings
or bigger models; real figures will be added when they have been measured.

## Privacy

`wbt plan` only reads file names and the state file. `wbt run` also reads your recordings and
writes the transcripts. The only network use is the one-time model download.

## Roadmap

- [x] Find media files in a folder
- [x] Text and subtitle writers, and a state file so a run can be resumed
- [x] Transcription with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) on the CPU
- [x] VTT and JSON output
- [ ] First release

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Be respectful: [Code of Conduct](CODE_OF_CONDUCT.md).

## Licence

[MIT](LICENSE)
