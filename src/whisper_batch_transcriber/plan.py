"""What is done, what is to do, and what must not be touched. Planning never writes anything."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .discover import find_media
from .writers import write_atomic

STATE_NAME = ".wbt-state.json"
STATE_VERSION = 1


class StateError(Exception):
    pass


@dataclass
class Item:
    source: Path
    rel: str
    outputs: dict[str, Path]
    status: str  # "to do", "done" or "blocked"
    note: str = ""


def output_paths(source: Path, root: Path, out: Path | None, formats) -> dict[str, Path]:
    """Where each output goes: beside the source, or mirrored under ``out``."""
    folder = source.parent if out is None else out / source.parent.relative_to(root)
    return {fmt: folder / f"{source.name}.{fmt}" for fmt in formats}


def _state_path(root: Path, out: Path | None) -> Path:
    return (out or root) / STATE_NAME


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("version") != STATE_VERSION or not isinstance(
            data.get("files"), dict
        ):
            raise ValueError("unexpected contents")
    except (OSError, ValueError) as problem:
        raise StateError(
            f"the state file {path} is damaged ({problem}); fix or delete it to start over"
        ) from None
    return data["files"]


def _stamp(source: Path) -> dict:
    info = source.stat()
    return {"size": info.st_size, "mtime_ns": info.st_mtime_ns}


def build_plan(
    root: Path,
    out: Path | None,
    formats,
    force: bool,
    on_error: Callable[[OSError], None] | None = None,
) -> list[Item]:
    files = _load(_state_path(root, out))
    items = []
    for source in find_media(root, on_error=on_error):
        rel = source.relative_to(root).as_posix()
        outputs = output_paths(source, root, out, formats)
        record = files.get(rel)
        stamp = _stamp(source)
        unchanged = bool(record) and all(record.get(key) == value for key, value in stamp.items())
        if unchanged and all(path.exists() for path in outputs.values()):
            items.append(Item(source, rel, outputs, "done"))
            continue
        ours = set(record["formats"]) if record else set()
        foreign = [path for fmt, path in outputs.items() if path.exists() and fmt not in ours]
        if foreign and not force:
            note = f"{foreign[0].name} exists and was not written by wbt"
            items.append(Item(source, rel, outputs, "blocked", note))
        else:
            items.append(Item(source, rel, outputs, "to do"))
    return items


def mark_done(root: Path, out: Path | None, source: Path, outputs: dict[str, Path]) -> None:
    path = _state_path(root, out)
    files = _load(path)
    rel = source.relative_to(root).as_posix()
    stamp = _stamp(source)
    record = files.get(rel, {})
    unchanged = all(record.get(key) == value for key, value in stamp.items())
    formats = set(outputs) | (set(record.get("formats", [])) if unchanged else set())
    files[rel] = {**stamp, "formats": sorted(formats)}
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps({"version": STATE_VERSION, "files": files}, indent=2) + "\n")


def mark_started(root: Path, out: Path | None, source: Path, outputs: dict[str, Path]) -> None:
    """Claim the outputs before writing them, with a stamp that never matches the source."""
    path = _state_path(root, out)
    files = _load(path)
    rel = source.relative_to(root).as_posix()
    formats = set(outputs) | set(files.get(rel, {}).get("formats", []))
    files[rel] = {"size": -1, "mtime_ns": -1, "formats": sorted(formats)}
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps({"version": STATE_VERSION, "files": files}, indent=2) + "\n")
