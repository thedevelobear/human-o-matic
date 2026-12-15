# 0165. The static version of the site goes, and Netlify's stays as deployed until the move

- **Status:** Accepted
- **Date:** 2026-12-15

- The repository builds one site, the Next.js app in `site/`. What made the site as static files of its own is removed: `dist/site/`, its `_headers` and the rules behind it, `build_site.py serve` and `css`, Tailwind's standalone CLI with its pin, the page's files in `src/human_o_matic/web/static/` with the committed `tailwind.css`, and `check.html`.
- The site deployed on Netlify stays as it is, untouched, until the site moves to Vercel ([ADR 0160](0160-the-whole-site-moves-to-vercel-s-hobby-plan.md)). No new Netlify deploy can be made from `main`: `bb91e75` is the last commit that builds it, for a rebuild if one is ever needed.
- `tests/web/flow.json` stays, its hash unchanged, checked natively and under Pyodide in Node. `build_site.py build` writes its song to `build/check-song.mid`, out of what the app serves.
- Each promise the static page's tests held is held on the React page, as it is served or in its sources, but those about the removed files themselves.

**Why:** Few people use the site, so the deployed one can wait for the move without changes, and two ways to build and serve one page would both have to be kept true.

**Consequences:** A fix reaches the public site only with the move, or from a branch off `bb91e75`. The engine check has no page of its own any more: in a browser, the manual page is the check, and no page compares a render's hash there.
