# Codemap Issues — Curated

**Format per row:** `ID | severity (P1/P2/P3) | invariant violated | one-line repro | screenshot | status (OPEN/FIXED/WONTFIX) | first-seen-commit`

**Severity guide:**
- **P1**: visible-to-user breakage on the reference fixture, or accessibility failure.
- **P2**: latent / DOM-only / catches developer attention but not end-user attention.
- **P3**: speculative or untested — placeholder until invariant has a Playwright check.

---

## Open

### ISSUE-1 | P2 | INV-4 zero-area-rects | OPEN | first-seen 60515dad

**Symptom.** 48 leaf rects in the root-view DOM have `width === 0` or `height === 0`. All are `<rect class="method">` or `<rect class="filebody">`, i.e. method-level cells belonging to files that are themselves rendered too small at root zoom to host a sub-treemap.

**Repro.** `node tests/codemap-qa.js` → `qa-report.json` → check `no-zero-area-rects` row → 48 entries in `detail.bad[]`. All have `cls` in `{method, filebody}`.

**Why it matters.** Invisible-but-DOM-present elements: (a) bloat the DOM by ~50 nodes on this fixture (no perf impact at this scale; would compound on 10× repos); (b) appear in hit-testing accidentally; (c) signal that the layout algorithm allocates a treemap slot even when the parent file is below the rendering threshold. Per research INV-5, leaves below ~24×24px should not be directly clickable — they should be aggregated into the parent's rendered card or simply not emitted as `<rect>` at this zoom.

**Suggested fix.** In `template.html` `render()` (around L402), after `treemap(root)`, filter out method/filebody rects whose parent file has `screenW < 24 || screenH < 24` (matches the `tiny` size-class threshold at L501). Alternatively, only mount these rects when the file is the current focus or one zoom-step away.

**Screenshot.** `tests/artifacts/shots/01-root.png` — the zero-area rects are not visually present (they have area zero), which is why the bug went unnoticed before. Visible only via `qa-report.json`.

---

### ISSUE-2 | P2 | INV-1 aspect-ratio (suspected) | OPEN | first-seen 60515dad

**Symptom.** Drilling into a small file (e.g. `IResourceProvider.cs`, 34 LOC, interface-only) zooms to a single tall narrow sliver filling the viewport vertically.

**Repro.** Open `tests/artifacts/codemap-sim.html` → search `IResourceProvider.cs` → click → resulting view is one ~80×800 pixel vertical strip.

**Status of evidence.** Currently a visual observation from `tests/artifacts/shots/03-drill-file.png`. INV-1 (aspect-ratio ≤ 5:1 on visible leaves) is not yet enforced by the harness (TODO-A1). Once enforced, this will become a hard-fail and the row gets upgraded to P1.

**Why it matters.** A single tall sliver is the worst-case treemap output. The user just drilled to "see this file" and the visualization gives them a column that conveys no shape information. Per Shneiderman, treemaps should refuse to render leaves below a usable aspect ratio and fall back to a different representation (text card, code panel, etc.).

**Suggested fix options.**
1. Clamp aspect ratio of the *focused* node by adjusting the SVG viewBox to a max ratio (e.g. 3:1) and padding the rest with the parent's color.
2. When the focused node's natural area falls below some threshold, switch to a "detail card" layout (the side panel already shows the methods list — make it the primary view at this depth).
3. Use `treemapResquarify` on the in-focus subtree.

**Screenshot.** `tests/artifacts/shots/03-drill-file.png`.

---

## Recently fixed (carry-over from `architecture-viz`)

### ISSUE-0 | P1 | INV-3 label-no-clipping | FIXED | from `wt-1/tool-code-visualization`

Documented for context — this is the bug that motivated the existing `tests/leaf-labels.test.js`. It was the descender-clip on `.module-card h2` (`overflow:hidden` + tight `line-height` chopped descenders, e.g. "DecayRumors" → "DecavRumors", "Propagate" → "Prooaaate"). Fixed in `codemap/template.html` by removing `overflow:hidden` from `h2` and setting `line-height: 1.5` (see L99-111 in the template). The regression test on `architecture-viz.html` survives in `tests/leaf-labels.test.js`. The 2D codemap template inherits the fix; the harness check `no-label-clipping` confirms no regression on the reference fixture.

---

## Notes / non-issues observed during this QA pass

- Initial render: **183 ms** on 56,715 LOC / 333 files / 2,379 rects — well under the 3000 ms budget. INV-13 has substantial headroom.
- Search "Agent" matched **134** rects across the tree (mostly methods on the `AI/Agent.cs` class hierarchy). UI highlights them with the `match` class.
- Color-mode switch (`by module` → `by size`) produced no console errors or page errors and the treemap remained rendered.
- Viewport resize to 800×600 preserved all 2,379 rects.
- No `requestfailed` events: the HTML is genuinely self-contained.
- No `pageerror` and no `console.error` events across the full QA cycle.

---

## Conventions

- Add new issues at the top of "Open"; preserve the ID counter monotonically (next is ISSUE-3).
- When fixing, move to "Recently fixed" with the fix-commit SHA in the status column.
- Every fix MUST add a corresponding Playwright assertion to `tests/codemap-qa.js` (or sibling) and reference the new invariant number in the spec.
- Quarterly retire: issues FIXED ≥4 quarters AND whose invariant retire condition holds (see spec).
