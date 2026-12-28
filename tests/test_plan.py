import json

import pytest

from whisper_batch_transcriber.plan import (
    STATE_NAME,
    StateError,
    build_plan,
    mark_done,
    mark_started,
    output_paths,
)

FORMATS = ("txt", "srt")


def media(root, name="talk.mp3", data=b"audio"):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def finish(root, source, out=None, formats=FORMATS):
    outputs = output_paths(source, root, out, formats)
    mark_started(source, outputs)
    for path in outputs.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("transcript", encoding="utf-8")
    mark_done(source, outputs)
    return outputs


def statuses(root, out=None, force=False, formats=FORMATS):
    return {item.rel: item.status for item in build_plan(root, out, formats, force)}


def test_outputs_sit_beside_the_source_keeping_the_extension(tmp_path):
    source = media(tmp_path, "week 1/talk.mp3")
    paths = output_paths(source, tmp_path, None, FORMATS)
    assert paths["txt"] == tmp_path / "week 1" / "talk.mp3.txt"
    assert paths["srt"].name == "talk.mp3.srt"


def test_outputs_are_mirrored_under_out(tmp_path):
    source = media(tmp_path, "week 1/talk.mp3")
    paths = output_paths(source, tmp_path, tmp_path / "text", FORMATS)
    assert paths["txt"] == tmp_path / "text" / "week 1" / "talk.mp3.txt"


def test_a_new_file_is_to_do_and_a_finished_one_is_done(tmp_path):
    source = media(tmp_path)
    assert statuses(tmp_path) == {"talk.mp3": "to do"}
    finish(tmp_path, source)
    assert statuses(tmp_path) == {"talk.mp3": "done"}


def test_a_changed_source_is_to_do_again_and_its_own_outputs_are_replaced(tmp_path):
    source = media(tmp_path)
    finish(tmp_path, source)
    source.write_bytes(b"audio, now longer")
    assert statuses(tmp_path) == {"talk.mp3": "to do"}


def test_a_missing_output_is_to_do_again(tmp_path):
    source = media(tmp_path)
    finish(tmp_path, source)["srt"].unlink()
    assert statuses(tmp_path) == {"talk.mp3": "to do"}


def test_a_file_we_did_not_write_blocks_the_source_until_forced(tmp_path):
    media(tmp_path)
    (tmp_path / "talk.mp3.txt").write_text("mine", encoding="utf-8")
    assert statuses(tmp_path) == {"talk.mp3": "blocked"}
    assert statuses(tmp_path, force=True) == {"talk.mp3": "to do"}


def test_a_new_source_with_your_own_transcript_is_not_mistaken_for_an_old_one(tmp_path):
    source = media(tmp_path)
    finish(tmp_path, source, formats=("txt",))
    source.unlink()
    (tmp_path / "talk.mp3.txt").unlink()
    media(tmp_path, data=b"a different recording")
    (tmp_path / "talk.mp3.txt").write_text("my own notes", encoding="utf-8")
    assert statuses(tmp_path, formats=("txt",)) == {"talk.mp3": "blocked"}


def test_a_transcript_you_corrected_by_hand_is_never_replaced(tmp_path):
    source = media(tmp_path)
    outputs = finish(tmp_path, source)
    outputs["txt"].write_text("transcript, with my corrections added", encoding="utf-8")
    assert statuses(tmp_path) == {"talk.mp3": "blocked"}
    source.write_bytes(b"audio, now longer")
    assert statuses(tmp_path) == {"talk.mp3": "blocked"}


def test_two_input_folders_cannot_share_one_out_folder_silently(tmp_path):
    first, second, out = tmp_path / "A", tmp_path / "B", tmp_path / "T"
    finish(first, media(first, "x.mp3"), out)
    media(second, "x.mp3", b"another recording")
    assert statuses(second, out) == {"x.mp3": "blocked"}
    assert statuses(first, out) == {"x.mp3": "done"}


def test_outputs_written_for_other_formats_are_still_ours_later(tmp_path):
    source = media(tmp_path)
    finish(tmp_path, source, formats=("txt",))
    finish(tmp_path, source, formats=("srt",))
    source.write_bytes(b"audio, now longer")
    assert statuses(tmp_path) == {"talk.mp3": "to do"}


def test_running_on_a_subfolder_then_its_parent_recognises_the_outputs(tmp_path):
    sub = tmp_path / "rec" / "sub"
    finish(sub, media(sub, "a.mp3"))
    assert statuses(tmp_path / "rec") == {"sub/a.mp3": "done"}


def test_a_run_that_died_after_claiming_the_outputs_is_to_do_not_blocked(tmp_path):
    source = media(tmp_path)
    outputs = output_paths(source, tmp_path, None, FORMATS)
    mark_started(source, outputs)
    outputs["txt"].write_text("half of the job", encoding="utf-8")
    assert statuses(tmp_path) == {"talk.mp3": "to do"}


def test_state_lives_beside_the_outputs_and_keys_ignore_case(tmp_path):
    source = media(tmp_path, "Talk.MP3")
    out = tmp_path / "text"
    finish(tmp_path, source, out)
    state = out / STATE_NAME
    assert state.is_file() and not (tmp_path / STATE_NAME).exists()
    assert set(json.loads(state.read_text(encoding="utf-8"))["outputs"]) == {"talk.mp3.txt", "talk.mp3.srt"}
    assert statuses(tmp_path, out) == {"Talk.MP3": "done"}


def test_state_file_does_not_contain_the_folder_path(tmp_path):
    finish(tmp_path, media(tmp_path))
    assert str(tmp_path) not in (tmp_path / STATE_NAME).read_text(encoding="utf-8")


BAD_STATES = [
    "{broken",
    "[]",
    '{"version": 99, "outputs": {}}',
    '{"version": 2, "outputs": []}',
    '{"version": 2, "outputs": {"a.mp3.txt": 5}}',
    '{"version": 2, "outputs": {"a.mp3.txt": {"source": "x"}}}',
    '{"version": 2, "outputs": {"a.mp3.txt": {"source": "x", "size": "big", "mtime_ns": 1, '
    '"source_size": 1, "source_mtime_ns": 1}}}',
]


@pytest.mark.parametrize("content", BAD_STATES)
def test_a_damaged_state_file_is_an_error_and_is_left_alone(tmp_path, content):
    media(tmp_path, "a.mp3")
    (tmp_path / STATE_NAME).write_text(content, encoding="utf-8")
    with pytest.raises(StateError):
        build_plan(tmp_path, None, FORMATS, False)
    assert (tmp_path / STATE_NAME).read_text(encoding="utf-8") == content


def test_a_renamed_folder_keeps_its_finished_files_done(tmp_path):
    root = tmp_path / "recordings"
    finish(root, media(root, "week 1/talk.mp3"))
    finish(root, media(root, "note.wav"))
    moved = root.rename(tmp_path / "lectures")
    assert statuses(moved) == {"note.wav": "done", "week 1/talk.mp3": "done"}


def test_a_moved_folder_keeps_mirrored_outputs_done(tmp_path):
    root, out = tmp_path / "recordings", tmp_path / "text"
    finish(root, media(root, "week 1/talk.mp3"), out=out)
    moved = root.rename(tmp_path / "archive")
    assert statuses(moved, out=out) == {"week 1/talk.mp3": "done"}


def test_a_moved_folder_with_an_edited_source_is_not_trusted(tmp_path):
    root = tmp_path / "recordings"
    finish(root, media(root, "talk.mp3"))
    moved = root.rename(tmp_path / "archive")
    (moved / "talk.mp3").write_bytes(b"a different, longer recording")
    assert statuses(moved) == {"talk.mp3": "blocked"}


def test_another_recording_with_the_same_name_is_still_blocked_in_a_shared_out(tmp_path):
    out = tmp_path / "text"
    first, second = tmp_path / "first", tmp_path / "second"
    finish(first, media(first, "talk.mp3", b"one recording"), out=out)
    media(second, "talk.mp3", b"another recording, longer")
    assert statuses(second, out=out) == {"talk.mp3": "blocked"}
