# 0159. The manual page is ported to React in a PR of its own, and served as it is until then

- **Status:** Accepted
- **Date:** 2026-12-15

- The manual mode becomes React components of the Next.js app, in `feat/manual-react`, M9's PR 2. It keeps its steps, questions, words, look and calls, and so the same bytes for the same answers. Its pure modules, which touch no DOM, stay modules tested by `node --test`.
- Until that PR merges, the app serves the page's own files, unported, at `/manual/`, so each PR leaves a working site.
- The port retires the hand-rolled page of [ADR 0118](0118-the-page-is-hand-rolled-es-modules-with-native-controls-and-no-library.md), its committed `tailwind.css`, and the standalone CLI and `build_site.py css` of [ADR 0126](0126-the-page-s-tailwind-css-is-built-by-tailwind-s-standalone-cli-pinned-like-pyodide-into-a-committed-file.md).

**Why:** One framework, one stylesheet and one set of components for both modes, where serving the old page for good would keep two of each. A PR of its own keeps the port apart from the app's setup, so each can be checked alone.

**Consequences:** It is a large piece of work that should change nothing a user sees. No test holds what the page does in a browser, only its modules, its files and the engine's bytes, so the port is checked by hand, in the owner's browser, against a written checklist that covers everything the old page does. A headless browser can be added later ([ADR 0112](0112-node-with-no-npm-package-runs-the-pyodide-test-and-the-page-s-pure-module-tests.md)).
