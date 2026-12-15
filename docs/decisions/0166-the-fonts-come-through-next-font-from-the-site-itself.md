# 0166. The fonts come through `next/font`, from the site itself

- **Status:** Accepted
- **Date:** 2026-12-15

- Fredoka, Space Grotesk and Space Mono come through `next/font/google`, in `site/app/layout.tsx`, in the weights the design uses. `next build` downloads them and the app serves them as files of its own, so a visitor's browser asks Google for nothing.
- The CSP of every page drops both Google origins: `style-src 'self'` and `font-src 'self'`.
- The notices of the manual page and the chooser drop their sentence about Google Fonts and the IP address, since it is no longer true.
- Space Mono's italic, which the static page asked for, is left out: nothing is set in it.

**Why:** It is Next.js's own way to load fonts, it keeps a visitor's address from a third party, and it leaves the site no other origin to allow.

**Consequences:** `next build` needs the network to reach Google Fonts, in CI and on the host, and takes the fonts as they are that day: no version or hash pins them, unlike Pyodide and the packages. The four files a page preloads, 71 KB, count toward the page's 300 KB. Until a font arrives, the text shows in a system font that `next/font` sizes to match it.
