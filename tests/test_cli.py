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


def test_plan_shows_the_status_of_each_file_and_a_summary(tmp_path, capsys):
    (tmp_path / "a.mp3").write_bytes(b"1")
    (tmp_path / "b.mp3").write_bytes(b"2")
    (tmp_path / "b.mp3.txt").write_text("not ours", encoding="utf-8")
    assert main(["plan", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "a.mp3  [to do]" in out and "b.mp3  [blocked" in out
    assert "2 media files found: 1 to do, 0 done, 1 blocked" in out


def test_plan_accepts_formats_and_out(tmp_path, capsys):
    (tmp_path / "a.mp3").write_bytes(b"1")
    assert main(["plan", str(tmp_path), "--formats", "txt", "--out", str(tmp_path / "o")]) == 0
    assert not (tmp_path / "o").exists()  # planning changes nothing


@pytest.mark.parametrize("flag", [["--formats", "doc"], ["--formats", ""]])
def test_unknown_formats_are_rejected(tmp_path, capsys, flag):
    assert main(["plan", str(tmp_path), *flag]) == 64
    assert capsys.readouterr().err.startswith("error:")


def test_plan_reports_a_damaged_state_file(tmp_path, capsys):
    (tmp_path / "a.mp3").write_bytes(b"1")
    (tmp_path / ".wbt-state.json").write_text("{broken", encoding="utf-8")
    assert main(["plan", str(tmp_path)]) == 64
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1 and "state file" in lines[0]


def test_unreadable_folders_are_reported_not_skipped(tmp_path, capsys, monkeypatch):
    import os

    real = os.walk

    def walk(top, onerror=None, **kwargs):
        if onerror:
            onerror(PermissionError(13, "Permission denied", str(tmp_path / "private")))
        return real(top, onerror=onerror, **kwargs)

    monkeypatch.setattr("os.walk", walk)
    assert main(["plan", str(tmp_path)]) == 0
    assert "could not read" in capsys.readouterr().err
