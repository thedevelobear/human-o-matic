# 0163. The app's pages are Next.js's Pages Router built by webpack, so the CSP allows no inline script

- **Status:** Proposed
- **Date:** 2026-12-15

- The app's pages are in `site/pages/`, Next.js's Pages Router, and built with `next build --webpack`. They are static, and the one script element without a `src` is `__NEXT_DATA__`, which is JSON and never runs.
- So one CSP covers every path of the site, the one it already has: `script-src 'self' 'wasm-unsafe-eval'` and `style-src 'self'` with Google Fonts' stylesheet, neither with `'unsafe-inline'`, and no nonce or hash.
- `next dev` alone adds `'unsafe-eval'` to `script-src` and `'unsafe-inline'` to `style-src`, which its reloading needs.
- A test holds the built pages to no inline script, style or handler, and the policy as served to the one `_headers` gives.

**What else was weighed,** each built with Next.js 16.5.1 and its pages read, but the nonce, from Next.js's guide, and the hashes, which weren't tried:

| | Inline scripts | Cost |
|---|---|---|
| App Router, as it comes | The page's data and its start script, in every page | `'unsafe-inline'` |
| App Router with a nonce | Allowed by the nonce | Every page rendered per request, on the host's function time, with no CDN cache |
| App Router with its experimental integrity option | The same ones: it adds hashes to script files alone | Still `'unsafe-inline'` |
| App Router with the inline scripts' hashes in the policy | Allowed by the hashes | A step of the project's own that reads the built pages and writes the headers again |
| Pages Router built by Turbopack, the default | One start script a page | As the row above |
| **Pages Router built by webpack** | None | Neither the router nor the bundler is Next.js's default |

**Why:** It keeps the strictest policy with static pages and no code of the project's own. The manual page's policy isn't weakened to make room for the app's.

**Consequences:** The chat's route is an API route in `pages/api/`, which streams to a Node response, not a route handler in `app/`: an `app/` folder beside `pages/` was tried, and the site's 404 page became the App Router's, with inline scripts. Next.js's documentation calls the Pages Router "still supported and being improved", and webpack is an option of its build, but its defaults are the App Router and Turbopack. If either goes, the test fails and the choice is between a nonce and hashes. The chooser loads about 116 KB of compressed JavaScript, React's and Next.js's, though nothing on it needs it yet.
