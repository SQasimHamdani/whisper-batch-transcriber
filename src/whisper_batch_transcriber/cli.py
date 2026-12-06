"""Command-line entry point."""
import argparse
import sys
from pathlib import Path

from . import __version__
from .plan import StateError, build_plan

FORMATS = ("txt", "srt")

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
    plan = commands.add_parser("plan", help="list the media files found; changes nothing")
    plan.add_argument("folder", type=Path)
    plan.add_argument("--formats", default="txt,srt", help="comma-separated: " + ", ".join(FORMATS))
    plan.add_argument("--out", type=Path, help="mirror the folder tree here instead of writing beside the files")
    plan.add_argument("--force", action="store_true", help="overwrite output files wbt did not write")
    return parser


def _fail(message):
    print(f"error: {message}", file=sys.stderr)
    return USAGE_ERROR


def _printable_output():
    """File names can hold characters the console cannot show: escape them instead of crashing."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")


def main(argv=None):
    _printable_output()
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError as problem:
        return _fail(problem)
    if args.command != "plan":
        parser.print_help()
        return 0
    if not args.folder.is_dir():
        return _fail(f"not a folder: {args.folder}")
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
    for item in items:
        print(f"{item.rel}  [{item.status}{': ' + item.note if item.note else ''}]")
    counts = {status: sum(item.status == status for item in items) for status in ("to do", "done", "blocked")}
    print(
        f"{len(items)} media file{'' if len(items) == 1 else 's'} found: "
        f"{counts['to do']} to do, {counts['done']} done, {counts['blocked']} blocked"
    )
    return 0
