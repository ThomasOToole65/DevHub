from __future__ import annotations

import difflib
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime

from prompt_toolkit import prompt as pt_prompt
from rich.table import Table

from devhub.config import CONFIG_DIR
from devhub.ui import console, print_error, print_module_header

CRON_NICKNAMES = {"@reboot", "@yearly", "@annually", "@monthly", "@weekly", "@daily", "@midnight", "@hourly"}
CRON_FIELD_RE = re.compile(r"^[\d*,/-]+$")

CRON_HELP = (
    "Schedule examples:\n"
    "  * * * * *      every minute\n"
    "  */5 * * * *    every 5 minutes\n"
    "  0 * * * *      every hour\n"
    "  0 3 * * *      daily at 3am\n"
    "  0 3 * * 0      weekly on Sunday at 3am\n"
    "  0 3 1 * *      monthly on the 1st at 3am\n"
    "  @reboot        run once at startup\n"
)

WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
MONTHS = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
NICKNAME_DESCRIPTIONS = {
    "@reboot": "at reboot",
    "@yearly": "yearly (Jan 1 at midnight)",
    "@annually": "yearly (Jan 1 at midnight)",
    "@monthly": "monthly (1st at midnight)",
    "@weekly": "weekly (Sunday at midnight)",
    "@daily": "daily at midnight",
    "@midnight": "daily at midnight",
    "@hourly": "every hour",
}


@dataclass(frozen=True)
class CronEntry:
    schedule: str
    command: str


@dataclass(frozen=True)
class CronLine:
    """One physical line of the crontab. `entry` is None for comments, blank lines,
    env var assignments, and anything else we don't confidently understand — those
    round-trip via `raw` untouched."""

    raw: str
    entry: CronEntry | None


# --- Parsing / formatting -------------------------------------------------


def _looks_like_cron_fields(fields: list[str]) -> bool:
    return len(fields) == 5 and all(CRON_FIELD_RE.match(f) for f in fields)


def _parse_line(line: str) -> CronLine:
    text = line.strip()

    if not text or text.startswith("#"):
        return CronLine(raw=line, entry=None)

    if text.startswith("@"):
        parts = text.split(None, 1)
        if len(parts) == 2 and parts[0] in CRON_NICKNAMES:
            return CronLine(raw=line, entry=CronEntry(schedule=parts[0], command=parts[1]))
        return CronLine(raw=line, entry=None)

    parts = text.split(None, 5)
    if len(parts) == 6 and _looks_like_cron_fields(parts[:5]):
        schedule = " ".join(parts[:5])
        command = parts[5]
        return CronLine(raw=line, entry=CronEntry(schedule=schedule, command=command))

    return CronLine(raw=line, entry=None)


def _describe_schedule(schedule: str) -> str:
    if schedule in NICKNAME_DESCRIPTIONS:
        return NICKNAME_DESCRIPTIONS[schedule]

    fields = schedule.split()
    if len(fields) != 5:
        return schedule
    minute, hour, day, month, weekday = fields

    if all(f == "*" for f in fields):
        return "every minute"
    if minute.startswith("*/") and (hour, day, month, weekday) == ("*", "*", "*", "*"):
        return f"every {minute[2:]} minutes"
    if minute == "0" and hour.startswith("*/") and (day, month, weekday) == ("*", "*", "*"):
        return f"every {hour[2:]} hours"
    if minute == "0" and hour == "*" and (day, month, weekday) == ("*", "*", "*"):
        return "every hour"
    if minute.isdigit() and hour.isdigit():
        time_str = f"{int(hour):02d}:{int(minute):02d}"
        if (day, month, weekday) == ("*", "*", "*"):
            return f"daily at {time_str}"
        if day == "*" and month == "*" and weekday.isdigit():
            return f"weekly on {WEEKDAYS[int(weekday) % 7]} at {time_str}"
        if day.isdigit() and month == "*" and weekday == "*":
            return f"monthly on day {int(day)} at {time_str}"
        if day.isdigit() and month.isdigit() and weekday == "*":
            month_name = MONTHS[int(month)] if 1 <= int(month) <= 12 else month
            return f"yearly on {month_name} {int(day)} at {time_str}"

    return schedule


def _looks_like_valid_schedule(schedule: str) -> bool:
    return schedule in CRON_NICKNAMES or _looks_like_cron_fields(schedule.split())


def _render_text(lines: list[CronLine]) -> str:
    return "\n".join(line.raw for line in lines) + "\n"


# --- crontab I/O ------------------------------------------------------


def _run_crontab_list() -> tuple[str | None, bool]:
    """Returns (raw_text, ok). raw_text is "" when no crontab exists yet (still ok=True);
    ok=False means a real error occurred and the caller must not proceed to write anything."""
    try:
        result = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=10)
    except FileNotFoundError:
        print_error("crontab command not found. Is cron installed?")
        return None, False
    except subprocess.TimeoutExpired:
        print_error("crontab -l timed out.")
        return None, False

    if result.returncode != 0:
        stderr = result.stderr or ""
        if "no crontab" in stderr.lower():
            return "", True
        print_error(stderr.strip() or "Failed to read crontab.")
        return None, False

    return result.stdout, True


def _read_crontab() -> tuple[list[CronLine], bool]:
    raw, ok = _run_crontab_list()
    if not ok:
        return [], False
    return [_parse_line(line) for line in (raw or "").splitlines()], True


def _prune_backups(keep: int = 10) -> None:
    backups = sorted(CONFIG_DIR.glob("crontab.bak.*"), key=lambda p: p.name)
    for old in backups[:-keep]:
        old.unlink(missing_ok=True)


def _backup_crontab() -> bool:
    raw, ok = _run_crontab_list()
    if not ok:
        return False

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    (CONFIG_DIR / f"crontab.bak.{timestamp}").write_text(raw or "")
    _prune_backups()
    return True


def _write_crontab(new_text: str) -> bool:
    try:
        result = subprocess.run(["crontab", "-"], input=new_text, capture_output=True, text=True, timeout=10)
    except FileNotFoundError:
        print_error("crontab command not found. Is cron installed?")
        return False
    except subprocess.TimeoutExpired:
        print_error("crontab - timed out.")
        return False

    if result.returncode != 0:
        print_error((result.stderr or "").strip() or "Failed to write crontab.")
        return False

    console.print("[green]Crontab updated.[/green]")
    return True


def _confirm_and_write(old_lines: list[CronLine], new_lines: list[CronLine]) -> bool:
    old_text = _render_text(old_lines)
    new_text = _render_text(new_lines)

    diff = list(
        difflib.unified_diff(
            old_text.splitlines(), new_text.splitlines(), fromfile="current crontab", tofile="new crontab", lineterm=""
        )
    )
    if not diff:
        return True
    console.print("\n".join(diff))

    answer = _prompt("Write this crontab? [y/N] ")
    if answer is None or answer.strip().lower() != "y":
        console.print("[dim]Cancelled.[/dim]")
        return False

    if not _backup_crontab():
        print_error("Could not back up the current crontab; aborting write for safety.")
        return False

    return _write_crontab(new_text)


# --- Prompts -----------------------------------------------------------


def _prompt(message: str) -> str | None:
    try:
        return pt_prompt(message)
    except KeyboardInterrupt:
        return ""
    except EOFError:
        return None


def _prompt_schedule_and_command(current: CronEntry | None = None) -> CronEntry | None:
    console.print(CRON_HELP)

    default_schedule = current.schedule if current else ""
    suffix = f" [{default_schedule}]" if default_schedule else ""
    schedule = _prompt(f"schedule{suffix}: ")
    if schedule is None:
        return None
    schedule = schedule.strip() or default_schedule
    if not _looks_like_valid_schedule(schedule):
        print_error(f"Invalid schedule: {schedule!r} (expected 5 fields or a @nickname)")
        return None

    default_command = current.command if current else ""
    suffix = f" [{default_command}]" if default_command else ""
    command = _prompt(f"command{suffix}: ")
    if command is None:
        return None
    command = command.strip() or default_command
    if not command:
        print_error("Command cannot be empty.")
        return None

    return CronEntry(schedule=schedule, command=command)


# --- Entry mutations -----------------------------------------------------


def _add_entry(lines: list[CronLine]) -> list[CronLine]:
    entry = _prompt_schedule_and_command()
    if entry is None:
        return lines

    new_lines = [*lines, CronLine(raw=f"{entry.schedule} {entry.command}", entry=entry)]
    return new_lines if _confirm_and_write(lines, new_lines) else lines


def _edit_entry(lines: list[CronLine], position: int) -> list[CronLine]:
    current = lines[position].entry
    assert current is not None

    entry = _prompt_schedule_and_command(current)
    if entry is None:
        return lines

    new_lines = list(lines)
    new_lines[position] = CronLine(raw=f"{entry.schedule} {entry.command}", entry=entry)
    return new_lines if _confirm_and_write(lines, new_lines) else lines


def _remove_entry(lines: list[CronLine], position: int) -> list[CronLine]:
    new_lines = [line for i, line in enumerate(lines) if i != position]
    return new_lines if _confirm_and_write(lines, new_lines) else lines


def _entry_action_menu(lines: list[CronLine], position: int) -> list[CronLine]:
    entry = lines[position].entry
    assert entry is not None
    console.print(f"[bold]{entry.schedule}[/bold]  {entry.command}")

    while True:
        console.print("[1] edit  [2] remove   /back")
        choice = _prompt("action > ")
        if choice is None or choice == "/back":
            return lines
        if choice == "1":
            return _edit_entry(lines, position)
        if choice == "2":
            return _remove_entry(lines, position)
        if choice:
            print_error(f"Invalid selection: {choice}")


# --- Top-level menu -----------------------------------------------------


def _render_entries(entries: list[tuple[int, CronEntry]]) -> None:
    if not entries:
        console.print("[dim]No crontab entries.[/dim]")
        return

    table = Table(title="Crontab")
    table.add_column("#", justify="right", style="bold cyan")
    table.add_column("Schedule", style="bold")
    table.add_column("Command")

    for display_index, (_, entry) in enumerate(entries, start=1):
        table.add_row(str(display_index), _describe_schedule(entry.schedule), entry.command)

    console.print(table)


def run() -> None:
    print_module_header("Cron")

    lines, ok = _read_crontab()
    if not ok:
        return

    while True:
        entries = [(i, line.entry) for i, line in enumerate(lines) if line.entry is not None]
        _render_entries(entries)

        console.print("[a] add   entry # to edit/remove   /back")
        choice = _prompt("cron > ")
        if choice is None or choice == "/back":
            return
        if not choice:
            continue

        if choice == "a":
            lines = _add_entry(lines)
        elif choice.isdigit() and 1 <= int(choice) <= len(entries):
            position, _entry = entries[int(choice) - 1]
            lines = _entry_action_menu(lines, position)
        else:
            print_error(f"Invalid selection: {choice}")
