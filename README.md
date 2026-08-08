# DevHub

A personal command center console application: an interactive REPL for running scripts,
managing Docker containers, and editing crontab entries, launched via keyboard shortcut.

See `DEVHUB_PLAN.md` for the build plan.

## Development

```
uv sync
uv run devhub
```

## Keyboard shortcut (KDE Plasma)

Run `/setup-shortcut` from inside DevHub. It creates
`~/.local/share/applications/devhub.desktop` (`Exec=konsole -e devhub`) and offers to bind
`Ctrl+Alt+X` automatically via `kwriteconfig6`. Automation is best-effort and
version-dependent, so if it doesn't take effect, bind it by hand:

**Option A -- Custom Shortcuts** (works regardless of the above):
1. System Settings > Shortcuts > Custom Shortcuts
2. Right-click > New > Global Shortcut > Command/URL
3. Name it "DevHub", set Trigger to `Ctrl+Alt+X`, and set Action > Command/URL to:
   `konsole -e devhub`

**Option B -- Applications** (once the DevHub launcher above is installed):
1. System Settings > Shortcuts > Applications
2. Search for "DevHub"
3. Click its shortcut field and press `Ctrl+Alt+X`

If a shortcut you just bound doesn't fire immediately, log out and back in, or restart
Plasma with `kquitapp6 plasmashell && kstart plasmashell`.
