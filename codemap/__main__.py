"""
codemap CLI.

Usage:
  python -m codemap [PATH] [--out FILE] [--ignore NAME ...] [--tests DIR ...] [--open]

PATH defaults to the current directory. PATH can be the project root, or
a subfolder (e.g. `src/`, `Assets/Scripts/`) — top-level subdirectories of
PATH become the "modules" shown in the treemap.

Writes:
  ./codemap.html  — self-contained interactive viz
  ./codemap.json  — raw tree (omit with --no-json)

When --open is passed, opens codemap.html in the default browser.
"""
from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from .parser import build_modules, collect_tests, attach_tests_recursive


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="codemap", description="Visualize a codebase as a single-file HTML treemap.")
    p.add_argument("path", nargs="?", default=".", help="Folder to map (default: cwd)")
    p.add_argument("--out", default="codemap.html", help="Output HTML path (default: ./codemap.html)")
    p.add_argument("--json-out", default="codemap.json", help="Output JSON path (default: ./codemap.json)")
    p.add_argument("--no-json", action="store_true", help="Skip writing the raw JSON file")
    p.add_argument("--ignore", action="append", default=[], help="Folder name to ignore (repeatable)")
    p.add_argument("--tests", action="append", default=[], help="Tests folder to scan for <Name>Tests.* matches (repeatable, relative to PATH)")
    p.add_argument("--open", dest="open_browser", action="store_true", help="Open the generated HTML in your browser")
    p.add_argument("--city", action="store_true", help="Also emit code-city.html (3D variant) alongside codemap.html")
    p.add_argument("--city-out", default="code-city.html", help="Output path for --city HTML (default: ./code-city.html)")
    p.add_argument("--quiet", action="store_true", help="Suppress per-module progress output")
    args = p.parse_args(argv)

    root = Path(args.path).resolve()
    if not root.exists():
        print(f"codemap: path does not exist: {root}", file=sys.stderr)
        return 2
    if not root.is_dir():
        print(f"codemap: path is not a directory: {root}", file=sys.stderr)
        return 2

    ignore = set(args.ignore)

    if not args.quiet:
        print(f"codemap: scanning {root}", file=sys.stderr)

    modules = build_modules(root, ignore)
    if not modules:
        print("codemap: no source files found under that path.", file=sys.stderr)
        return 1

    if not args.quiet:
        for m in modules:
            print(f"  {m['name']:<24} {m['lines']:>7} LOC  {m['file_count']:>4} files", file=sys.stderr)

    # Optional test coverage rollup
    test_paths = [root / t for t in args.tests] if args.tests else []
    if test_paths:
        tloc, tcount = collect_tests(test_paths)
        if not args.quiet:
            print(f"  tests: {len(tloc)} target-name → test-file mappings from {len(test_paths)} dir(s)", file=sys.stderr)
        for m in modules:
            attach_tests_recursive(m, tloc, tcount)
    else:
        # initialize keys so the template doesn't choke
        for m in modules:
            attach_tests_recursive(m, {}, {})

    out = {"modules": modules, "edges": []}

    # JSON output
    out_html = Path(args.out).resolve()
    out_json = Path(args.json_out).resolve()
    if not args.no_json:
        out_json.write_text(json.dumps(out, indent=2))
        if not args.quiet:
            print(f"  wrote {out_json}  ({out_json.stat().st_size:,} bytes)", file=sys.stderr)

    # HTML output(s): inline JSON into the template(s)
    payload = json.dumps(out)
    pkg_dir = Path(__file__).resolve().parent

    template = pkg_dir / "template.html"
    if not template.exists():
        print(f"codemap: template missing at {template}", file=sys.stderr)
        return 3
    html = template.read_text().replace("/*__DATA__*/", payload)
    out_html.write_text(html)
    if not args.quiet:
        print(f"  wrote {out_html}  ({out_html.stat().st_size:,} bytes)", file=sys.stderr)

    if args.city:
        city_template = pkg_dir / "city_template.html"
        if not city_template.exists():
            print(f"codemap: city template missing at {city_template}", file=sys.stderr)
        else:
            city_html = Path(args.city_out).resolve()
            html_city = city_template.read_text().replace("/*__DATA__*/", payload)
            city_html.write_text(html_city)
            if not args.quiet:
                print(f"  wrote {city_html}  ({city_html.stat().st_size:,} bytes)", file=sys.stderr)

    if args.open_browser:
        webbrowser.open(out_html.as_uri())

    return 0


if __name__ == "__main__":
    sys.exit(main())
