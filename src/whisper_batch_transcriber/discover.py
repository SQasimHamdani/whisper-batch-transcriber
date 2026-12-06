"""Find the audio and video files under a folder."""
import os
from pathlib import Path
from typing import Callable

AUDIO_SUFFIXES = frozenset(
    {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".mp4", ".mkv", ".webm"}
)


def find_media(root: Path, on_error: Callable[[OSError], None] | None = None) -> list[Path]:
    """Media files under ``root``, sorted by relative path.

    Linked folders are not followed. A folder that cannot be read is passed to ``on_error``.
    """
    found = []
    for folder, _, names in os.walk(root, onerror=on_error or (lambda problem: None)):
        for name in names:
            path = Path(folder) / name
            if path.suffix.lower() in AUDIO_SUFFIXES and path.is_file():
                found.append(path)
    return sorted(found, key=lambda path: path.relative_to(root).as_posix().lower())
