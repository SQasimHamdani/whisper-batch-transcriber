import json

import pytest

from whisper_batch_transcriber.plan import STATE_NAME, StateError, build_plan, mark_done, output_paths

FORMATS = ("txt", "srt")


def media(root, name="talk.mp3", data=b"audio"):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def finish(root, source, out=None):
    outputs = output_paths(source, root, out, FORMATS)
    for path in outputs.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    mark_done(root, out, source, outputs)
    return outputs


def statuses(root, out=None, force=False):
    return {item.rel: item.status for item in build_plan(root, out, FORMATS, force)}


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


def test_a_changed_source_is_to_do_again(tmp_path):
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


def test_state_lives_in_the_output_folder(tmp_path):
    source = media(tmp_path)
    out = tmp_path / "text"
    finish(tmp_path, source, out)
    assert (out / STATE_NAME).is_file() and not (tmp_path / STATE_NAME).exists()
    assert statuses(tmp_path, out) == {"talk.mp3": "done"}


@pytest.mark.parametrize("content", ["{broken", '{"version": 99, "files": {}}', "[]"])
def test_a_damaged_state_file_is_an_error_and_is_left_alone(tmp_path, content):
    media(tmp_path)
    (tmp_path / STATE_NAME).write_text(content, encoding="utf-8")
    with pytest.raises(StateError):
        build_plan(tmp_path, None, FORMATS, False)
    assert (tmp_path / STATE_NAME).read_text(encoding="utf-8") == content


def test_state_file_records_size_and_time_but_not_the_folder_path(tmp_path):
    finish(tmp_path, media(tmp_path))
    text = (tmp_path / STATE_NAME).read_text(encoding="utf-8")
    record = json.loads(text)["files"]["talk.mp3"]
    assert record["size"] == 5 and "mtime_ns" in record
    assert str(tmp_path) not in text
