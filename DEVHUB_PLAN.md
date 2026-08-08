# DevHub - Claude Code Build Plan

A personal command center console application for Fedora/KDE, launched via keyboard shortcut, providing interactive access to Python scripts, Docker management, and cron job control.

## Project Overview

DevHub is an interactive REPL-style console tool. The user presses Ctrl+Alt+X, a Konsole window opens, and they land in a persistent session with slash-commands like `/scripts`, `/docker`, and `/cron`. The tool uses `prompt_toolkit` for input handling and `rich` for display.

## Prerequisites

- Python 3.13 (shipped with Fedora 43, managed by uv)
- uv (install via `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Docker installed and the user added to the `docker` group
- Fedora with KDE Plasma (for the keyboard shortcut)

## Phase 1 - Project Scaffold

Set up the project structure and make it installable.

```
devhub/
    devhub/
        __init__.py
        app.py
        router.py
        modules/
            __init__.py
            scripts.py
            docker.py
            cron.py
        config.py
        ui.py
    pyproject.toml
    uv.lock              # exact pinned versions (commit this)
    .python-version      # pins Python 3.13 (commit this)
    .gitignore           # include .venv/
    README.md
```

Tasks:

1. Run `uv init devhub` and `uv python pin 3.13` to scaffold the project.
2. Add dependencies with `uv add prompt-toolkit rich`.
3. Add the `[project.scripts]` entry point mapping `devhub` to `devhub.app:main` in `pyproject.toml`.
4. Create the module directories and stub files listed above.
5. Create `devhub/__init__.py` with a `__version__` string.
6. Commit both `pyproject.toml` and `uv.lock` to git.
7. Verify the scaffold by running `uv run devhub` and confirming it launches.

Prompt for Claude Code:

> Initialize a Python project called devhub using uv. Run uv init devhub, then uv python pin 3.13. Add prompt-toolkit and rich with uv add. Set the entry point to devhub.app:main in pyproject.toml under [project.scripts]. Create the module directory structure (devhub/modules/ with scripts.py, docker.py, cron.py, plus router.py, config.py, ui.py). Make the main function print "DevHub ready" and exit. Verify it works with uv run devhub. Commit both pyproject.toml and uv.lock.

## Phase 2 - Core REPL Loop

Build the interactive prompt and command router.

Tasks:

1. In `app.py`, create the main REPL loop using `prompt_toolkit.PromptSession`.
2. Display a welcome banner on launch using `rich`.
3. In `router.py`, implement command routing: parse the first word of input as a slash-command and dispatch to the correct module.
4. Handle `/help` (list available commands), `/quit` (exit cleanly), and unknown commands (print an error).
5. Handle Ctrl+C (ignore, stay in loop) and Ctrl+D (exit cleanly).
6. Add command history so the up arrow recalls previous inputs.

Prompt for Claude Code:

> Build the core REPL in devhub/app.py using prompt_toolkit.PromptSession. Add a router in devhub/router.py that dispatches slash-commands (/help, /quit, /scripts, /docker, /cron) to handler functions. /help should list all commands with descriptions. /quit and Ctrl+D should exit cleanly. Ctrl+C should be ignored. Unknown commands should print an error. Use rich for the welcome banner and output formatting. Command history should work via the up arrow.

## Phase 3 - Config System

Create a TOML-based configuration file.

Tasks:

1. On first run, create `~/.config/devhub/config.toml` with sensible defaults.
2. Config should include:
   - `[scripts]` section: `script_dirs` (list of directories to scan for .py files), and an optional `aliases` table mapping friendly names to script paths.
   - `[docker]` section: `default_network`, `compose_dirs` (list of directories containing docker-compose files).
   - `[cron]` section: no config needed initially.
   - `[ui]` section: `prompt_style`, `color_theme`.
3. In `config.py`, load and validate the config at startup. If the file is missing or malformed, print a clear error and create a default.
4. Add a `/config` command that opens the config file in the user's `$EDITOR`.

Prompt for Claude Code:

> Create devhub/config.py that manages a TOML config file at ~/.config/devhub/config.toml. On first run, create the file with default values for scripts.script_dirs, scripts.aliases, docker.default_network, docker.compose_dirs, and ui.prompt_style. Use tomllib (stdlib in Python 3.13) to read it. Add a /config command to router.py that opens the file in $EDITOR (falling back to nano). If the config is missing keys, fill in defaults without overwriting existing values.

## Phase 4 - /scripts Module

Interactive menu for running Python scripts.

Tasks:

1. Scan the directories listed in `config.toml` `scripts.script_dirs` for `.py` files.
2. Merge in any entries from `scripts.aliases`.
3. Display all discovered scripts in a numbered `rich.table.Table` with columns: number, name, path.
4. The user picks a number or types `/back` to return to the main prompt.
5. Run the selected script with `subprocess.run([sys.executable, script_path])`, inheriting stdin/stdout so the script can interact with the user.
6. After the script exits, display the exit code and return to the scripts menu.
7. Handle errors: script not found, permission denied, script crashes.

Prompt for Claude Code:

> Implement devhub/modules/scripts.py. It should scan directories from config scripts.script_dirs for .py files, merge in scripts.aliases, and display them in a rich table with number, name, and path columns. The user selects a script by number or types /back. Run the chosen script with subprocess.run using sys.executable, inheriting stdin and stdout. Display the exit code when it finishes. Handle file-not-found and permission errors gracefully. Wire it into router.py under /scripts.

## Phase 5 - /docker Module

Interactive Docker container and image management.

Tasks:

1. On entering `/docker`, show a submenu: `[1] Running containers`, `[2] All containers`, `[3] Images`, `[4] Compose projects`, `/back`.
2. Running/all containers: run `docker ps` or `docker ps -a`, parse the output, display in a rich table. Allow the user to pick a container by number and then choose an action: start, stop, restart, logs (tail last 50 lines), shell (exec into it with bash).
3. Images: run `docker images`, display in a table. Allow pull, remove, or run (prompt for port mappings and name).
4. Compose projects: scan `config.toml` `docker.compose_dirs` for directories containing `docker-compose.yml` or `compose.yml`. List them, and allow up, down, logs, ps on the selected project.
5. All Docker commands should use `subprocess.run` with proper error handling. If Docker is not running, detect this and print a clear message.

Prompt for Claude Code:

> Implement devhub/modules/docker.py. Show a submenu with options: running containers, all containers, images, compose projects, and /back. For containers, parse docker ps output into a rich table and let the user select one to start/stop/restart/view logs/shell into. For images, parse docker images output and let the user pull/remove/run images. For compose, scan config docker.compose_dirs for compose files, list projects, and allow up/down/logs/ps. Use subprocess.run for all Docker commands. Detect if Docker is not running and show a clear error. Wire into router.py under /docker.

## Phase 6 - /cron Module

View and manage the user's crontab.

Tasks:

1. On entering `/cron`, list current crontab entries in a rich table with columns: number, schedule (human-readable), command.
2. Allow the user to: add a new entry (prompt for schedule and command), edit an existing entry by number, remove an entry by number, or `/back`.
3. For adding/editing, provide a mini-help showing cron syntax examples (e.g., "every 5 minutes", "daily at 3am").
4. Read the crontab with `crontab -l`, modify in memory, write back with `crontab -` piping the new content to stdin.
5. Before writing, show the user what will change and ask for confirmation.
6. Preserve comments in the crontab.
7. Before every write, back up the current crontab to `~/.config/devhub/crontab.bak.<timestamp>` (raw output of `crontab -l`, unparsed). Keep the last 10 backups and prune older ones.

Prompt for Claude Code:

> Implement devhub/modules/cron.py. List the user's crontab entries in a rich table with number, schedule, and command columns. Support adding new entries (prompt for schedule and command with syntax examples), editing by number, and removing by number. Read with subprocess crontab -l, write with crontab - via stdin. Before any write, save the raw current crontab -l output to ~/.config/devhub/crontab.bak.<timestamp> and prune backups older than the 10 most recent. Show a diff before writing and ask for confirmation. Preserve comment lines. Wire into router.py under /cron.

## Phase 7 - UI Polish

Make the tool feel good to use.

Tasks:

1. Add tab completion for slash-commands using `prompt_toolkit` completers.
2. Add a styled prompt (e.g., colored "hub >" prefix).
3. Add a `/clear` command to clear the terminal.
4. Use `rich.panel.Panel` for module headers when entering /scripts, /docker, /cron.
5. Add consistent "Press /back to return" messaging across all modules.
6. Add a brief loading spinner (via `rich.status`) when running slow operations like `docker pull`.

Prompt for Claude Code:

> Add UI polish to devhub. In app.py, add tab completion for all slash-commands using prompt_toolkit WordCompleter. Style the prompt with a colored prefix. Add a /clear command. Use rich Panels as headers when entering each module. Add consistent /back messaging. Wrap slow subprocess calls (docker pull, docker build) in a rich Status spinner.

## Phase 8 - Keyboard Shortcut Setup

Wire up Ctrl+Alt+X on KDE Plasma.

Tasks:

1. Add a `/setup-shortcut` command that creates a .desktop file at `~/.local/share/applications/devhub.desktop` with `Exec=konsole -e devhub`.
2. Print instructions telling the user to go to System Settings > Shortcuts > Custom Shortcuts and bind Ctrl+Alt+X to the .desktop entry, or automate it with `kwriteconfig6` if possible.
3. Document the manual steps in the README as a fallback.

Prompt for Claude Code:

> Add a /setup-shortcut command to devhub that creates a .desktop file at ~/.local/share/applications/devhub.desktop with Exec=konsole -e devhub. Print instructions for binding Ctrl+Alt+X in KDE System Settings. Also try automating the binding using kwriteconfig6 for KDE Plasma 6. Add the manual steps to README.md as well.

## Phase 9 - Testing and Hardening

Tasks:

1. Add basic tests using `pytest` for the config loader, command router, and crontab parser.
2. Test edge cases: empty crontab, Docker not installed, no scripts found, malformed config file.
3. Make sure all subprocess calls have timeouts so nothing hangs indefinitely.
4. Add `--version` and `--help` flags to the top-level `devhub` command for non-interactive use.

Prompt for Claude Code:

> Add pytest as a dev dependency with uv add --dev pytest. Write tests for devhub. Test config loading with missing file, malformed TOML, and missing keys. Test the command router dispatches correctly and handles unknown commands. Test crontab parsing with empty crontab, comment-only crontab, and normal entries. Add timeouts to all subprocess.run calls. Add --version and --help flags to the devhub entry point. Run tests with uv run pytest.

## Build Order Summary

| Phase | What it delivers | Depends on |
|-------|-----------------|------------|
| 1 | Installable project, `devhub` command exists | Nothing |
| 2 | Working REPL with command routing | Phase 1 |
| 3 | Config file created and loaded | Phase 2 |
| 4 | /scripts working | Phase 2, 3 |
| 5 | /docker working | Phase 2, 3 |
| 6 | /cron working | Phase 2, 3 |
| 7 | Tab completion, spinners, visual polish | Phase 2 through 6 |
| 8 | Ctrl+Alt+X shortcut | Phase 1 |
| 9 | Tests and reliability | All phases |

Phases 4, 5, and 6 are independent of each other and can be built in any order.

## Notes for Claude Code Sessions

- Start each session by reading this plan and stating which phase you are working on.
- Add new dependencies with `uv add <package>` (or `uv add --dev <package>` for dev-only). This updates both `pyproject.toml` and `uv.lock` automatically.
- Run `uv sync` after pulling changes or switching branches to ensure the environment matches the lock file.
- Use `uv run devhub` to launch the app during development. Use `uv run pytest` to run tests.
- Never edit `uv.lock` by hand. If you need to upgrade a specific package, use `uv lock --upgrade-package <name>` followed by `uv sync`.
- Commit both `pyproject.toml` and `uv.lock` after any dependency change.
- Test each phase manually before moving to the next: launch `uv run devhub`, try the new commands, confirm they work.
- Keep functions small. Each module's menu loop should be its own function, and each action (start container, remove image) should be its own function.
- Use type hints throughout.
- Follow the user preference: no em dashes, standard English grammar, be direct about problems.
