# 0145. M9 is built in Next.js with the Vercel AI SDK

- **Status:** Proposed
- **Date:** 2026-12-13

- M9's pages, the screen that chooses the manual or the agentic workflow and the chat ([ADR 0143](0143-the-agentic-chat-is-milestone-m9-built-before-m5.md)), are a Next.js app. The Vercel AI SDK streams the agent's replies, runs its model loop in the app's server route and carries its tool calls and their approvals between the route and the page ([ADR 0144](0144-the-site-gains-an-agentic-mode-with-an-llm-agent-amending-no-built-in-llm-for-m9-only.md)).
- The app lives in this repository beside the Python package. Its npm packages are pinned at exact versions with a committed lockfile, as [ADR 0004](0004-exact-dependency-versions.md) holds Python's.
- It amends [ADR 0112](0112-node-with-no-npm-package-runs-the-pyodide-test-and-the-page-s-pure-module-tests.md)'s line that no npm package is used: the app has its `package.json`, its lockfile and `node_modules`. The page's pure-module tests and the Pyodide test still run with `node --test`.
- It amends [ADR 0118](0118-the-page-is-hand-rolled-es-modules-with-native-controls-and-no-library.md)'s line that the page uses no JavaScript library and has no build step: the chooser and the chat are React components that Next.js builds.
- [ADR 0119](0119-the-build-writes-netlify-s-headers-with-hsts-for-a-year-and-fails-on-a-file-of-10-mb-or-more.md), the build writing Netlify's `_headers`, and [ADR 0126](0126-the-page-s-tailwind-css-is-built-by-tailwind-s-standalone-cli-pinned-like-pyodide-into-a-committed-file.md), the CSS built by Tailwind's standalone CLI, depend on the host and on how the app builds its CSS, both open in the M9 plan. The ADR that records each answer amends them, and their status lines stand until then.

**Why:** The chat needs streamed replies, tool calls that run in the page and an approval before each change, which the AI SDK gives, and Next.js is the framework it is built and documented with, serving the page and the route that holds the key from one app.

**Consequences:** Compared with the hand-rolled static page, the site takes on its first npm dependency tree, Next.js, React, the AI SDK and what they bring, to pin, audit and upgrade; a build step and a second toolchain in CI; a server function beside the static files; a host that runs Next.js; and Next.js's own scripts in the page, which a CSP of `script-src 'self'` alone doesn't allow, so the CSP takes nonces or loosens. The new code can be TypeScript, checked by its compiler, which the page's JavaScript has never had. The M9 plan's section 7 lists these costs and the open questions they raise.
