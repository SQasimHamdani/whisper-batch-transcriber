"""What is done, what is to do, and what must not be touched. Planning never writes anything.

Ownership rule: an existing output file is "ours" only if the state file next to it records that wbt
wrote it from this very source and the file still has the size and modified time it had then. "This very
source" means the same place, or the same recording found somewhere else (same name, size and modified
time), so renaming or moving the recordings folder does not block finished files. Anything else (your own
file, a file you have edited since, one written from a different source) is never overwritten unless you
pass --force.
"""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .discover import find_media
from .writers import write_atomic

STATE_NAME = ".wbt-state.json"
STATE_VERSION = 2
_NUMBERS = ("size", "mtime_ns", "source_size", "source_mtime_ns")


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


def _source_id(source: Path) -> str:
    """Identifies a source file without storing its path."""
    return hashlib.sha256(str(source.resolve()).casefold().encode("utf-8")).hexdigest()[:16]


def _key(path: Path) -> str:
    return path.name.casefold()


def _from_source(record: dict, source_id: str, source_stamp: tuple[int, int]) -> bool:
    """The record was written from this source: the same place, or the identical file found elsewhere."""
    if record["source"] == source_id:
        return True
    return record.get("pending") is not True and (record["source_size"], record["source_mtime_ns"]) == source_stamp


def _valid(record) -> bool:
    if not isinstance(record, dict) or not isinstance(record.get("source"), str):
        return False
    if record.get("pending") is True:
        return True
    return all(isinstance(record.get(name), int) and not isinstance(record.get(name), bool) for name in _NUMBERS)


def _load(folder: Path) -> dict:
    path = folder / STATE_NAME
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
            raise ValueError("unexpected contents")
        records = data.get("outputs")
        if not isinstance(records, dict) or not all(_valid(record) for record in records.values()):
            raise ValueError("unexpected contents")
    except (OSError, ValueError) as problem:
        raise StateError(
            f"the state file {path} is damaged ({problem}); fix or delete it to start over"
        ) from None
    return records


def _save(folder: Path, records: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"version": STATE_VERSION, "outputs": records}, indent=2, sort_keys=True) + "\n"
    write_atomic(folder / STATE_NAME, text)


def _stamp(path: Path) -> tuple[int, int]:
    info = path.stat()
    return info.st_size, info.st_mtime_ns


def _folder(outputs: dict[str, Path]) -> Path:
    return next(iter(outputs.values())).parent


def build_plan(
    root: Path,
    out: Path | None,
    formats,
    force: bool,
    on_error: Callable[[OSError], None] | None = None,
) -> list[Item]:
    states: dict[Path, dict] = {}
    items = []
    for source in find_media(root, on_error=on_error):
        outputs = output_paths(source, root, out, formats)
        folder = _folder(outputs)
        if folder not in states:
            states[folder] = _load(folder)
        records = states[folder]
        source_id, source_stamp = _source_id(source), _stamp(source)
        foreign, done = [], True
        for path in outputs.values():
            if not path.exists():
                done = False
                continue
            record = records.get(_key(path))
            ours = bool(record) and _from_source(record, source_id, source_stamp) and (
                record.get("pending") is True or (record["size"], record["mtime_ns"]) == _stamp(path)
            )
            if not ours:
                foreign.append(path)
            elif record.get("pending") or (record["source_size"], record["source_mtime_ns"]) != source_stamp:
                done = False
        rel = source.relative_to(root).as_posix()
        if foreign and not force:
            note = f"{foreign[0].name} exists and was not written by wbt"
            items.append(Item(source, rel, outputs, "blocked", note))
        elif done and not foreign:
            items.append(Item(source, rel, outputs, "done"))
        else:
            items.append(Item(source, rel, outputs, "to do"))
    return items


def adopt(items: list[Item]) -> None:
    """Point the records of finished files at where their sources are now (after a folder was moved)."""
    for item in items:
        if item.status != "done":
            continue
        folder = _folder(item.outputs)
        records = _load(folder)
        wanted = _source_id(item.source)
        stale = [key for key in map(_key, item.outputs.values()) if key in records and records[key]["source"] != wanted]
        if stale:
            for key in stale:
                records[key]["source"] = wanted
            _save(folder, records)


def mark_started(source: Path, outputs: dict[str, Path]) -> None:
    """Claim the outputs before writing them, so a crash cannot turn them into foreign files."""
    folder = _folder(outputs)
    records = _load(folder)
    for path in outputs.values():
        records[_key(path)] = {"source": _source_id(source), "pending": True}
    _save(folder, records)


def mark_done(source: Path, outputs: dict[str, Path]) -> None:
    """Record what each output looks like now, and which source it came from."""
    folder = _folder(outputs)
    records = _load(folder)
    source_size, source_mtime = _stamp(source)
    for path in outputs.values():
        size, mtime = _stamp(path)
        records[_key(path)] = {
            "source": _source_id(source),
            "size": size,
            "mtime_ns": mtime,
            "source_size": source_size,
            "source_mtime_ns": source_mtime,
        }
    _save(folder, records)
