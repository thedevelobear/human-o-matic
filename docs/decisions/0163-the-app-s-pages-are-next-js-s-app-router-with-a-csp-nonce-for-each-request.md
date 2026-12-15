# 0163. The app's pages are Next.js's App Router, with a CSP nonce for each request

- **Status:** Proposed
- **Date:** 2026-12-15

- The app's pages are in `site/app/`, Next.js's App Router, built by Turbopack, its default. The chat's route will be a route handler there, `app/api/chat/route.ts`.
- The App Router writes inline scripts into every page: its start script and the page's data. `site/proxy.ts` gives each request a nonce of its own in the page's CSP, and Next.js puts it on every script it writes. So the root layout renders every page for its request, the not-found page too, and none is cached.
- The pages' CSP is otherwise as strict as the manual page's: `script-src 'self' 'nonce-…'` and `style-src 'self'` with Google Fonts' stylesheet, neither with `'unsafe-inline'`. It leaves out `'wasm-unsafe-eval'` and `worker-src`, which no page of the app needs yet.
- It doesn't add `'strict-dynamic'`, which Next.js's guide does. Every script is the site's own, so `'self'` is enough, where `'strict-dynamic'` would let a script of the page load others from any origin.
- The files served as they are, the manual page with its engine under `/manual/` and the app's own scripts and styles, keep the policy they had, from `next.config.ts` ([ADR 0164](0164-the-build-copies-the-manual-page-and-the-engine-into-the-app-whose-next-config-sends-the-headers.md)).
- `next dev` alone adds `'unsafe-eval'` to `script-src` and `'unsafe-inline'` to `style-src`, which its reloading needs.
- Tests of the app as served hold each page's policy to this, its nonce to every script and to one request, and the page to no inline style or handler.

**What else was weighed,** built with Next.js 16.5.1 and read, but the hashes, which weren't tried. The JavaScript is the chooser's, compressed, with 40 KB more that only old browsers load:

| | Inline scripts | JavaScript | Cost |
|---|---|---:|---|
| **App Router with a nonce** | Allowed by the nonce | 137 KB | Every page rendered for its request |
| App Router, as it comes | Refused | | `'unsafe-inline'` |
| App Router with its experimental integrity option | Refused: it adds hashes to script files alone | | `'unsafe-inline'` |
| App Router with the inline scripts' hashes in the policy | Allowed by the hashes | | A step of the project's own that reads the built pages and writes the headers again |
| Pages Router built by webpack | None that runs | 116 KB | Static pages, on a router and a bundler that aren't Next.js's defaults |

**Why:** Next.js recommends the App Router over the Pages Router, the AI SDK's guides put the chat's route in it, and Vercel's own chat app is built on it, so the chat is built as its tools document it. The nonce is Next.js's documented way to a CSP without `'unsafe-inline'`.

**Consequences:** Each view of a page runs the proxy and the render on the host's function time, with no CDN cache: 2.6 ms a request locally, the median of 200, and not measured on Vercel. The manual page and the engine stay static files. A path under `/manual/` that names no file gets the 404 page with the files' policy and no nonce, so its scripts are refused, and it is whole without them. Next.js's own page for a server error is made at build time where it is asked for by its path, `/_global-error/`, so it has no nonce there.
