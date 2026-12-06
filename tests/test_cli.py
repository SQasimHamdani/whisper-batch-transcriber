import io

import pytest

from whisper_batch_transcriber import __version__
from whisper_batch_transcriber.cli import main


def test_version(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == "wbt " + __version__


def test_plan_lists_media_relative_to_the_folder(tmp_path, capsys):
    (tmp_path / "week 1").mkdir()
    (tmp_path / "week 1" / "talk one.mp3").write_bytes(b"")
    (tmp_path / "readme.txt").write_bytes(b"")
    assert main(["plan", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "talk one.mp3" in out and "readme.txt" not in out
    assert "1 media file" in out and str(tmp_path / "week 1") not in out


def test_plan_of_a_folder_without_media(tmp_path, capsys):
    assert main(["plan", str(tmp_path)]) == 0
    assert "0 media files" in capsys.readouterr().out


@pytest.mark.parametrize("kind", ["missing", "file"])
def test_plan_needs_a_folder(tmp_path, capsys, kind):
    target = tmp_path / "x.mp3"
    if kind == "file":
        target.write_bytes(b"")
    assert main(["plan", str(target)]) == 64
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1 and lines[0].startswith("error:")


@pytest.mark.parametrize("arguments", [["plan"], ["nope"]])
def test_wrong_usage_is_one_error_line(arguments, capsys):
    assert main(arguments) == 64
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1 and lines[0].startswith("error:")


def test_names_outside_the_console_code_page_do_not_crash(tmp_path, monkeypatch):
    (tmp_path / "лекция.mp3").write_bytes(b"")
    raw = io.BytesIO()
    console = io.TextIOWrapper(raw, encoding="cp1252")
    monkeypatch.setattr("sys.stdout", console)
    assert main(["plan", str(tmp_path)]) == 0
    console.flush()
    assert rb"\u043b" in raw.getvalue()
