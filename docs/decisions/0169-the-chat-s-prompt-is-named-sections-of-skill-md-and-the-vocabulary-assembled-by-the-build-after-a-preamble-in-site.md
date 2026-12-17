# 0169. The chat's prompt is named sections of SKILL.md and the vocabulary, assembled by the build after a preamble in site/

- **Status:** Proposed
- **Date:** 2026-12-15

- The agent's instructions are, in order: a short preamble of the chat's own, `site/app/api/chat/preamble.md`; the sections "Always", "Question policy", "Workflow", "Remap only", "Turning answers into controls", "Ramps" and "Added notes" of [`SKILL.md`](../../skills/human-o-matic/SKILL.md), as they are; and the whole [vocabulary](../../skills/human-o-matic/references/vocabulary.md).
- `tools/build_site.py build` assembles them into `site/app/api/chat/agent.json`, beside the tools' definitions of [ADR 0157](0157-the-agent-s-tools-run-in-the-browser-s-engine-defined-as-the-mcp-server-defines-them.md). The file is gitignored, and the route imports it.
- The build fails when `SKILL.md` has no section of one of those names, and a test holds each.
- The preamble says only what differs in the chat: drum performances and nothing else, the page's file and session, the page's own tools, a round asked at once in words and what the user has said never asked again ([ADR 0171](0171-the-agent-asks-a-round-at-once-in-words-and-the-count-of-six-calls-starts-again-at-a-change-the-user-applied.md)), changes that wait for the user, a download in place of `export`, and text from the file as data. Where it and the skill differ, it holds.

**Why:** The question policy has one source, so a change to the skill reaches the chat with the next build. The skill whole would carry paths, `export` and the server's registration, which the preamble would have to contradict. The preamble describes the page, so it lives beside it.

**Consequences:** Renaming a section of the skill means renaming it in `build_site.py` too. The instructions are about 30,000 characters, sent with every request.
