"""Turn transcript segments into text and subtitles, and write files safely."""
import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


def _one_line(text: str) -> str:
    """A cue ends at a blank line, so line breaks inside it become spaces."""
    return " ".join(text.split())


def to_txt(segments: list[Segment]) -> str:
    return "".join(segment.text.strip() + "\n" for segment in segments)


def _timestamp(seconds: float) -> str:
    millis = round(seconds * 1000)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    return f"{hours:02d}:{minutes:02d}:{millis // 1000:02d},{millis % 1000:03d}"


def to_srt(segments: list[Segment]) -> str:
    cues = [
        f"{number}\n{_timestamp(s.start)} --> {_timestamp(s.end)}\n{_one_line(s.text)}\n"
        for number, s in enumerate(segments, start=1)
    ]
    return "\n".join(cues)


def _vtt_text(text: str) -> str:
    # "&", "<" and ">" are markup in WebVTT; escaping ">" also removes any "-->" from the text.
    return _one_line(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def to_vtt(segments: list[Segment]) -> str:
    cues = [
        f"{_timestamp(s.start).replace(',', '.')} --> {_timestamp(s.end).replace(',', '.')}\n"
        f"{_vtt_text(s.text)}\n"
        for s in segments
    ]
    return "\n".join(["WEBVTT\n"] + cues)


def to_json(segments: list[Segment]) -> str:
    data = {
        "segments": [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments],
        "text": " ".join(s.text.strip() for s in segments),
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def write_atomic(path: Path, text: str) -> None:
    """Write ``text`` so that ``path`` is either the old file or the complete new one."""
    temporary = path.with_name("." + path.name + ".tmp")
    try:
        with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
