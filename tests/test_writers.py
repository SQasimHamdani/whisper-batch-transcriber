from whisper_batch_transcriber.writers import Segment, to_srt, to_txt, write_atomic

SEGMENTS = [Segment(0.0, 2.5, " Hello there. "), Segment(3661.5, 3662.0, "Second line")]


def test_txt_is_one_trimmed_line_per_segment():
    assert to_txt(SEGMENTS) == "Hello there.\nSecond line\n"
    assert to_txt([]) == ""


def test_srt_numbers_cues_and_formats_times_by_hand():
    assert to_srt(SEGMENTS) == (
        "1\n00:00:00,000 --> 00:00:02,500\nHello there.\n\n"
        "2\n01:01:01,500 --> 01:01:02,000\nSecond line\n"
    )
    assert to_srt([]) == ""


def test_srt_rounds_to_the_nearest_millisecond_and_carries_over():
    assert to_srt([Segment(59.9996, 60.0004, "x")]).splitlines()[1] == "00:01:00,000 --> 00:01:00,000"


def test_write_atomic_replaces_the_file_and_leaves_no_temporary(tmp_path):
    target = tmp_path / "a.txt"
    write_atomic(target, "one\n")
    write_atomic(target, "two\n")
    assert target.read_text(encoding="utf-8") == "two\n"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


def test_write_atomic_keeps_the_old_file_when_writing_fails(tmp_path, monkeypatch):
    target = tmp_path / "a.txt"
    target.write_text("old", encoding="utf-8")
    monkeypatch.setattr("os.replace", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    try:
        write_atomic(target, "new")
    except OSError:
        pass
    monkeypatch.undo()
    assert target.read_text(encoding="utf-8") == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]
