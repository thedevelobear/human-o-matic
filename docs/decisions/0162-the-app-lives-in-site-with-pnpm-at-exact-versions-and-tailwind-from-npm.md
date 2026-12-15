# 0162. The app lives in `site/`, with pnpm at exact versions and Tailwind from npm

- **Status:** Accepted. Its manual page's committed `tailwind.css` goes by [ADR 0165](0165-the-static-version-of-the-site-goes-and-netlify-s-stays-as-deployed-until-the-move.md)
- **Date:** 2026-12-15

- **The folder:** `site/`, at the repository's root beside `src/`, holds the Next.js app ([ADR 0145](0145-m9-is-built-in-next-js-with-the-vercel-ai-sdk.md)), in TypeScript's strict mode.
- **The packages:** pnpm, pinned in `packageManager`, with exact versions and a committed `pnpm-lock.yaml`, as [ADR 0004](0004-exact-dependency-versions.md) holds Python's. They are Next.js, React, TypeScript, their types, and Tailwind with its PostCSS plugin. There is no linter, component library or test runner: `node --test` runs the app's tests with the site's others.
- **What pnpm guards:** its hold on releases less than a day old stays on, with no exception, and no package's install script is approved. None of the packages has one.
- **Tailwind:** the app's pages take it from npm, at its current major version. The manual page keeps its committed `tailwind.css`, from the standalone CLI ([ADR 0126](0126-the-page-s-tailwind-css-is-built-by-tailwind-s-standalone-cli-pinned-like-pyodide-into-a-committed-file.md)), until it is ported ([ADR 0159](0159-the-manual-page-is-ported-to-react-in-a-pr-of-its-own-and-served-as-it-is-until-then.md)).
- **Telemetry:** Next.js's is off, in each of the app's scripts, which CI runs too.
- **CI:** after the build, `pnpm install --frozen-lockfile`, the type check and `next build`, then the Node tests.

**Why:** A folder of its own keeps the two toolchains apart. pnpm and Tailwind's npm package are what a Next.js app's tools expect, and a lockfile with exact versions holds the tree to what was checked.

**Consequences:** The repository has its first npm tree to audit and upgrade, beyond Node and the pinned Pyodide of [ADR 0112](0112-node-with-no-npm-package-runs-the-pyodide-test-and-the-page-s-pure-module-tests.md), 50 packages installed on one platform. The Node tests need the app built first. Until the port, the look's styles are in two files, the manual page's and the app's.
