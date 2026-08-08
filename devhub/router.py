from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from devhub.config import open_in_editor
from devhub.modules import cron, docker, scripts
from devhub.shortcut import setup_shortcut
from devhub.ui import console, print_error


class QuitRequested(Exception):
    """Raised by a command handler to signal the REPL should exit."""


@dataclass(frozen=True)
class Command:
    name: str
    description: str
    handler: Callable[[list[str]], None]


def _help(args: list[str]) -> None:
    for command in COMMANDS.values():
        console.print(f"  [bold cyan]{command.name:<10}[/bold cyan] {command.description}")


def _quit(args: list[str]) -> None:
    raise QuitRequested


COMMANDS: dict[str, Command] = {
    "/help": Command("/help", "List available commands", _help),
    "/scripts": Command("/scripts", "Run Python scripts", lambda args: scripts.run()),
    "/docker": Command("/docker", "Manage Docker containers and images", lambda args: docker.run()),
    "/cron": Command("/cron", "View and edit crontab entries", lambda args: cron.run()),
    "/config": Command("/config", "Edit the DevHub config file", lambda args: open_in_editor()),
    "/clear": Command("/clear", "Clear the terminal", lambda args: console.clear()),
    "/setup-shortcut": Command(
        "/setup-shortcut", "Create a KDE launcher and Ctrl+Alt+X shortcut", lambda args: setup_shortcut()
    ),
    "/quit": Command("/quit", "Exit DevHub", _quit),
}


def dispatch(line: str) -> None:
    line = line.strip()
    if not line:
        return

    name, *args = line.split()
    command = COMMANDS.get(name)
    if command is None:
        print_error(f"Unknown command: {name}. Type /help for a list of commands.")
        return

    command.handler(args)
