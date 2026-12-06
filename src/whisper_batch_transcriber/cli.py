"""Command-line entry point."""
import argparse
import sys
from pathlib import Path

from . import __version__
from .discover import find_media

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
    files = find_media(args.folder)
    for path in files:
        print(path.relative_to(args.folder).as_posix())
    print(f"{len(files)} media file{'' if len(files) == 1 else 's'} found")
    return 0
