# Codemap Visualization QA Spec

**Living spec.** Append-only invariant list. Every confirmed bug fix adds a new INV-N row + a regression test in `tests/codemap-qa.js` (or a sibling). Audit quarterly; retire only invariants whose tests have been green for ≥4 quarters AND whose precondition no longer exists.

**Target artifact:** the single-file HTML produced by `python -m codemap` (default: `template.html`). The 3D city variant (`city_template.html`) has its own spec — out of scope here.

**Harness:** `tests/codemap-qa.js` (Playwright + Chromium, headless). Run via `node tests/codemap-qa.js [path/to/codemap.html]`. Writes `tests/artifacts/qa-report.json` + screenshots under `tests/artifacts/shots/`.

**Reference fixture:** `tests/artifacts/codemap-sim.html` — generated from `/Volumes/VM-shared/unity_projects/worktrees/core` at commit `60515dad` (sim-vibecoding, branch `core/dictator-sim`, 333 files / 56,715 LOC / 6 modules). Re-generate with the command in `tests/regen.md` (to be written).

---

## Invariants (numbered, format: `INV-N | category | rule`)

### Visualization correctness

**INV-1** | aspect-ratio | Squarified tiling. No visible leaf rect has `max(w/h, h/w) > 5`. *Why:* sliver rectangles defeat label reading, size comparison, and click accuracy. *Source:* arXiv:1012.1749, d3.treemapSquarify. *Status:* NOT YET TESTED — see TODO-A1.

**INV-2** | stable-layout | Tiling is deterministic under re-render with identical data. *Why:* re-shuffles destroy spatial memory mid-drill. *Check:* render twice, diff `<rect>` x/y attrs. *Status:* NOT YET TESTED.

**INV-3** | label-no-clipping | No `.module-card h2` has bilateral clipping (h2 extends past card on left AND right) or descender clipping (`scrollHeight > clientHeight + 1` at height ≥ 10px). *Why:* truncated labels are useless if no longer disambiguating; descenders chopped to flat baseline ("Propagate" → "Prooaaate") destroys identifiability. *Status:* COVERED — check `no-label-clipping` in harness. *Reference incident:* `core/dictator-sim` GossipService descender-clip bug (pre-existing; this spec inherits it).

**INV-4** | zero-area-rects | No leaf rect has `width === 0` or `height === 0`. *Why:* invisible-but-DOM-present elements bloat the document, break hit-testing, and indicate that tiny leaves are not being aggregated under a parent. *Source:* WCAG 2.5.8 target-size (≥24×24 CSS px) + Shneiderman's "too-small-to-label" heuristic. *Status:* COVERED — `no-zero-area-rects` check. *Currently failing on reference fixture* (see ISSUE-1).

**INV-5** | hit-target | Any leaf the user can click directly has `width ≥ 24px AND height ≥ 24px`. Smaller leaves must be reachable only via drill-down into their parent. *Source:* WCAG 2.5.8 minimum, 44px AA target. *Status:* NOT YET TESTED — see TODO-A2.

**INV-6** | colorblind-safe | Module palette uses ≤ 8 categorical hues; any two have ΔE (CIEDE2000) ≥ 11 under deuteranope/protanope simulation. Sequential encodings use Viridis or compatible. *Source:* Wong/Okabe-Ito. *Status:* NOT YET TESTED.

### Controls & interaction

**INV-7** | controls-present | `#crumbs`, `#search`, `#colormode`, `#pack`, `#tooltip`, `#panel` exist in the DOM. *Status:* COVERED — `controls-present`.

**INV-8** | tooltip-on-hover | Hovering any `rect.file` or `rect.method` shows `#tooltip` with `.show` class and non-empty text. *Status:* COVERED — `tooltip-on-hover`. *Implementation note:* viz binds `mouseenter` (not `mouseover`); synthetic events in tests must dispatch `mouseenter` directly since it does not bubble.

**INV-9** | hover-vs-click-distinct | Hover only previews (tooltip, highlight); click navigates (drill / focus). State after `page.hover(leaf)` must equal state before, except for tooltip visibility. *Source:* NN/G Tooltip Guidelines. *Status:* NOT YET TESTED — see TODO-A3.

**INV-10** | search-finds-matches | Typing a known-present substring (e.g. `Agent`) into `#search` results in ≥1 `rect.match`. *Status:* COVERED — `search-finds-matches`.

**INV-11** | colormode-switch | Changing `#colormode` does not throw a page error; treemap remains rendered. *Status:* COVERED — `colormode-switch-ok`.

**INV-12** | breadcrumb-truth | After N drill clicks, `#crumbs` shows N+1 entries; clicking entry k returns focus to depth k. Clicking root entry returns `focused === root`. *Status:* PARTIALLY COVERED — `breadcrumb-back-to-root` (root return only; intermediate depth not yet tested).

### Performance

**INV-13** | initial-render-time | Time from `page.goto` to first rendered rect < 3000ms on reference fixture in headless Chromium. *Source:* web.dev "good" threshold for FCP-equivalent. *Status:* COVERED — `initial-render-time`. *Reference reading:* 183ms (well under budget).

**INV-14** | no-layout-thrash | No `getBBox`/`offsetWidth` reads interleaved with writes inside render loops (would cause forced reflow > 30ms). *Status:* NOT YET TESTED — see TODO-A4.

**INV-15** | drill-animation-budget | Refocus animation completes in ≤ 300ms. *Status:* NOT YET TESTED.

### Self-contained `file://` correctness

**INV-16** | no-failed-requests | Loading the HTML produces zero `requestfailed` events. *Why:* a missing inline font / data URI is the #1 bug on `file://`. *Status:* COVERED — `no-failed-requests`.

**INV-17** | no-external-fetches | Every network request URL has protocol `file:`, `data:`, or `blob:`. *Why:* a stray `https://` CDN reference breaks offline use and exposes user activity. *Status:* NOT YET TESTED — see TODO-A5.

**INV-18** | fonts-resolved | `document.fonts.ready` resolves, and rendered text does not fall back to a different family than the CSS-declared one. *Status:* NOT YET TESTED. *Note:* this codemap uses system fonts (`-apple-system, BlinkMacSystemFont, "Segoe UI"…`) — INV-18 is trivially satisfied.

### Errors

**INV-19** | no-page-errors | Zero uncaught JS exceptions during initial render, drill cycle, search, colormode switch, breadcrumb navigation, and resize. *Status:* COVERED — `no-page-errors-initial` + `no-page-errors-overall`.

**INV-20** | no-console-errors | Zero `console.error` calls during the same cycle. *Status:* COVERED (via `page.on('console')` capture; counted in report metadata, not yet as a hard-fail check). *Upgrade path:* promote to hard fail once we verify no false positives on benign D3 warnings.

### Responsiveness

**INV-21** | viewport-resize | After `setViewportSize(800×600)`, treemap rects re-render (count > 0). *Status:* COVERED — `responsive-resize`.

---

## TODO (open invariants to implement)

| Tag | Invariant | Effort | Priority |
|---|---|---|---|
| TODO-A1 | INV-1 aspect-ratio Playwright check on `rect` width/height | S | high — visible bug class |
| TODO-A2 | INV-5 hit-target ≥24px on directly-clickable leaves | S | high — accessibility |
| TODO-A3 | INV-9 hover != click separation | M | medium |
| TODO-A4 | INV-14 layout thrash via Chrome DevTools perf trace | M | low |
| TODO-A5 | INV-17 strict `file:` / `data:` / `blob:` protocol allowlist | XS | high |
| TODO-B1 | Visual regression snapshot per invariant screenshot (Playwright `toHaveScreenshot` or reg-cli) | M | medium |
| TODO-B2 | aXe accessibility audit (`@axe-core/playwright`) | S | medium |
| TODO-B3 | INV-2 deterministic re-render diff | S | low |
| TODO-B4 | Test on multiple reference fixtures (small repo, large repo, single-module repo) | M | medium |
| TODO-C1 | Promote Chrome DevTools MCP integration so I can run ad-hoc QA on any HTML the user generates without invoking node | XS | nice-to-have |

---

## Best-practice references (research, 2026-05-27)

These citations seed the rationale for the invariants above.

- [Treemap | D3 by Observable](https://d3js.org/d3-hierarchy/treemap) — squarified tiling, `treemapResquarify`.
- [Treemaps with Bounded Aspect Ratio (arXiv 1012.1749)](https://arxiv.org/pdf/1012.1749) — formal bound.
- [Treemaps: Data Visualization of Complex Hierarchies — NN/G](https://www.nngroup.com/articles/treemaps/) — label identifiability rule.
- [Colorblind-Friendly Data Visualization](https://colorblind.io/guides/data-visualization) — palette ΔE.
- [WCAG 2.5.8 Target Size Minimum](https://testparty.ai/blog/wcag-target-size-guide) — 24px floor, 44px AA.
- [Tooltip Guidelines — NN/G](https://www.nngroup.com/articles/tooltip-guidelines/) — hover ≠ click.
- [Playwright debug & event capture](https://playwright.dev/docs/debug) — `pageerror` / `console` / `requestfailed`.
- [First Contentful Paint — web.dev](https://web.dev/articles/fcp) — perf budget.
- [Avoid layout thrashing — web.dev](https://web.dev/articles/avoid-large-complex-layouts-and-layout-thrashing) — read-then-write rule.
- [Visual comparisons — Playwright](https://playwright.dev/docs/test-snapshots) — `toHaveScreenshot`.
- [ARIA snapshots — Playwright](https://playwright.dev/docs/aria-snapshots) — accessibility tree assertion.
- [Open-source visual regression tools 2026 — bug0](https://bug0.com/knowledge-base/open-source-visual-regression-testing-tools) — reg-cli, BackstopJS.
- [Mutation + snapshot testing for D3](https://medium.com/energylinkapp/using-mutation-snapshot-testing-to-prevent-regressions-in-d3-visualisations-e2bf7eb66804) — deterministic D3.
- [CSP font-src — MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/font-src) — `file://` font edge cases.

## Open research questions

- Authoritative threshold for "treemap leaf too small to label" — Shneiderman 1992 referenced, paper not fetched.
- Whether Chromium `file://` partitions `fetch()` vs `<img src>` differently in 2026.
- Whether any code-viz project (CodeSee, repo-visualizer, code-city) publishes a formal invariant list. Research surfaced none.
- Flake-rate comparison: reg-cli vs BackstopJS vs Playwright built-in for SVG-heavy fixtures.
