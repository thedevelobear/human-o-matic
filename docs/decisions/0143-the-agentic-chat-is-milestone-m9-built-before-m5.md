# 0143. The agentic chat is milestone M9, built before M5

- **Status:** Proposed
- **Date:** 2026-12-13

- A new screen of the site lets the user choose a manual or an agentic workflow. Manual is the site's existing flow. Agentic is a chat in which the user describes the feel they want and an LLM agent calls human-o-matic's tools, each change after the user's approval. This is milestone M9 of the app's plan, planned in [`docs/plans/2026-12-13-agentic-chat.md`](../plans/2026-12-13-agentic-chat.md).
- M9 is built now, after M8 and before M5, which stays not started.
- Its gate is the owner's end-to-end check of the agentic mode, with what the M9 plan adds to it.

**Why:** The chat lets a musician say what they want in their own words, as the skill lets a Claude Code user do, without Claude Code. M5 is an experiment that may be archived.

**Consequences:** `AGENTS.md`'s rule that milestones are done in order gets a third exception, beside M7's ([ADR 0117](0117-m7-is-built-before-m5.md)) and M8's ([ADR 0129](0129-kit-remap-is-milestone-m8-built-before-m5-in-three-prs-with-its-gate-after-the-agreed-maps.md)). Everything the M9 plan lists as open waits for the owner's answers, each recorded as an ADR, before the code that depends on it.
