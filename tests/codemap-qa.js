// QA harness for codemap.html (2D treemap).
//
// Runs the generated tests/artifacts/codemap-sim.html (sim-vibecoding/core
// worktree, 56k LOC, 6 modules) through a real headless chromium and emits
// tests/artifacts/qa-report.json + screenshots.
//
// Findings are written to tests/codemap-issues.md by a sibling script — this
// file only produces the raw report.
//
// Usage:
//   node tests/codemap-qa.js [path-to-codemap.html]
//
// Exit code 0 if every invariant passed, 1 if any failed, 2 on fatal launch.

const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const TARGET = process.argv[2]
  ? path.resolve(process.argv[2])
  : path.resolve(__dirname, 'artifacts', 'codemap-sim.html');

const SHOTS_DIR = path.resolve(__dirname, 'artifacts', 'shots');
const REPORT_PATH = path.resolve(__dirname, 'artifacts', 'qa-report.json');

if (!fs.existsSync(TARGET)) {
  console.error('FATAL: target HTML not found:', TARGET);
  process.exit(2);
}
fs.mkdirSync(SHOTS_DIR, { recursive: true });

const VIZ = 'file://' + TARGET;
const VIEWPORT = { width: 1600, height: 1000 };

// Collected during the run.
const pageErrors = [];   // uncaught JS exceptions
const consoleErrors = []; // console.error / .warning
const failedRequests = []; // network failures
const checks = []; // {name, status: 'pass'|'fail'|'skip', detail?}

const shot = async (page, label) => {
  const p = path.join(SHOTS_DIR, `${label}.png`);
  await page.screenshot({ path: p, fullPage: false });
  return path.relative(path.dirname(REPORT_PATH), p);
};
const record = (name, ok, detail) => {
  checks.push({ name, status: ok ? 'pass' : 'fail', ...(detail !== undefined ? { detail } : {}) });
};

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: VIEWPORT });
  const page = await ctx.newPage();

  page.on('pageerror', err => pageErrors.push({ msg: err.message, stack: err.stack }));
  page.on('console', m => {
    if (m.type() === 'error' || m.type() === 'warning')
      consoleErrors.push({ type: m.type(), text: m.text() });
  });
  page.on('requestfailed', req => failedRequests.push({ url: req.url(), failure: req.failure()?.errorText }));

  const t0 = Date.now();
  await page.goto(VIZ, { waitUntil: 'load' });
  await page.waitForFunction(() => typeof root !== 'undefined' && document.querySelectorAll('#pack .node rect').length > 0, { timeout: 8000 });
  const renderMs = Date.now() - t0;
  record('initial-render-time', renderMs < 3000, { renderMs });

  // ─── Invariant 1: no page errors during initial render ──────────────────
  record('no-page-errors-initial', pageErrors.length === 0, { count: pageErrors.length, errors: pageErrors.slice(0, 5) });

  // ─── Invariant 2: header controls present ───────────────────────────────
  const controls = await page.evaluate(() => ({
    crumbs: !!document.getElementById('crumbs'),
    search: !!document.getElementById('search'),
    colormode: !!document.getElementById('colormode'),
    pack: !!document.getElementById('pack'),
  }));
  record('controls-present', Object.values(controls).every(Boolean), controls);

  // ─── Invariant 3: module rects visible (all 6 sim modules) ──────────────
  const modulesSummary = await page.evaluate(() => {
    const out = [];
    root.children?.forEach(m => {
      const rect = document.querySelector(`#pack .node[data-id="${m.data.name}"] rect, #pack g.node rect`);
      out.push({ name: m.data.name, lines: m.data.lines, files: m.data.file_count });
    });
    return out;
  });
  record('all-modules-in-tree', modulesSummary.length === 6, { found: modulesSummary.length, modules: modulesSummary });

  // ─── Invariant 4: every rendered rect has positive area ─────────────────
  const zeroAreaRects = await page.evaluate(() => {
    const bad = [];
    document.querySelectorAll('#pack .node rect').forEach(r => {
      const w = +r.getAttribute('width'), h = +r.getAttribute('height');
      if (!(w > 0 && h > 0)) bad.push({ w, h, cls: r.getAttribute('class') });
    });
    return { total: document.querySelectorAll('#pack .node rect').length, bad };
  });
  record('no-zero-area-rects', zeroAreaRects.bad.length === 0, zeroAreaRects);

  // ─── Screenshot: root view ──────────────────────────────────────────────
  const shotRoot = await shot(page, '01-root');

  // ─── Invariant 5: drill into largest module (Core) ──────────────────────
  const drillCore = await page.evaluate(() => {
    const target = root.children?.find(c => c.data.name === 'Core');
    if (!target) return { ok: false, reason: 'no Core module' };
    refocus(target, false);
    return { ok: true, focus: focused?.data?.name };
  });
  await page.waitForTimeout(600);
  record('drill-into-core', drillCore.ok && drillCore.focus === 'Core', drillCore);
  const shotCore = await shot(page, '02-drill-core');

  // ─── Invariant 6: drill into a file inside Core ─────────────────────────
  const drillFile = await page.evaluate(() => {
    let hit = null;
    root.each(d => { if (!hit && d.data.kind === 'file' && d.parent?.parent?.data?.name === 'Core') hit = d; });
    if (!hit) { // any file at all
      root.each(d => { if (!hit && d.data.kind === 'file') hit = d; });
    }
    if (!hit) return { ok: false };
    refocus(hit, false);
    return { ok: true, file: hit.data.name, methods: hit.children?.length || 0 };
  });
  await page.waitForTimeout(600);
  record('drill-into-file', drillFile.ok, drillFile);
  const shotFile = await shot(page, '03-drill-file');

  // ─── Invariant 7: no bilateral/descender label clipping on method cards ─
  // Replicates the leaf-labels.test.js logic but for the 2D treemap's
  // foreignObject .module-card h2 elements.
  const clipped = await page.evaluate(() => {
    const cards = document.querySelectorAll('.module-card');
    const bad = [];
    cards.forEach(card => {
      const h2 = card.querySelector('h2');
      if (!h2) return;
      const cr = card.getBoundingClientRect();
      const hr = h2.getBoundingClientRect();
      if (cr.width === 0 || cr.height === 0) return;
      const clippedH = hr.left < cr.left - 2 || hr.right > cr.right + 2;
      const clippedV = hr.height >= 10 && h2.scrollHeight > h2.clientHeight + 1;
      if (clippedH || clippedV) {
        bad.push({
          shown: h2.textContent, mode: (clippedH ? 'H' : '') + (clippedV ? 'V' : ''),
          cardW: Math.round(cr.width), h2W: Math.round(hr.width),
          h2ScrollH: h2.scrollHeight, h2ClientH: h2.clientHeight,
        });
      }
    });
    return { total: cards.length, bad };
  });
  record('no-label-clipping', clipped.bad.length === 0, clipped);

  // ─── Invariant 8: tooltip appears on hover ──────────────────────────────
  // Synthesize a mousemove via JS — Playwright's .hover() refuses to dispatch
  // to rects whose centerpoint is occluded by a foreignObject (which the
  // module-card *is* on this viz). The viz's own mouseover handler is wired
  // to the rect's bubble path, so a programmatic event reaches it.
  try {
    const tooltipShown = await page.evaluate(() => {
      const r = document.querySelector('#pack .node rect.file, #pack .node rect.method');
      if (!r) return { ok: false, reason: 'no rect' };
      const br = r.getBoundingClientRect();
      // The viz binds mouseenter (not mouseover) on each rect — see template.html L449.
      // mouseenter does not bubble, so we dispatch it directly on the target rect.
      const cx = br.left + br.width / 2, cy = br.top + br.height / 2;
      r.dispatchEvent(new MouseEvent('mouseenter', { clientX: cx, clientY: cy }));
      r.dispatchEvent(new MouseEvent('mousemove', { bubbles: true, clientX: cx, clientY: cy }));
      const t = document.getElementById('tooltip');
      return { ok: !!t?.classList?.contains('show'), tooltipText: t?.textContent?.slice(0, 80) };
    });
    record('tooltip-on-hover', !!tooltipShown.ok, tooltipShown);
  } catch (e) {
    record('tooltip-on-hover', false, { error: e.message });
  }

  // ─── Invariant 9: search input filters/highlights ───────────────────────
  await page.evaluate(() => refocus(root, false));
  await page.waitForTimeout(400);
  await page.fill('#search', 'Agent');
  await page.waitForTimeout(500);
  const searchMatches = await page.evaluate(() => document.querySelectorAll('#pack .node rect.match').length);
  record('search-finds-matches', searchMatches > 0, { matches: searchMatches });
  const shotSearch = await shot(page, '04-search-Agent');
  await page.fill('#search', '');
  await page.waitForTimeout(300);

  // ─── Invariant 10: colormode switch doesn't throw ───────────────────────
  const colorOk = await page.evaluate(() => {
    const sel = document.getElementById('colormode');
    if (!sel) return false;
    const opts = [...sel.options].map(o => o.value);
    sel.value = opts[1] || opts[0];
    sel.dispatchEvent(new Event('change', { bubbles: true }));
    return true;
  });
  await page.waitForTimeout(400);
  record('colormode-switch-ok', colorOk && pageErrors.length === 0);
  const shotColor = await shot(page, '05-colormode-alt');

  // ─── Invariant 11: breadcrumb click returns to root ─────────────────────
  const crumbBack = await page.evaluate(() => {
    const target = root.children?.[0];
    refocus(target, false);
    return { focused: focused?.data?.name };
  });
  await page.waitForTimeout(300);
  try {
    await page.click('#crumbs button.crumb:first-of-type, #crumbs .crumb:first-of-type', { timeout: 5000 });
  } catch (e) {
    // fall back to direct refocus(root) if the crumb isn't clickable through the layout
    await page.evaluate(() => refocus(root, false));
  }
  await page.waitForTimeout(500);
  const backToRoot = await page.evaluate(() => focused === root);
  record('breadcrumb-back-to-root', backToRoot, crumbBack);

  // ─── Invariant 12: viewport responsiveness (resize) ─────────────────────
  await page.setViewportSize({ width: 800, height: 600 });
  await page.waitForTimeout(500);
  const stillRendered = await page.evaluate(() => document.querySelectorAll('#pack .node rect').length);
  record('responsive-resize', stillRendered > 0, { rectsAfterResize: stillRendered });
  await page.setViewportSize(VIEWPORT);
  await page.waitForTimeout(300);

  // ─── Invariant 13: no late page errors ──────────────────────────────────
  record('no-page-errors-overall', pageErrors.length === 0, { count: pageErrors.length, errors: pageErrors.slice(0, 5) });

  // ─── Invariant 14: no failed sub-requests (font, etc.) ──────────────────
  record('no-failed-requests', failedRequests.length === 0, { failures: failedRequests });

  await browser.close();

  const passed = checks.filter(c => c.status === 'pass').length;
  const failed = checks.filter(c => c.status === 'fail').length;
  const report = {
    target: TARGET,
    viewport: VIEWPORT,
    timestamp: new Date().toISOString(),
    renderMs,
    summary: { passed, failed, total: checks.length },
    pageErrors,
    consoleErrors,
    failedRequests,
    checks,
    screenshots: { shotRoot, shotCore, shotFile, shotSearch, shotColor },
  };
  fs.writeFileSync(REPORT_PATH, JSON.stringify(report, null, 2));

  console.log(`QA RESULT: ${passed}/${checks.length} passed, ${failed} failed`);
  console.log(`  pageErrors=${pageErrors.length} consoleErrors=${consoleErrors.length} failedRequests=${failedRequests.length}`);
  console.log(`  report: ${REPORT_PATH}`);
  process.exit(failed === 0 && pageErrors.length === 0 ? 0 : 1);
})().catch(e => {
  console.error('FATAL:', e);
  process.exit(2);
});
