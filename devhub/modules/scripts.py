from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from prompt_toolkit import prompt as pt_prompt
from rich.table import Table

from devhub.config import load_config
from devhub.ui import console, print_error, print_module_header


@dataclass(frozen=True)
class ScriptEntry:
    name: str
    path: Path


def _discover_scripts(script_dirs: list[str], aliases: dict[str, str]) -> list[ScriptEntry]:
    found: dict[str, Path] = {}

    for directory in script_dirs:
        dir_path = Path(directory).expanduser()
        if not dir_path.is_dir():
            continue
        for py_file in sorted(dir_path.glob("*.py")):
            found[py_file.stem] = py_file

    for name, path in aliases.items():
        found[name] = Path(path).expanduser()

    return [ScriptEntry(name, path) for name, path in sorted(found.items())]


def _render_table(entries: list[ScriptEntry]) -> None:
    table = Table(title="Scripts")
    table.add_column("#", justify="right", style="bold cyan")
    table.add_column("Name", style="bold")
    table.add_column("Path", style="dim")

    for index, entry in enumerate(entries, start=1):
        table.add_row(str(index), entry.name, str(entry.path))

    console.print(table)


def _run_script(path: Path) -> None:
    if not path.exists():
        print_error(f"Script not found: {path}")
        return
    if not os.access(path, os.R_OK):
        print_error(f"Permission denied: {path}")
        return

    try:
        # No timeout: the script inherits stdio and may run or wait on user input
        # for as long as it needs to; it's not ours to kill.
        result = subprocess.run([sys.executable, str(path)], timeout=None)
    except OSError as exc:
        print_error(f"Failed to run {path}: {exc}")
        return

    console.print(f"[dim]Exited with code {result.returncode}[/dim]")


def run() -> None:
    print_module_header("Scripts")

    cfg = load_config()
    entries = _discover_scripts(cfg.scripts.script_dirs, cfg.scripts.aliases)

    if not entries:
        print_error("No scripts found. Add directories to scripts.script_dirs via /config.")
        return

    while True:
        _render_table(entries)
        try:
            choice = pt_prompt("script # or /back: ").strip()
        except KeyboardInterrupt:
            continue
        except EOFError:
            return

        if choice == "/back":
            return
        if not choice:
            continue
        if not choice.isdigit() or not (1 <= int(choice) <= len(entries)):
            print_error(f"Invalid selection: {choice}")
            continue

        entry = entries[int(choice) - 1]
        _run_script(entry.path)
