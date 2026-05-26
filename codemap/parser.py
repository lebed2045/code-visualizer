"""
Walks a target folder, builds a recursive folder/file tree with per-file LOC.

For C# files: extracts namespace, classes, methods (with intra-file call graph)
              and rolls up XML <summary> doc comments.
For other source files: records LOC only (file shows up in the treemap, no method drill-down).

Output shape (per node):
  folder: { kind:"folder", name, lines, file_count, children:[...] }
  file:   { kind:"file",   name, rel, lines, namespace, summary, classes, methods, children }
  method: { kind:"method", name, signature, summary, lines, start, end, calls, called_by }

Top-level output:
  { "modules": [ <folder>, ... ], "edges": [] }
where each "module" is a top-level subdirectory of the target.
"""
from __future__ import annotations

import re
from pathlib import Path
from collections import defaultdict
from typing import Optional

# Source extensions worth showing in the treemap. C# gets deep parsing;
# the rest get LOC-only entries.
SOURCE_EXTS = {
    ".cs", ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
    ".go", ".rs", ".java", ".kt", ".scala", ".swift",
    ".rb", ".php", ".lua", ".dart",
    ".c", ".h", ".cpp", ".cc", ".hpp", ".m", ".mm",
    ".vue", ".svelte", ".astro",
    ".sh", ".bash", ".zsh", ".fish",
    ".sql", ".html", ".css", ".scss", ".less",
}

# Directories never worth descending into.
SKIP_DIRS = {
    "node_modules", "bin", "obj", "build", "dist", "out", "target",
    "vendor", ".venv", "venv", "env", ".env",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".git", ".hg", ".svn",
    ".idea", ".vscode", ".vs",
    "Library", "Temp", "Logs", "Builds", "ThirdParty",  # Unity-flavored skips
    "coverage", ".nyc_output",
}

NS_RE = re.compile(r"^\s*namespace\s+([\w\.]+)", re.MULTILINE)
CLASS_RE = re.compile(
    r"^\s*(?:(?:public|internal|private|protected|sealed|abstract|static|partial)\s+)*"
    r"(class|struct|interface|enum|record)\s+(\w+)",
    re.MULTILINE,
)
METHOD_DECL_RE = re.compile(
    r"^\s*((?:public|internal|private|protected|static|virtual|override|sealed|async|abstract|extern|new|partial|readonly|unsafe)\s+)+"
    r"(?:[\w<>,\?\[\]\.]+\s+)?"
    r"(\w+)\s*(?:<[^>]+>\s*)?\(([^)]*)\)"
)
RESERVED = {
    "if", "for", "while", "switch", "using", "return", "foreach",
    "lock", "catch", "do", "else", "get", "set", "add", "remove", "new",
}


# ---------------------------------------------------------------------------
# C# file parsing (full: namespace / classes / methods / call graph)
# ---------------------------------------------------------------------------

def parse_cs_file(path: Path, root: Path) -> Optional[dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None
    lines = text.split("\n")
    n_lines = len(lines)

    file_summary = None
    classes = []
    methods = []

    in_summary = False
    summary_buf: list[str] = []
    last_summary: Optional[str] = None
    depth = 0
    in_method: Optional[dict] = None
    method_start_depth: Optional[int] = None
    in_block_comment = False

    ns_match = NS_RE.search(text)
    namespace = ns_match.group(1) if ns_match else ""
    for class_match in CLASS_RE.finditer(text):
        classes.append({"kind": class_match.group(1), "name": class_match.group(2)})

    for i, raw in enumerate(lines):
        line = raw
        stripped = line.strip()

        if in_block_comment:
            if "*/" in stripped:
                in_block_comment = False
            continue
        if stripped.startswith("/*"):
            if "*/" not in stripped:
                in_block_comment = True
            continue

        if in_summary:
            if "</summary>" in stripped:
                tail = stripped.split("</summary>")[0]
                summary_buf.append(re.sub(r"^/+\s*", "", tail).strip())
                last_summary = " ".join(s for s in summary_buf if s).strip()
                if file_summary is None and last_summary:
                    file_summary = last_summary
                in_summary = False
            else:
                summary_buf.append(re.sub(r"^/+\s*", "", stripped).strip())
            continue
        if "<summary>" in stripped:
            content = stripped.split("<summary>", 1)[1]
            if "</summary>" in content:
                last_summary = content.split("</summary>")[0].strip()
                if file_summary is None and last_summary:
                    file_summary = last_summary
            else:
                in_summary = True
                summary_buf = [content.strip()]
            continue

        if stripped.startswith("///") or stripped.startswith("//"):
            continue

        if in_method is None and 1 <= depth <= 3:
            m = METHOD_DECL_RE.match(line)
            if m:
                name = m.group(2)
                if name not in RESERVED and not stripped.endswith(";"):
                    rest = "\n".join(lines[i:i + 12])
                    if "{" in rest or "=>" in line:
                        in_method = {
                            "name": name,
                            "start": i + 1,
                            "summary": last_summary,
                            "signature": stripped[:160],
                        }
                        method_start_depth = depth
                        last_summary = None

        i_ch = 0
        in_str = False
        str_ch: Optional[str] = None
        while i_ch < len(line):
            c = line[i_ch]
            if in_str:
                if c == "\\":
                    i_ch += 2
                    continue
                if c == str_ch:
                    in_str = False
            else:
                if c == "/" and i_ch + 1 < len(line) and line[i_ch + 1] == "/":
                    break
                if c in ('"', "'"):
                    in_str = True
                    str_ch = c
                elif c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if in_method is not None and depth == method_start_depth:
                        in_method["end"] = i + 1
                        in_method["lines"] = in_method["end"] - in_method["start"] + 1
                        methods.append(in_method)
                        in_method = None
                        method_start_depth = None
            i_ch += 1

        if stripped and not stripped.startswith("[") and in_method is None:
            if not METHOD_DECL_RE.match(line) and not CLASS_RE.match(line):
                last_summary = None

    methods = [m for m in methods if 1 <= m.get("lines", 0) < n_lines]

    # intra-file call graph
    method_names = {m["name"] for m in methods}
    call_re = re.compile(r"\b(\w+)\s*\(")
    for m in methods:
        body = "\n".join(lines[max(0, m["start"] - 1):m["end"]])
        found = set()
        for match in call_re.finditer(body):
            n = match.group(1)
            if n in method_names and n != m["name"] and n not in RESERVED:
                found.add(n)
        m["calls"] = sorted(found)
    called_by = {n: set() for n in method_names}
    for m in methods:
        for callee in m.get("calls", []):
            if callee in called_by:
                called_by[callee].add(m["name"])
    for m in methods:
        m["called_by"] = sorted(called_by.get(m["name"], set()))

    methods_sorted = sorted(methods, key=lambda m: -m.get("lines", 0))

    children = []
    if methods_sorted:
        for m in methods_sorted:
            children.append({
                "kind": "method",
                "name": m["name"],
                "signature": m.get("signature", ""),
                "summary": m.get("summary", ""),
                "lines": m.get("lines", 1),
                "start": m.get("start"),
                "end": m.get("end"),
                "calls": m.get("calls", []),
                "called_by": m.get("called_by", []),
            })
        body_lines = n_lines - sum(m.get("lines", 0) for m in methods_sorted)
        if body_lines >= 5:
            children.append({
                "kind": "filebody",
                "name": "(class header / fields)",
                "lines": body_lines,
            })

    return {
        "kind": "file",
        "name": path.name,
        "rel": str(path.relative_to(root)),
        "lines": n_lines,
        "namespace": namespace,
        "summary": file_summary,
        "classes": classes,
        "methods": methods_sorted,
        "children": children,
    }


# ---------------------------------------------------------------------------
# Generic file parsing (LOC only — used for everything that isn't C#)
# ---------------------------------------------------------------------------

def parse_generic_file(path: Path, root: Path) -> Optional[dict]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None
    n_lines = len(text.split("\n"))
    return {
        "kind": "file",
        "name": path.name,
        "rel": str(path.relative_to(root)),
        "lines": n_lines,
        "namespace": "",
        "summary": None,
        "classes": [],
        "methods": [],
        "children": [],
    }


def parse_file(path: Path, root: Path) -> Optional[dict]:
    if path.suffix == ".cs":
        return parse_cs_file(path, root)
    if path.suffix.lower() in SOURCE_EXTS:
        return parse_generic_file(path, root)
    return None


# ---------------------------------------------------------------------------
# Folder walk
# ---------------------------------------------------------------------------

def build_tree(folder: Path, name: str, root: Path, ignore: set[str]) -> Optional[dict]:
    """Recursively build a folder node. Returns None if empty."""
    children = []
    try:
        entries = sorted(folder.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except Exception:
        return None
    for entry in entries:
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            if entry.name in SKIP_DIRS or entry.name in ignore:
                continue
            sub = build_tree(entry, entry.name, root, ignore)
            if sub and sub["lines"] > 0:
                children.append(sub)
        elif entry.is_file():
            info = parse_file(entry, root)
            if info is not None and info["lines"] > 0:
                children.append(info)
    if not children:
        return None
    lines = sum(c["lines"] for c in children)
    file_count = sum(1 if c["kind"] == "file" else c["file_count"] for c in children)
    return {
        "kind": "folder",
        "name": name,
        "lines": lines,
        "file_count": file_count,
        "children": sorted(children, key=lambda c: -c["lines"]),
    }


# ---------------------------------------------------------------------------
# Test detection (by naming convention; opt-in via --tests-glob)
# ---------------------------------------------------------------------------

TEST_SUFFIXES = ("Tests", "Test", "Spec", "Specs", ".test", ".spec", "_test", "_spec")


def collect_tests(test_paths: list[Path]) -> tuple[dict[str, int], dict[str, int]]:
    by_target: dict[str, int] = defaultdict(int)
    count_by_target: dict[str, int] = defaultdict(int)
    for tdir in test_paths:
        if not tdir.exists():
            continue
        for p in tdir.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in SOURCE_EXTS:
                continue
            if any(seg in SKIP_DIRS for seg in p.parts):
                continue
            stem = p.stem
            target = None
            for suffix in TEST_SUFFIXES:
                if stem.endswith(suffix) and len(stem) > len(suffix):
                    target = stem[: -len(suffix)].rstrip(".")
                    break
            if not target:
                continue
            try:
                n = sum(1 for _ in open(p, "r", encoding="utf-8", errors="replace"))
            except Exception:
                n = 0
            by_target[target] += n
            count_by_target[target] += 1
    return by_target, count_by_target


def attach_tests_recursive(node: dict, tloc: dict[str, int], tcount: dict[str, int]) -> tuple[int, int]:
    if node["kind"] == "file":
        file_test_loc = 0
        file_test_files = 0
        names = [c["name"] for c in node.get("classes", [])]
        # also try the file stem as a target name (helps non-C# files)
        names.append(Path(node["name"]).stem)
        for cn in names:
            if cn in tloc:
                file_test_loc += tloc[cn]
                file_test_files += tcount[cn]
        node["test_lines"] = file_test_loc
        node["test_files"] = file_test_files
        return file_test_loc, file_test_files
    sum_loc = 0
    sum_files = 0
    for c in node["children"]:
        l, f = attach_tests_recursive(c, tloc, tcount)
        sum_loc += l
        sum_files += f
    node["test_lines"] = sum_loc
    node["test_files"] = sum_files
    return sum_loc, sum_files


# ---------------------------------------------------------------------------
# Module assembly
# ---------------------------------------------------------------------------

# Soft color palette to assign to top-level modules in rotation.
MODULE_COLORS = [
    "#6dd58c", "#5cc8b6", "#b48cff", "#5fb3ff",
    "#ffb96b", "#ff7a90", "#ffd966", "#9fdf5f", "#ff9ad1",
]


def build_modules(root: Path, ignore: set[str]) -> list[dict]:
    """Each top-level directory of `root` becomes a 'module'. If `root` itself
    has source files at its top level, those go into a synthetic module named
    after the folder itself."""
    modules: list[dict] = []
    top_level_files = []
    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            if entry.name in SKIP_DIRS or entry.name in ignore:
                continue
            tree = build_tree(entry, entry.name, root, ignore)
            if tree:
                modules.append(tree)
        elif entry.is_file() and entry.suffix.lower() in SOURCE_EXTS:
            info = parse_file(entry, root)
            if info is not None:
                top_level_files.append(info)
    if top_level_files:
        lines = sum(c["lines"] for c in top_level_files)
        modules.insert(0, {
            "kind": "folder",
            "name": root.name or "root",
            "lines": lines,
            "file_count": len(top_level_files),
            "children": sorted(top_level_files, key=lambda c: -c["lines"]),
        })
    for idx, m in enumerate(modules):
        m.setdefault("layer", 1)
        m.setdefault("color", MODULE_COLORS[idx % len(MODULE_COLORS)])
        m.setdefault("note", "")
    return modules
