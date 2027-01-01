# 0173. The route reads its model from CHAT_MODEL, with no default, and says in the chat when it or the key is missing

- **Status:** Accepted. Its line that the route keeps nothing is amended by [ADR 0211](0211-the-chat-s-limits-are-counted-in-upstash-redis-and-a-site-without-it-keeps-the-chat-closed.md). The evals' choice of a model, which it waits for, is [ADR 0217](0217-the-chat-s-model-is-deepseek-v4-1-flash-chosen-on-one-run-a-case-and-the-jailbreak-has-no-rubric.md), and the code still names none
- **Date:** 2026-12-15

- `site/app/api/chat/route.ts` passes the ID in the environment variable `CHAT_MODEL` to AI Gateway. The code names no model, until the evals choose one. The gateway's key is `AI_GATEWAY_API_KEY`, which the AI SDK reads itself. Locally both are in `site/.env.local`. Git ignores every `.env*` file.
- With no model, no key, or a key the gateway refuses, the chat shows a sentence saying so. So it does for a model the gateway doesn't have, for too many requests, and for any other error, always in the site's own words, never the provider's. A `403` isn't the key's: the gateway sends it while the account has no payment method, which its free credit needs, or for a model the account may not use, so the chat names those two.
- The route keeps nothing. It logs an error's name, its status and the gateway's type for it, such as `customer_verification_required`, in place of the SDK's default, which logs the whole error with the request in it. A type that isn't a plain identifier, small letters and underscores, is left out. Tests hold the key and the conversation out of every refusal and of the server's output.
- `pnpm start` and `pnpm dev` listen on 127.0.0.1 alone. The route answers only when `Origin` names the host it is asked at, which stops other sites' pages. Any other client sets both headers as it likes.

**Why:** A default would be a choice made before the suite has compared any model. A provider's error can quote the request, or the key. Its type can't, and it says which of a status's causes it was. On every interface, anyone on the same network could spend the key.

**Consequences:** A server set up wrongly is found by asking, not as it starts.
