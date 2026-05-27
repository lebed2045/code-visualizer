# Tests

Visual-regression tests for the treemap viz. Uses Playwright to load the rendered HTML in a real browser and assert layout invariants.

## What it checks

`leaf-labels.test.js` enforces the truncation policy:
- Method-name labels never extend past their parent card horizontally (no horizontal overflow).
- No descender clipping (`y → v`, `g → c` etc.) at readable heights.
- Centered bilateral clipping (`"CanExecuteLegally" → "uteL"`) is forbidden — names left-align with end-ellipsis only.

Rationale (in the test file's preamble): bilateral clipping is unrecoverable; end-ellipsis is recoverable and matches IDE conventions.

## Run

```bash
cd tests
npm install                          # one-time: pulls playwright
node leaf-labels.test.js
```

## Adapting to your codebase

The test currently hardcodes two project-specific things:

1. **Input HTML path** — defaults to `../architecture-viz.html` (the legacy filename from the SimVibeCoding project). For the new CLI's default output, update to `../codemap.html`:
   ```js
   const VIZ = 'file://' + path.resolve(__dirname, '..', 'codemap.html');
   ```

2. **File list** — `FILES = ['GossipService.cs', ...]` picks four representative C# files from the original repo. Replace with files from your own project that exercise different size ratios (one tiny, one large, one with many methods, one with uniform methods).

## What's NOT tracked

`.gitignore` excludes `node_modules/` and `*.png` — the screenshot fixtures from the original tool's iteration history are not portable across projects. Generate fresh ones with `--screenshot=path/to.png` if you extend the test.
