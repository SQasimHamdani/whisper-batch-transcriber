from whisper_batch_transcriber.discover import AUDIO_SUFFIXES, find_media


def make(root, *names):
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")


def relative(root, found):
    return [path.relative_to(root).as_posix() for path in found]


def test_suffixes():
    assert AUDIO_SUFFIXES == {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".mp4", ".mkv", ".webm"}


def test_empty_folder(tmp_path):
    assert find_media(tmp_path) == []


def test_finds_nested_media_sorted_and_ignores_the_rest(tmp_path):
    make(tmp_path, "b.MP3", "a.wav", "notes.txt", "a.wav.srt", "sub/deeper/c.m4a", "mp3")
    assert relative(tmp_path, find_media(tmp_path)) == ["a.wav", "b.MP3", "sub/deeper/c.m4a"]


def test_a_folder_named_like_media_is_not_a_file(tmp_path):
    make(tmp_path, "talks.mp3/one.ogg")
    assert relative(tmp_path, find_media(tmp_path)) == ["talks.mp3/one.ogg"]


def test_unreadable_folders_are_passed_to_the_callback(tmp_path, monkeypatch):
    import os

    real = os.walk

    def walk(top, onerror=None, **kwargs):
        onerror(PermissionError(13, "Permission denied", str(tmp_path / "private")))
        return real(top, onerror=onerror, **kwargs)

    monkeypatch.setattr("os.walk", walk)
    problems = []
    make(tmp_path, "a.wav")
    assert relative(tmp_path, find_media(tmp_path, on_error=problems.append)) == ["a.wav"]
    assert len(problems) == 1
