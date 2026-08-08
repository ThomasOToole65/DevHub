from __future__ import annotations

from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory

from devhub.config import load_config
from devhub.router import QuitRequested, dispatch
from devhub.ui import console, print_banner

HISTORY_PATH = Path.home() / ".config" / "devhub" / "history"


def main() -> None:
    cfg = load_config()

    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    session: PromptSession[str] = PromptSession(history=FileHistory(str(HISTORY_PATH)))

    print_banner()

    while True:
        try:
            line = session.prompt(cfg.ui.prompt_style)
        except KeyboardInterrupt:
            continue
        except EOFError:
            break

        try:
            dispatch(line)
        except QuitRequested:
            break

    console.print("[dim]Goodbye.[/dim]")
