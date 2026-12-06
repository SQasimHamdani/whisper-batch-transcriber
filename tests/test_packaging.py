import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).parents[1] / "pyproject.toml"


def test_the_audio_library_is_capped_below_the_version_that_breaks_faster_whisper():
    # av 19 removed an option that faster-whisper 1.2.1 still passes, so every file failed to open.
    requirements = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["dependencies"]
    assert any(r.replace(" ", "").startswith("av") and "<19" in r.replace(" ", "") for r in requirements)
