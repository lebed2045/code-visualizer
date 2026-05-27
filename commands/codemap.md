---
description: Visualize the current codebase as a single-file interactive HTML treemap (size = LOC, drill into folders → files → methods).
argument-hint: [path] [--tests DIR] [--ignore NAME] [--open]
allowed-tools: [Bash, Read]
---

# /codemap

Build an interactive HTML treemap of the user's current project (or any subfolder), then tell the user where the output landed.

## Arguments

User invocation: `$ARGUMENTS`

If empty, default to `.` (the cwd).

## How to run

The codemap Python package lives at `~/.claude/skills/codemap/codemap/` (this is a symlink to the actual source repo at `~/dev_local/codemap-skill/`). Run it from the user's cwd so output writes into their project, not the skill folder:

```bash
PYTHONPATH="$HOME/.claude/skills/codemap" python3 -m codemap ${ARGUMENTS:-.}
```

Stderr prints a one-line summary per module. Capture the output path (`codemap.html`) from the last "wrote" line. By default the tool also writes `codemap.json` — pass `--no-json` if the user doesn't want it.

## Options (pass-through)

- `path` — folder to map (default: cwd)
- `--out FILE` — output HTML path (default: `./codemap.html`)
- `--tests DIR` — folder with tests for `<Name>Tests.*` rollup (repeatable)
- `--ignore NAME` — extra folder to skip (repeatable; built-in skips include `node_modules`, `bin`, `obj`, `build`, `dist`, `vendor`, `.venv`, `Library`, `Temp`, `Logs`, etc.)
- `--open` — open the result in the default browser
- `--no-json` — skip writing `codemap.json`
- `--quiet` — suppress progress output

## After running

Tell the user the absolute path to `codemap.html` so they can open it. If `--open` was passed, the browser is already opening — just confirm.

If the tool prints "no source files found", suggest pointing at a specific subfolder (e.g. `/codemap src` or `/codemap Assets/Scripts`).

## What's inside

Per node visible in the treemap:
- **C# files**: namespace, classes, methods (with intra-file call graph), `<summary>` doc comments.
- **Other source files** (.py .ts .tsx .js .go .rs .java .swift .rb .php .cpp .lua .vue .svelte and more): LOC only, no method drill-down.

Source repo: `~/dev_local/codemap-skill/` — edit there, changes apply immediately via the symlink.
