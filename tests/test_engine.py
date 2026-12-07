import sys
import types

import pytest

from whisper_batch_transcriber.engine import FasterWhisperEngine
from whisper_batch_transcriber.runner import EngineError


@pytest.fixture
def fake_library(monkeypatch):
    """A stand-in faster_whisper that records how the model is loaded."""
    state = types.SimpleNamespace(loads=[], cached=True, offline=False)

    class WhisperModel:
        def __init__(self, name, device, compute_type, local_files_only=False):
            state.loads.append((name, local_files_only))
            if local_files_only and not state.cached:
                raise OSError("not on disk")
            if not local_files_only and state.offline:
                raise OSError("no network")

        def transcribe(self, path, language=None):
            segment = types.SimpleNamespace(start=0.0, end=1.0, text=" hi ")
            return iter([segment]), None

    module = types.ModuleType("faster_whisper")
    module.WhisperModel = WhisperModel
    tokenizer = types.ModuleType("faster_whisper.tokenizer")
    tokenizer._LANGUAGE_CODES = ("en", "de")
    module.tokenizer = tokenizer
    monkeypatch.setitem(sys.modules, "faster_whisper", module)
    monkeypatch.setitem(sys.modules, "faster_whisper.tokenizer", tokenizer)
    return state


def test_a_model_already_on_disk_is_loaded_without_going_online(fake_library, tmp_path):
    engine = FasterWhisperEngine("tiny")
    assert [s.text for s in engine.transcribe(tmp_path / "a.mp3")] == [" hi "]
    engine.transcribe(tmp_path / "b.mp3")
    assert fake_library.loads == [("tiny", True)]


def test_a_missing_model_is_downloaded_once(fake_library, tmp_path):
    fake_library.cached = False
    FasterWhisperEngine("tiny").transcribe(tmp_path / "a.mp3")
    assert fake_library.loads == [("tiny", True), ("tiny", False)]


def test_a_model_that_cannot_be_fetched_stops_the_run(fake_library, tmp_path):
    fake_library.cached = False
    fake_library.offline = True
    with pytest.raises(EngineError, match="could not load the model 'tiny'"):
        FasterWhisperEngine("tiny").transcribe(tmp_path / "a.mp3")


def test_an_unknown_language_is_rejected_before_any_work(fake_library):
    FasterWhisperEngine("tiny", "de")
    with pytest.raises(ValueError, match="unknown language 'xx'"):
        FasterWhisperEngine("tiny", "xx")
