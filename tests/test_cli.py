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


class _Fake:
    def __init__(self, model, language):
        self.model, self.language = model, language

    def transcribe(self, path):
        from whisper_batch_transcriber.writers import Segment

        if "bad" in path.name:
            raise RuntimeError("cannot decode")
        return [Segment(0, 1, "hello")]


def test_run_transcribes_and_reports(tmp_path, capsys):
    (tmp_path / "a.mp3").write_bytes(b"1")
    assert main(["run", str(tmp_path), "--model", "tiny", "--language", "en"], engine_factory=_Fake) == 0
    assert (tmp_path / "a.mp3.txt").read_text(encoding="utf-8") == "hello\n"
    assert "1 done, 0 skipped, 0 blocked, 0 failed" in capsys.readouterr().out


def test_run_exits_1_when_a_file_fails(tmp_path, capsys):
    (tmp_path / "bad.mp3").write_bytes(b"1")
    (tmp_path / "ok.mp3").write_bytes(b"2")
    assert main(["run", str(tmp_path)], engine_factory=_Fake) == 1
    captured = capsys.readouterr()
    assert "bad.mp3: cannot decode" in captured.err and "1 done" in captured.out


def test_run_passes_the_chosen_model_and_language(tmp_path):
    seen = []

    def factory(model, language):
        seen.append((model, language))
        return _Fake(model, language)

    (tmp_path / "a.mp3").write_bytes(b"1")
    main(["run", str(tmp_path), "--model", "base", "--language", "de"], engine_factory=factory)
    assert seen == [("base", "de")]


def test_the_model_is_not_loaded_when_there_is_nothing_to_do(tmp_path):
    def factory(model, language):
        raise AssertionError("model loaded for nothing")

    assert main(["run", str(tmp_path)], engine_factory=factory) == 0


@pytest.mark.parametrize("flag", [["--model", "gigantic"], ["--language", ""], ["--formats", "doc"]])
def test_run_rejects_bad_options_in_one_line(tmp_path, capsys, flag):
    assert main(["run", str(tmp_path), *flag], engine_factory=_Fake) == 64
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1 and lines[0].startswith("error:")


def test_stopping_with_ctrl_c_says_how_to_continue(tmp_path, capsys):
    (tmp_path / "a.mp3").write_bytes(b"1")

    class Stopper(_Fake):
        def transcribe(self, path):
            raise KeyboardInterrupt

    assert main(["run", str(tmp_path)], engine_factory=Stopper) == 130
    assert "run the same command again" in capsys.readouterr().err


def test_all_four_formats_are_accepted(tmp_path, capsys):
    (tmp_path / "a.mp3").write_bytes(b"1")
    assert main(["run", str(tmp_path), "--formats", "txt,srt,vtt,json"], engine_factory=_Fake) == 0
    assert (tmp_path / "a.mp3.vtt").read_text(encoding="utf-8").startswith("WEBVTT")
    assert (tmp_path / "a.mp3.json").is_file()


def test_run_says_which_files_are_blocked_and_why(tmp_path, capsys):
    (tmp_path / "a.mp3").write_bytes(b"1")
    (tmp_path / "a.mp3.txt").write_text("mine", encoding="utf-8")
    assert main(["run", str(tmp_path)], engine_factory=_Fake) == 0
    err = capsys.readouterr().err
    assert "blocked: a.mp3: a.mp3.txt exists and was not written by wbt" in err
    assert "--force" in err


def test_a_model_that_cannot_load_exits_1_not_as_a_usage_error(tmp_path, capsys):
    from whisper_batch_transcriber.runner import EngineError

    class Offline(_Fake):
        def transcribe(self, path):
            raise EngineError("could not load the model 'base': no network")

    (tmp_path / "a.mp3").write_bytes(b"1")
    assert main(["run", str(tmp_path), "--model", "base"], engine_factory=Offline) == 1
    assert "error: could not load the model" in capsys.readouterr().err


def test_an_unknown_language_is_one_usage_error_before_any_work(tmp_path, capsys):
    def factory(model, language):
        raise ValueError(f"unknown language {language!r}")

    (tmp_path / "a.mp3").write_bytes(b"1")
    assert main(["run", str(tmp_path), "--language", "xx"], engine_factory=factory) == 64
    assert capsys.readouterr().err.strip().splitlines()[0] == "error: unknown language 'xx'"


def _never_called(calls):
    def factory(model, language):
        calls.append((model, language))
        raise AssertionError("the model must not be loaded")

    return factory


def test_an_out_that_is_a_file_stops_the_run_before_the_model_is_loaded(tmp_path, capsys):
    folder = tmp_path / "recordings"
    folder.mkdir()
    (folder / "talk.mp3").write_bytes(b"audio")
    blocker = tmp_path / "text"
    blocker.write_text("I am a file")
    calls = []
    assert main(["run", str(folder), "--out", str(blocker)], engine_factory=_never_called(calls)) == 64
    captured = capsys.readouterr()
    assert calls == [] and "cannot write" in captured.err and "text" in captured.err
    assert not (folder / "talk.mp3.txt").exists()


def test_an_output_name_that_is_a_folder_stops_the_run_early(tmp_path, capsys):
    folder = tmp_path / "recordings"
    (folder / ".wbt-state.json").mkdir(parents=True)
    (folder / "talk.mp3").write_bytes(b"audio")
    calls = []
    assert main(["run", str(folder)], engine_factory=_never_called(calls)) != 0
    assert calls == []
