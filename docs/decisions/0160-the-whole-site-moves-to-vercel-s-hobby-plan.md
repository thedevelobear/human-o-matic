# 0160. The whole site moves to Vercel's Hobby plan

- **Status:** Proposed
- **Date:** 2026-12-15

- Both modes are one Next.js app on Vercel's Hobby plan, on the owner's existing account, which holds another project. The move is M9's last PR. Until then the static site on Netlify stays as it is.
- The project's Node is 26.x, Vercel's default, the major version of `.nvmrc`.

**Why:** It is the platform of Next.js and the AI SDK, so streaming, the chat's route and AI Gateway come with the fewest unknowns, the gateway can take the project's own identity in place of a stored key, and a limit pauses the site rather than billing it.

**Consequences:** Hobby's limits are the team's, not the project's: going past one can pause every project on the account, and a paused Hobby team doesn't resume on its own. AI Gateway's monthly free credit is one per team too. Vercel picks Node's minor version itself, so it can differ from `.nvmrc`'s. A deploy from the command line uploads at most 100 MB of source. Netlify's `_headers` ([ADR 0119](0119-the-build-writes-netlify-s-headers-with-hsts-for-a-year-and-fails-on-a-file-of-10-mb-or-more.md)) goes with the move. Hobby is for personal, non-commercial use.
