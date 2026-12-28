"""Transcribe what is to do, one file at a time, so that stopping at any moment is safe."""
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol

from .plan import STATE_NAME, Item, adopt, mark_done, mark_started
from .writers import Segment, to_json, to_srt, to_txt, to_vtt, write_atomic

RENDERERS = {"txt": to_txt, "srt": to_srt, "vtt": to_vtt, "json": to_json}


class EngineError(Exception):
    """The engine cannot work at all (for example the model cannot be loaded): stop the run."""


class Engine(Protocol):
    def transcribe(self, path: Path) -> list[Segment]: ...


@dataclass
class Summary:
    done: list[str] = field(default_factory=list)
    empty: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)


def check_outputs(items: list[Item]) -> str | None:
    """Before any time is spent: can every output of the files to do be created? Returns the first problem."""
    for item in items:
        if item.status != "to do":
            continue
        paths = list(item.outputs.values())
        paths.append(paths[0].parent / STATE_NAME)
        for path in paths:
            temporary = path.with_name("." + path.name + ".tmp")
            try:
                if path.is_dir():
                    return f"cannot write {path}: it is a folder"
                path.parent.mkdir(parents=True, exist_ok=True)
                with open(temporary, "w", encoding="utf-8"):
                    pass
            except OSError as problem:
                return f"cannot write {path}: {problem.strerror or problem}"
            finally:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass  # the folder itself is the problem, and has been reported
    return None


def run(
    items: list[Item],
    engine: Engine,
    progress: Callable[[str], None] | None = None,
) -> Summary:
    """Run every item that is to do. A failing file is recorded and the rest carry on.

    KeyboardInterrupt and EngineError propagate; nothing half-written is left behind.
    """
    say = progress or (lambda message: None)
    summary = Summary()
    adopt(items)
    todo = [item for item in items if item.status == "to do"]
    summary.skipped = [item.rel for item in items if item.status == "done"]
    summary.blocked = [item.rel for item in items if item.status == "blocked"]
    for number, item in enumerate(todo, start=1):
        label = f"[{number}/{len(todo)}] {item.rel}"
        say(f"{label} ...")
        started = time.perf_counter()
        try:
            segments = engine.transcribe(item.source)
            # Recorded first, so a crash between the outputs and the end never leaves files that
            # look foreign on the next run.
            mark_started(item.source, item.outputs)
            for fmt, path in item.outputs.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                write_atomic(path, RENDERERS[fmt](segments))
            mark_done(item.source, item.outputs)
        except (KeyboardInterrupt, EngineError):
            raise
        except Exception as problem:
            reason = " ".join(str(problem).split())[:300] or type(problem).__name__
            summary.failed.append((item.rel, reason))
            say(f"{label} failed: {reason}")
            continue
        summary.done.append(item.rel)
        if not segments:
            summary.empty.append(item.rel)
        say(f"{label} done in {time.perf_counter() - started:.1f} s")
    return summary
