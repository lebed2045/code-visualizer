---
description: Visualize the current codebase as a single-file interactive HTML treemap (size = LOC, drill into folders → files → methods).
argument-hint: [path] [--tests DIR] [--ignore NAME] [--open]
allowed-tools: [Bash, Read]
---

# /codemap — Codebase Visualization

Build a self-contained interactive HTML treemap of the current project (or any subfolder), then open it in the browser.

## Arguments

User invocation: `$ARGUMENTS`

Pass-through options:
- `path` — folder to map (default: current working directory)
- `--tests DIR` — optional folder containing tests; matches `<Name>Tests.*` / `<Name>.test.*` files to their target and shows coverage rollup (repeatable)
- `--ignore NAME` — extra folder name to skip (repeatable, in addition to the built-in skip list: `node_modules`, `bin`, `obj`, `build`, `dist`, etc.)
- `--open` — open the generated HTML in the default browser after writing
- `--no-json` — skip writing `codemap.json` (only emit the HTML)

## Instructions

When this command is invoked:

1. **Locate the codemap installation.** This skill lives in `~/.claude/skills/codemap/` (or wherever the user cloned it). The runner is `python -m codemap`, but you need the skill's `codemap/` package on `sys.path`.

   Resolve the path with:
   ```bash
   CODEMAP_DIR="$(dirname "$(realpath "${BASH_SOURCE[0]:-$0}")")/.."
   ```
   If `BASH_SOURCE` isn't usable, fall back to `~/.claude/skills/codemap` or `~/.claude/plugins/*/skills/codemap`.

2. **Run the tool from the user's current working directory** so output lands in their project (not in the skill folder):
   ```bash
   cd "$USER_CWD" && PYTHONPATH="$CODEMAP_DIR" python3 -m codemap $ARGUMENTS
   ```
   (If `$ARGUMENTS` is empty, default to `.` — i.e. the cwd.)

3. **Report two things back to the user:**
   - The path to the generated `codemap.html` (absolute path so they can `open` it).
   - A one-line summary of what was found: total modules, total LOC, total files. Pull these numbers from the stderr output of the run.

4. **If the user asked for `--open`**, the tool already opened the browser. Just confirm.

5. **If the tool errors** (e.g. "no source files found"), check whether the user is in the expected project root. Suggest pointing it at a specific subfolder (e.g. `/codemap src/` or `/codemap Assets/Scripts`).

## What you get

A single HTML file (`codemap.html`) you can open offline, attach to a PR, or paste in Slack. It contains:
- A recursive treemap where rectangle area = lines of code.
- Drill-down: click any folder/file to zoom in.
- Per-file details panel: namespace, classes, methods, summary docs.
- Per-method panel: signature, intra-file call graph (calls / called by), source location.
- Color modes: by module, by test coverage, by depth.

## Languages

- **C#** — full extraction: namespace, classes, methods (with intra-file call graph), `<summary>` doc comments.
- **Everything else** — LOC-only (file appears in the treemap, no method drill-down). Supported extensions include `.py .ts .tsx .js .go .rs .java .kt .swift .rb .php .cpp .lua .vue .svelte` and more.

Want deeper parsing for another language? Add a `parse_<lang>_file()` to `codemap/parser.py` following the C# pattern.
