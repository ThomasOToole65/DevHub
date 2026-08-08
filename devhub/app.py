from __future__ import annotations

import argparse
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.formatted_text import ANSI
from prompt_toolkit.history import FileHistory

from devhub import __version__
from devhub.config import load_config
from devhub.router import COMMANDS, QuitRequested, dispatch
from devhub.ui import console, print_banner

HISTORY_PATH = Path.home() / ".config" / "devhub" / "history"


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="devhub", description="Personal command center console.")
    parser.add_argument("--version", action="version", version=f"devhub {__version__}")
    return parser


def main(argv: list[str] | None = None) -> None:
    _build_arg_parser().parse_args(argv)

    cfg = load_config()

    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    completer = WordCompleter(list(COMMANDS.keys()), ignore_case=True, WORD=True)
    session: PromptSession[str] = PromptSession(
        history=FileHistory(str(HISTORY_PATH)),
        completer=completer,
    )

    print_banner()

    while True:
        try:
            line = session.prompt(ANSI(f"\x1b[1;36m{cfg.ui.prompt_style}\x1b[0m"))
        except KeyboardInterrupt:
            continue
        except EOFError:
            break

        try:
            dispatch(line)
        except QuitRequested:
            break

    console.print("[dim]Goodbye.[/dim]")
