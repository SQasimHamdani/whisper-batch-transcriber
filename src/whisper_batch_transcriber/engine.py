"""The real transcriber, built on faster-whisper. Imported only when a run needs it."""
from pathlib import Path

from .runner import EngineError
from .writers import Segment

# Every size here is published as MIT-licensed CTranslate2 weights by the faster-whisper authors.
MODELS = ("tiny", "tiny.en", "base", "base.en", "small", "small.en", "medium", "medium.en", "large-v3")


class FasterWhisperEngine:
    """Runs on the CPU with 8-bit weights. The model is loaded on first use."""

    def __init__(self, model: str = "small", language: str | None = None) -> None:
        self.model_name = model
        self.language = language
        self._model = None

    def _load(self):
        try:
            from faster_whisper import WhisperModel

            return WhisperModel(self.model_name, device="cpu", compute_type="int8")
        except Exception as problem:
            raise EngineError(f"could not load the model {self.model_name!r}: {problem}") from None

    def transcribe(self, path: Path) -> list[Segment]:
        if self._model is None:
            self._model = self._load()
        segments, _ = self._model.transcribe(str(path), language=self.language)
        return [Segment(s.start, s.end, s.text) for s in segments]
