import pytest

from whisper_batch_transcriber.plan import STATE_NAME, build_plan, mark_started, output_paths
from whisper_batch_transcriber.runner import run
from whisper_batch_transcriber.writers import Segment

FORMATS = ("txt", "srt")


class FakeEngine:
    def __init__(self, fail=(), interrupt=(), empty=()):
        self.calls, self.fail, self.interrupt, self.empty = [], set(fail), set(interrupt), set(empty)

    def transcribe(self, path):
        self.calls.append(path.name)
        if path.name in self.interrupt:
            raise KeyboardInterrupt
        if path.name in self.fail:
            raise RuntimeError("cannot decode this file")
        if path.name in self.empty:
            return []
        return [Segment(0.0, 1.5, f"words from {path.name} é")]


def folder(tmp_path, *names):
    for name in names:
        (tmp_path / name).write_bytes(name.encode())
    return tmp_path


def go(root, engine, out=None, force=False, messages=None):
    items = build_plan(root, out, FORMATS, force)
    return run(items, engine, messages.append if messages is not None else None)


def test_a_run_writes_every_output_and_a_rerun_does_nothing(tmp_path):
    folder(tmp_path, "a.mp3", "b.wav")
    engine = FakeEngine()
    summary = go(tmp_path, engine)
    assert summary.done == ["a.mp3", "b.wav"] and not summary.failed
    assert (tmp_path / "a.mp3.txt").read_text(encoding="utf-8") == "words from a.mp3 é\n"
    assert (tmp_path / "b.wav.srt").read_text(encoding="utf-8").startswith("1\n00:00:00,000 --> 00:00:01,500")
    assert go(tmp_path, engine).done == [] and engine.calls == ["a.mp3", "b.wav"]


def test_one_failing_file_does_not_stop_the_rest(tmp_path):
    folder(tmp_path, "a.mp3", "b.mp3", "c.mp3")
    summary = go(tmp_path, FakeEngine(fail={"b.mp3"}))
    assert summary.done == ["a.mp3", "c.mp3"]
    assert summary.failed == [("b.mp3", "cannot decode this file")]
    assert not (tmp_path / "b.mp3.txt").exists() and not (tmp_path / "b.mp3.srt").exists()
    # the failed file is tried again next time
    assert go(tmp_path, FakeEngine()).done == ["b.mp3"]


def test_stopping_leaves_no_partial_output_and_the_rerun_finishes(tmp_path):
    folder(tmp_path, "a.mp3", "b.mp3", "c.mp3")
    with pytest.raises(KeyboardInterrupt):
        go(tmp_path, FakeEngine(interrupt={"b.mp3"}))
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [".wbt-state.json", "a.mp3", "a.mp3.srt", "a.mp3.txt", "b.mp3", "c.mp3"]
    )
    engine = FakeEngine()
    assert go(tmp_path, engine).done == ["b.mp3", "c.mp3"] and engine.calls == ["b.mp3", "c.mp3"]


def test_an_empty_transcript_is_recorded_as_done_and_counted(tmp_path):
    folder(tmp_path, "quiet.mp3")
    summary = go(tmp_path, FakeEngine(empty={"quiet.mp3"}))
    assert summary.done == ["quiet.mp3"] and summary.empty == ["quiet.mp3"]
    assert (tmp_path / "quiet.mp3.txt").read_text(encoding="utf-8") == ""
    assert go(tmp_path, FakeEngine()).done == []


def test_blocked_files_are_left_alone_and_counted(tmp_path):
    folder(tmp_path, "a.mp3")
    (tmp_path / "a.mp3.txt").write_text("mine", encoding="utf-8")
    engine = FakeEngine()
    summary = go(tmp_path, engine)
    assert summary.blocked == ["a.mp3"] and engine.calls == []
    assert (tmp_path / "a.mp3.txt").read_text(encoding="utf-8") == "mine"
    assert go(tmp_path, engine, force=True).done == ["a.mp3"]


def test_a_crash_after_writing_does_not_turn_our_own_file_into_a_blocked_one(tmp_path):
    source = folder(tmp_path, "a.mp3") / "a.mp3"
    outputs = output_paths(source, tmp_path, None, FORMATS)
    mark_started(source, outputs)  # recorded before any output is written
    outputs["txt"].write_text("half of the job", encoding="utf-8")  # then the program died
    assert [item.status for item in build_plan(tmp_path, None, FORMATS, False)] == ["to do"]
    assert go(tmp_path, FakeEngine()).done == ["a.mp3"]


def test_out_folder_mirrors_the_tree_and_holds_the_state(tmp_path):
    folder(tmp_path, "a.mp3")
    out = tmp_path / "text"
    assert go(tmp_path, FakeEngine(), out=out).done == ["a.mp3"]
    assert (out / "a.mp3.txt").is_file() and (out / STATE_NAME).is_file()
    assert not (tmp_path / "a.mp3.txt").exists()


def test_progress_messages_name_each_file(tmp_path):
    folder(tmp_path, "a.mp3", "b.mp3")
    messages = []
    go(tmp_path, FakeEngine(fail={"b.mp3"}), messages=messages)
    assert messages[0].startswith("[1/2] a.mp3") and "failed" in messages[-1]


def test_a_model_that_cannot_load_stops_the_run_instead_of_failing_every_file(tmp_path):
    from whisper_batch_transcriber.runner import EngineError

    class Broken:
        calls = 0

        def transcribe(self, path):
            Broken.calls += 1
            raise EngineError("could not load the model: no network")

    folder(tmp_path, "a.mp3", "b.mp3")
    with pytest.raises(EngineError):
        go(tmp_path, Broken())
    assert Broken.calls == 1 and not (tmp_path / STATE_NAME).exists()


def test_every_format_is_written_and_recorded(tmp_path):
    folder(tmp_path, "a.mp3")
    formats = ("txt", "srt", "vtt", "json")
    items = build_plan(tmp_path, None, formats, False)
    assert run(items, FakeEngine()).done == ["a.mp3"]
    assert sorted(p.name for p in tmp_path.glob("a.mp3.*")) == [
        "a.mp3.json", "a.mp3.srt", "a.mp3.txt", "a.mp3.vtt"
    ]
    assert [i.status for i in build_plan(tmp_path, None, formats, False)] == ["done"]


def test_a_very_long_error_is_cut_to_one_short_line(tmp_path):
    class Wordy:
        def transcribe(self, path):
            raise RuntimeError("bad language\n" + "code, " * 200)

    folder(tmp_path, "a.mp3")
    reason = go(tmp_path, Wordy()).failed[0][1]
    assert "\n" not in reason and len(reason) <= 300


def test_a_finished_file_in_a_moved_folder_is_adopted_and_follows_later_edits(tmp_path):
    from whisper_batch_transcriber.plan import mark_done

    root = tmp_path / "recordings"
    source = root / "talk.mp3"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"audio")
    outputs = output_paths(source, root, None, FORMATS)
    mark_started(source, outputs)
    for path in outputs.values():
        path.write_text("transcript", encoding="utf-8")
    mark_done(source, outputs)
    moved = root.rename(tmp_path / "archive")
    engine = FakeEngine()
    assert run(build_plan(moved, None, FORMATS, False), engine).skipped == ["talk.mp3"]
    assert engine.calls == []
    (moved / "talk.mp3").write_bytes(b"the recording was replaced by a longer one")
    assert [(i.rel, i.status) for i in build_plan(moved, None, FORMATS, False)] == [("talk.mp3", "to do")]
