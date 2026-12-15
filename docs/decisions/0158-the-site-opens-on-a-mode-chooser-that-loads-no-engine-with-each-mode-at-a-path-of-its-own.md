# 0158. The site opens on a mode chooser that loads no engine, with each mode at a path of its own

- **Status:** Accepted. Its line on the page served at the root by itself is amended by [ADR 0165](0165-the-static-version-of-the-site-goes-and-netlify-s-stays-as-deployed-until-the-move.md)
- **Date:** 2026-12-15

- `/` is the mode chooser, `/manual/` the manual mode and `/chat/` the agentic mode. `/manual` and `/chat` redirect to them.
- The chooser loads nothing of the engine. The manual mode starts it as its page opens, and the agentic mode will start it beside a chat that can be used while it loads.
- The links between them are plain links, so each mode opens as a page of its own and changing mode starts afresh: the file and everything made from it are dropped. The manual page's "Change mode" asks first when a file is open, and then takes the page's place in the browser's history, so Back doesn't bring the file's page back. The loading view has the link too, for an engine that is slow or can't start, and asks nothing, since no file is open then.
- Nothing remembers the last choice.
- Until the chat is built, `/chat/` says the agentic mode isn't ready and links back, and the chooser's card says so too.

**Why:** Each mode can be linked, and neither carries the other's scripts. A visitor who hasn't chosen may leave, so about 11.7 MB of engine waits for a choice.

**Consequences:** The site's root is no longer the manual page. "Change mode" shows only where the page is under `/manual/`: served at the root by itself, by `build_site.py serve` or the static host, it has no chooser to link to.
