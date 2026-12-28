"""Command-line entry point."""
import argparse
import sys
from pathlib import Path

from . import __version__
from .plan import StateError, build_plan
from .engine import MODELS
from .runner import RENDERERS, EngineError, check_outputs, run

FORMATS = tuple(RENDERERS)

USAGE_ERROR = 64


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


def _parser():
    parser = _Parser(
        prog="wbt",
        description="Batch transcribe a folder of audio and video files, locally.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    commands = parser.add_subparsers(dest="command")
    for name, help_text in (("plan", "list the media files found; changes nothing"), ("run", "transcribe what is not done")):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("folder", type=Path)
        sub.add_argument("--formats", default="txt,srt", help="comma-separated: " + ", ".join(FORMATS))
        sub.add_argument("--out", type=Path, help="mirror the folder tree here instead of writing beside the files")
        sub.add_argument("--force", action="store_true", help="overwrite output files wbt did not write")
        if name == "run":
            sub.add_argument("--model", default="small", help="one of: " + ", ".join(MODELS) + " (default small)")
            sub.add_argument("--language", help="spoken language code, such as en (default: detect)")
    return parser


def _fail(message):
    print(f"error: {message}", file=sys.stderr)
    return USAGE_ERROR


def _printable_output():
    """File names can hold characters the console cannot show: escape them instead of crashing."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")


def main(argv=None, engine_factory=None):
    _printable_output()
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError as problem:
        return _fail(problem)
    if args.command not in ("plan", "run"):
        parser.print_help()
        return 0
    if not args.folder.is_dir():
        return _fail(f"not a folder: {args.folder}")
    if args.command == "run":
        if args.model not in MODELS:
            return _fail(f"unknown model {args.model!r}; choose from {', '.join(MODELS)}")
        if args.language is not None and not args.language.strip():
            return _fail("--language needs a language code such as en")
    formats = list(dict.fromkeys(name.strip() for name in args.formats.split(",") if name.strip()))
    unknown = [name for name in formats if name not in FORMATS]
    if unknown or not formats:
        return _fail(f"unknown format {', '.join(unknown) or repr(args.formats)}; choose from {', '.join(FORMATS)}")

    def unreadable(problem):
        print(f"warning: could not read {problem.filename}: {problem.strerror}", file=sys.stderr)

    try:
        items = build_plan(args.folder, args.out, formats, args.force, on_error=unreadable)
    except StateError as problem:
        return _fail(problem)
    if args.command == "run":
        return _run(args, items, engine_factory)
    for item in items:
        print(f"{item.rel}  [{item.status}{': ' + item.note if item.note else ''}]")
    counts = {status: sum(item.status == status for item in items) for status in ("to do", "done", "blocked")}
    print(
        f"{len(items)} media file{'' if len(items) == 1 else 's'} found: "
        f"{counts['to do']} to do, {counts['done']} done, {counts['blocked']} blocked"
    )
    return 0


def _run(args, items, engine_factory):
    language = args.language.strip().lower() if args.language else None
    problem = check_outputs(items)
    if problem:
        return _fail(problem)
    try:
        if not any(item.status == "to do" for item in items):
            engine = None  # nothing to transcribe: do not load a model
        elif engine_factory is not None:
            engine = engine_factory(args.model, language)
        else:
            from .engine import FasterWhisperEngine

            engine = FasterWhisperEngine(args.model, language)
    except ValueError as problem:
        return _fail(problem)
    try:
        summary = run(items, engine, lambda message: print(message, file=sys.stderr))
    except KeyboardInterrupt:
        print("stopped: run the same command again to continue; finished files are kept", file=sys.stderr)
        return 130
    except EngineError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    for rel, reason in summary.failed:
        print(f"failed: {rel}: {reason}", file=sys.stderr)
    blocked = [item for item in items if item.status == "blocked"]
    for item in blocked:
        print(f"blocked: {item.rel}: {item.note}", file=sys.stderr)
    if blocked:
        print("blocked files are left alone; use --force to overwrite them", file=sys.stderr)
    print(
        f"{len(summary.done)} done, {len(summary.skipped)} skipped, "
        f"{len(summary.blocked)} blocked, {len(summary.failed)} failed"
    )
    if summary.empty:
        print(f"{len(summary.empty)} had no speech found: {', '.join(summary.empty)}")
    return 1 if summary.failed else 0
