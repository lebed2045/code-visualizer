// Auto-test: individual-file view of the codebase-map viz must never display
// a method label that's been clipped in a way that destroys identifiability.
//
// Internal readability rule (not a universal literature mandate):
//   - Never bilateral clipping. Centered text clipped from BOTH ends (e.g.
//     "uteL" from "CanExecuteLegally") is unrecoverable.
//   - End-clip with ellipsis ("CanExecu…") is fine — IDE-standard practice.
//   - Descender clipping (y → v) is a layout bug, not a truncation policy.
//
// The viz used to center method names with overflow:hidden, which bilaterally
// clipped names AND chopped descenders. This test asserts (a) no h2 extends
// past its parent card horizontally and (b) no h2 has vertical glyph overflow
// at readable heights.

const { chromium } = require('playwright');
const path = require('path');
const assert = require('assert');

const VIZ = 'file://' + path.resolve(__dirname, '..', 'architecture-viz.html');

// Four representative files. GossipService: regression case from the user
// (Propagate→Prooaaate descender-clip bug). LawMonitor: small, only 9 methods.
// Agent: 36 methods, extreme size ratio. AssertionFactory: 24 uniform methods.
const FILES = ['GossipService.cs', 'LawMonitor.cs', 'Agent.cs', 'AssertionFactory.cs'];

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } });
  const page = await ctx.newPage();
  page.on('pageerror', err => { console.error('PAGE-EXCEPTION:', err.message); process.exit(2); });

  await page.goto(VIZ, { waitUntil: 'networkidle' });
  await page.waitForTimeout(800);

  let totalChecked = 0;
  const failures = [];

  for (const fileName of FILES) {
    const found = await page.evaluate((name) => {
      let hit = null;
      root.each(d => { if (!hit && d.data.kind === 'file' && d.data.name === name) hit = d; });
      if (!hit) return false;
      refocus(hit, false);
      return true;
    }, fileName);
    assert(found, `Could not focus ${fileName} in viz`);
    await page.waitForTimeout(700);

    const result = await page.evaluate((file) => {
      // Two clipping detectors:
      //  (1) Horizontal: h2 extends past card boundary (bilateral fragment bug).
      //  (2) Vertical: line-height too tight, descenders clipped at bottom
      //      ("Propagate" → "Prooaaate"). Detected by scrollHeight > clientHeight
      //      on h2 with white-space:nowrap (one-line content should fit cleanly).
      // Both apply to all .module-card h2 elements regardless of subclass — the
      // bug is in the base .module-card h2 rule.
      const cards = document.querySelectorAll('.module-card');
      const overflowed = [];
      cards.forEach(card => {
        const h2 = card.querySelector('h2');
        if (!h2) return;
        const cr = card.getBoundingClientRect();
        const hr = h2.getBoundingClientRect();
        if (cr.width === 0 || cr.height === 0) return;  // hidden
        // Horizontal: h2 extends past card horizontally (bilateral fragment bug).
        const clippedH = hr.left < cr.left - 2 || hr.right > cr.right + 2;
        // Vertical: only check at readable h2 heights (>= 10px). Below that the
        // text is sub-pixel noise and scrollHeight vs clientHeight are dominated
        // by rounding, not by the descender bug.
        const clippedV = hr.height >= 10 && h2.scrollHeight > h2.clientHeight + 1;
        if (clippedH || clippedV) {
          overflowed.push({
            file,
            shown: h2.textContent,
            cardW: Math.round(cr.width),
            h2W: Math.round(hr.width),
            h2ScrollH: h2.scrollHeight,
            h2ClientH: h2.clientHeight,
            mode: (clippedH ? 'H' : '') + (clippedV ? 'V' : ''),
          });
        }
      });
      return { total: cards.length, overflowed };
    }, fileName);

    totalChecked += result.total;
    failures.push(...result.overflowed);
  }

  await browser.close();

  console.log(`Checked ${totalChecked} method cards across ${FILES.length} files`);
  if (failures.length > 0) {
    console.error(`\nFAIL: ${failures.length} clipped method labels (best-practice violation):`);
    for (const f of failures.slice(0, 30)) {
      console.error(`  [${f.file}] name="${f.shown}" mode=${f.mode} cardW=${f.cardW} h2W=${f.h2W} scrollH=${f.h2ScrollH} clientH=${f.h2ClientH}`);
    }
    process.exit(1);
  }
  console.log('PASS: No clipped method labels — label-or-nothing best practice satisfied.');
  process.exit(0);
})().catch(e => { console.error('FATAL:', e); process.exit(2); });
