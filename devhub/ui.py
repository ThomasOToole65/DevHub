from __future__ import annotations

from rich.console import Console
from rich.panel import Panel

from devhub import __version__

console = Console()


def print_banner() -> None:
    console.print(
        Panel.fit(
            f"[bold cyan]DevHub[/bold cyan] [dim]v{__version__}[/dim]\n"
            "Type [bold]/help[/bold] for commands, [bold]/quit[/bold] to exit.",
            border_style="cyan",
        )
    )


def print_error(message: str) -> None:
    console.print(f"[red]{message}[/red]")
