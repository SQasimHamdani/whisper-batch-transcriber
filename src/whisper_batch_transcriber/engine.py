"""The real transcriber, built on faster-whisper. Imported only when a run needs it."""
from pathlib import Path

from .runner import EngineError
from .writers import Segment

# Every size here is published as MIT-licensed CTranslate2 weights by the faster-whisper authors.
MODELS = ("tiny", "tiny.en", "base", "base.en", "small", "small.en", "medium", "medium.en", "large-v3")


def _check_language(language: str | None) -> None:
    if language is None:
        return
    try:
        from faster_whisper.tokenizer import _LANGUAGE_CODES as known
    except ImportError:
        return  # cannot check here; faster-whisper will complain per file
    if language not in known:
        raise ValueError(f"unknown language {language!r}; use a code such as en, de or fr")


class FasterWhisperEngine:
    """Runs on the CPU with 8-bit weights. The model is loaded on first use."""

    def __init__(self, model: str = "small", language: str | None = None) -> None:
        _check_language(language)
        self.model_name = model
        self.language = language
        self._model = None

    def _load(self):
        try:
            from faster_whisper import WhisperModel

            def make(local_only: bool):
                return WhisperModel(
                    self.model_name, device="cpu", compute_type="int8", local_files_only=local_only
                )

            try:
                # A model that is already on disk is used without any network request.
                return make(True)
            except Exception:
                return make(False)  # not downloaded yet: this is the one time we go online
        except Exception as problem:
            raise EngineError(f"could not load the model {self.model_name!r}: {problem}") from None

    def transcribe(self, path: Path) -> list[Segment]:
        if self._model is None:
            self._model = self._load()
        segments, _ = self._model.transcribe(str(path), language=self.language)
        return [Segment(s.start, s.end, s.text) for s in segments]
