import re
import shlex
from pathlib import Path

from whisper_batch_transcriber.cli import _parser

README = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")


def test_every_command_in_the_readme_parses():
    blocks = re.findall(r"^```bash$(.*?)^```", README, flags=re.MULTILINE | re.DOTALL)
    commands = [
        line.split("#")[0].strip()[len("wbt"):]
        for block in blocks for line in block.splitlines() if line.startswith("wbt ")
    ]
    assert len(commands) >= 5
    for command in commands:
        _parser().parse_args(shlex.split(command))
