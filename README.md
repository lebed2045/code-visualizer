# codemap

> Visualize any codebase as a single self-contained interactive HTML treemap.
> Type `/codemap` in Claude Code, get `codemap.html` in your project root.

Rectangle area = lines of code. Drill from modules → folders → files → individual methods. For C# files you also get namespace, classes, method-level call graph, and `<summary>` docs. For every other language you get folder/file LOC.

The output is a single HTML file — no server, no build step. Open it in any browser, attach it to a PR, paste it in Slack. (It loads `d3-hierarchy` from a CDN on first open; cached after that.)

---

## Install (as a Claude Code skill)

```bash
git clone https://github.com/YOURNAME/codemap-skill ~/.claude/skills/codemap
```

Then restart Claude Code (or run `/plugin reload`). Type `/codemap` in any project.

If Claude Code uses the plugin marketplace layout instead of `~/.claude/skills/`, drop the same folder under `~/.claude/plugins/<marketplace>/plugins/codemap/`.

## Install (standalone CLI, no Claude required)

```bash
git clone https://github.com/YOURNAME/codemap-skill ~/dev_local/codemap-skill
cd ~/your-project
python3 -m codemap --help    # add codemap-skill to PYTHONPATH if needed
```

Or one-liner from any directory:

```bash
PYTHONPATH=~/dev_local/codemap-skill python3 -m codemap . --open
```

Requires: Python 3.9+. No third-party dependencies.

---

## Usage

```bash
python3 -m codemap [PATH] [options]
```

| Option | Default | Description |
|---|---|---|
| `PATH` | `.` | Folder to map. Top-level subdirectories become "modules". |
| `--out FILE` | `codemap.html` | Output HTML path. |
| `--json-out FILE` | `codemap.json` | Output JSON path. |
| `--no-json` | off | Skip writing the raw JSON. |
| `--ignore NAME` | (repeatable) | Extra folder name to skip. |
| `--tests DIR` | (repeatable) | Tests folder for `<Name>Tests.*` rollup. |
| `--open` | off | Open the HTML in your browser when done. |
| `--quiet` | off | Suppress per-module progress output. |

### Examples

```bash
# Map the current project, open in browser.
python3 -m codemap . --open

# Map only the src/ tree, ignore "generated".
python3 -m codemap src --ignore generated --open

# Unity project: map Assets/Scripts, attach test coverage from Tests/ and Assets/Scripts/Tests/.
python3 -m codemap Assets/Scripts --tests ../Tests --tests Tests --open
```

---

## Language support

| Language | Extraction depth |
|---|---|
| C# | Full: namespace, classes, methods (with intra-file call graph), `<summary>` doc comments |
| Python, TypeScript, JavaScript, Go, Rust, Java, Kotlin, Swift, Ruby, PHP, C/C++, Lua, Vue, Svelte, Astro, SQL, shell, CSS, HTML | LOC-only (folder/file metrics; no method drill-down) |

Adding deeper extraction for another language: see `parse_cs_file()` in `codemap/parser.py`. The output shape is `{kind, name, rel, lines, namespace, summary, classes, methods, children}`. Implement a `parse_<lang>_file()` matching that shape and dispatch from `parse_file()`.

Built-in folder skip list: `node_modules`, `bin`, `obj`, `build`, `dist`, `out`, `target`, `vendor`, `.venv`, `venv`, `__pycache__`, `.git`, `.idea`, `.vscode`, `Library`, `Temp`, `Logs`, `Builds`, `ThirdParty`, `coverage`. Add more with `--ignore`.

---

## How it works

1. `codemap/parser.py` walks the target folder.
2. For each top-level subdirectory, it builds a recursive `{folder, file, method}` tree where `lines` is the LOC sum.
3. C# files get a second pass that extracts classes, methods, and an intra-file call graph by brace-tracking.
4. The full tree is JSON-serialized and inlined into `codemap/template.html` (replacing `/*__DATA__*/`).
5. You get a single self-contained `codemap.html` that runs in any browser, no network needed.

## Project layout

```
codemap-skill/
├── .claude-plugin/plugin.json     # plugin metadata
├── commands/codemap.md            # /codemap slash command
├── codemap/
│   ├── __init__.py
│   ├── __main__.py                # CLI entry point
│   ├── parser.py                  # walk + parse + tree-build
│   └── template.html              # d3 treemap viz (data-agnostic)
├── README.md
└── .gitignore
```

## License

MIT.
