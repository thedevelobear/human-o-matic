# 0177. M10 is built after M9's PR 3 and before its PR 4

- **Status:** Accepted
- **Date:** 2026-12-17

M10, the Guitar Pro conversion ([ADR 0176](0176-guitar-pro-conversion-is-milestone-m10-built-after-m9-and-is-the-only-guitar-logic.md)), is built now. M9 pauses after its PR 3 and resumes with its PR 4 after M10's gate.

**Why:** The conversion saves a band hand work at every exchange of a song, and it needs nothing of M9's last four PRs.

**Consequences:** `AGENTS.md`'s rule that milestones are done in order has this exception. The tab reaches the public site only when M9's last PR moves the site to Vercel, because the one on Netlify stays as deployed ([ADR 0165](0165-the-static-version-of-the-site-goes-and-netlify-s-stays-as-deployed-until-the-move.md)). Until then it runs on localhost.
