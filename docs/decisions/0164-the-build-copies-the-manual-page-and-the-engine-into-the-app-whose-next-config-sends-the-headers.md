# 0164. The build copies the manual page and the engine into the app, whose `next.config` sends the headers

- **Status:** Superseded by [0167](0167-the-engine-is-served-at-engine-for-both-modes-its-worker-a-plain-file.md)
- **Date:** 2026-12-15

- `tools/build_site.py build` still makes `dist/site/`, with each download checked by its SHA-256 and no file of 10 MB or more, and then copies all of it but `_headers` into `site/public/manual/`, gitignored, before `next build`. The engine sits beside the page, where the page's worker looks for it, so the page's files are served byte for byte as the repository has them.
- `site/next.config.ts` sends the headers, on Vercel and under `next start` alike: on every path the security headers and HSTS for a year; on the files served as they are, the CSP, where the app's pages get theirs from `proxy.ts` ([ADR 0163](0163-the-app-s-pages-are-next-js-s-app-router-with-a-csp-nonce-for-each-request.md)); `application/wasm` on the engine's `.wasm` files; and a year's immutable caching under `/manual/pyodide/` and `/manual/wheels/`, whose paths name their versions.
- The app's paths end in a slash, since the page's files name each other relative to theirs, and `/manual/` serves the page's `index.html`.
- `dist/site/` with its `_headers` stays what Netlify serves ([ADR 0119](0119-the-build-writes-netlify-s-headers-with-hsts-for-a-year-and-fails-on-a-file-of-10-mb-or-more.md)), and what `serve`, `check.html` and the Pyodide test use, until the site moves ([ADR 0160](0160-the-whole-site-moves-to-vercel-s-hobby-plan.md)).
- A test starts the built app and holds every file under `/manual/` to the header `_headers` gives it, each sent once, and to its bytes.

**Why:** Copying a finished folder needs no change to the page or the engine's loader. Two statements of the headers are held to each other by a test, so the page under `/manual/` can't get a weaker policy than it had.

**Consequences:** `next build` needs the Python build before it, and what is missing shows only as a 404, which the test catches. Next.js's own redirects to a path's slash carry no security headers. The engine moves out of `/manual/` when the page is ported, since both modes use it. How Vercel's build gets `uv` and Python is the deploy's to settle.
