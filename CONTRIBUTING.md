# Contributing to whisper-batch-transcriber

Small, focused contributions are welcome.

## Development setup
```bash
git clone https://github.com/SQasimHamdani/whisper-batch-transcriber.git
cd whisper-batch-transcriber
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
Python 3.12 or newer is required.

## Rules
- Never overwrite a user's file, and never leave a half-written one.
- Tests must not download models or use real recordings.
- No personal data or private recordings in issues, tests or examples.
- Open an issue before proposing a large change.

Be respectful: see the [Code of Conduct](CODE_OF_CONDUCT.md).
