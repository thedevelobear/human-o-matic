# 0167. The engine is served at `/engine/` for both modes, its worker a plain file

- **Status:** Accepted
- **Date:** 2026-12-15

- `tools/build_site.py build` writes the engine, and nothing else, into `site/public/engine/`, gitignored, before `next build`: Pyodide, the wheels, `app.zip`, `engine.json`, and the worker with its loader. It keeps the SHA-256 of each download and the 10 MB limit a file. It empties `site/public/` first.
- The worker and its loader, `worker.js` and `engine.js`, are in `site/engine/` and are served as they are, not bundled. A page starts the engine with `new Worker("/engine/worker.js", { type: "module" })`, and the worker finds the other files beside itself.
- `site/next.config.ts` sends the headers, on Vercel and under `next start` alike:
  - on every path, the security headers and HSTS for a year;
  - on `/engine/` and `/_next/static/`, the files' CSP, whose `script-src 'self' 'wasm-unsafe-eval'` is the worker's own, since a worker runs under the policy its file is served with;
  - `application/wasm` on the engine's `.wasm` files, and a year's immutable caching under `/engine/pyodide/` and `/engine/wheels/`, whose paths name their versions.
- The pages' CSP, from `site/proxy.ts`, gains `worker-src 'self'`, and nothing else for the engine: no `'wasm-unsafe-eval'`, `blob:`, `'unsafe-inline'` or `'unsafe-eval'`. It is the same on every page, the chooser's too.
- The app's paths end in a slash.
- A test starts the built app and holds each file under `/engine/` to its bytes, and every page and file to its headers, written out in the test.

**Why:** Both modes load one engine, so a browser keeps one copy. A worker served as a plain file needs no bundler, whose worker would start from a generated script, and `node --test` loads the same `engine.js`. WebAssembly is compiled only in the worker, so only the worker's file allows it.

**Consequences:** `next build` needs the Python build before it, and what is missing shows only as a 404, which the test catches. `worker.js`, `engine.js` and `app.zip` have no version in their paths, so a browser asks for them again each time. How Vercel's build gets `uv` and Python is the deploy's to settle.
