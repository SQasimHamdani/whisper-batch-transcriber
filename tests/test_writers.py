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


def test_vtt_has_a_header_and_dotted_times():
    from whisper_batch_transcriber.writers import to_vtt

    assert to_vtt(SEGMENTS) == (
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.500\nHello there.\n\n"
        "01:01:01.500 --> 01:01:02.000\nSecond line\n"
    )
    assert to_vtt([]) == "WEBVTT\n"


def test_vtt_text_is_made_safe_for_a_cue():
    from whisper_batch_transcriber.writers import to_vtt

    cue = to_vtt([Segment(0, 1, "a --> b <i> & c")]).splitlines()[3]
    assert cue == "a --&gt; b &lt;i&gt; &amp; c"


def test_line_breaks_inside_a_cue_are_collapsed():
    from whisper_batch_transcriber.writers import to_srt, to_vtt

    for render in (to_srt, to_vtt):
        text = render([Segment(0, 1, "one\n\ntwo\r\nthree")])
        assert "one two three" in text


def test_json_holds_the_segments_and_the_full_text():
    import json

    from whisper_batch_transcriber.writers import to_json

    data = json.loads(to_json(SEGMENTS))
    assert data["segments"][1] == {"start": 3661.5, "end": 3662.0, "text": "Second line"}
    assert data["text"] == "Hello there. Second line"
    assert json.loads(to_json([])) == {"segments": [], "text": ""}
    assert "é" in to_json([Segment(0, 1, "café")])  # not escaped
