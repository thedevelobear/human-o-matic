# 0173. The route reads its model from CHAT_MODEL, with no default, and says in the chat when it or the key is missing

- **Status:** Proposed
- **Date:** 2026-12-15

- `site/app/api/chat/route.ts` passes the ID in the environment variable `CHAT_MODEL` to AI Gateway. The code names no model, until the evals choose one. The gateway's key is `AI_GATEWAY_API_KEY`, which the AI SDK reads itself. Locally both are in `site/.env.local`. Git ignores every `.env*` file.
- With no model, no key, or a key the gateway refuses, the chat shows a sentence saying so. So it does for a model the gateway doesn't have, for too many requests, and for any other error, always in the site's own words, never the provider's.
- The route keeps nothing. It logs an error's name and status alone, in place of the SDK's default, which logs the whole error with the request in it. Tests hold the key and the conversation out of every refusal and of the server's output.

**Why:** A default would be a choice made before the suite has compared any model. A provider's error can quote the request, or the key.

**Consequences:** A server set up wrongly is found by asking, not as it starts.
