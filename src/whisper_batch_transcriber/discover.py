"""Find the audio and video files under a folder."""
from pathlib import Path

AUDIO_SUFFIXES = frozenset(
    {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".mp4", ".mkv", ".webm"}
)


def find_media(root: Path) -> list[Path]:
    """Media files under ``root``, sorted by relative path. Linked folders are not followed."""
    found = (
        path for path in root.rglob("*")
        if path.suffix.lower() in AUDIO_SUFFIXES and path.is_file()
    )
    return sorted(found, key=lambda path: path.relative_to(root).as_posix().lower())
