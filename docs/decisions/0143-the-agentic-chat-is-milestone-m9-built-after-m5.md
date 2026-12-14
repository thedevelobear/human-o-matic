# 0143. The agentic chat is milestone M9, built after M5

- **Status:** Proposed
- **Date:** 2026-12-13

- A new screen of the site lets the user choose a manual or an agentic workflow. Manual is the site's existing flow. Agentic is a chat in which the user describes the feel they want and an LLM agent calls human-o-matic's tools, each change after the user's approval. This is milestone M9 of the app's plan, planned in [`docs/plans/2026-12-13-agentic-chat.md`](../plans/2026-12-13-agentic-chat.md).
- M9 is built after M5, in the plan's order, so it is no exception to the rule that milestones are done in order.
- Its gate is the owner's end-to-end check of the agentic mode, with what the M9 plan adds to it.

**Why:** The chat lets a musician say what they want in their own words, as the skill lets a Claude Code user do, without Claude Code. M5 is to be a short milestone and comes first in the plan's order.

**Consequences:** `AGENTS.md`'s rule that milestones are done in order keeps its two exceptions, M7's ([ADR 0117](0117-m7-is-built-before-m5.md)) and M8's ([ADR 0129](0129-kit-remap-is-milestone-m8-built-before-m5-in-three-prs-with-its-gate-after-the-agreed-maps.md)). M9's PRs start after M5, when the owner says so. Everything the M9 plan lists as open waits for the owner's answers, each recorded as an ADR, before the code that depends on it.
