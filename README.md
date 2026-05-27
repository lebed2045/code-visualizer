# codemap

Visualize any codebase as a single self-contained interactive HTML treemap.
Rectangle area = lines of code. Drill folders → files → methods.

## Install as a Claude Code skill

```bash
git clone https://github.com/elpinguinofrio/codemap-skill ~/.claude/skills/codemap
```

Restart Claude Code, then type `/codemap` in any project.

## Use as a standalone CLI

```bash
git clone https://github.com/elpinguinofrio/codemap-skill ~/dev_local/codemap-skill
PYTHONPATH=~/dev_local/codemap-skill python3 -m codemap . --open
```

Requires Python 3.9+. No third-party dependencies.

## Language support

- **C#** — namespace, classes, methods, intra-file call graph, `<summary>` docs
- **Python, TS/JS, Go, Rust, Java, Kotlin, Swift, Ruby, PHP, C/C++, Lua, Vue, Svelte, SQL, shell, …** — folder/file LOC only

## License

AGPL-3.0
