# 0211. The chat's limits are counted in Upstash Redis, and a site without it keeps the chat closed

- **Status:** Proposed
- **Date:** 2026-12-22

- The counts of the chat's limits ([ADR 0212](0212-the-chat-s-limits-are-by-client-and-for-the-site-whose-daily-cap-is-a-variable.md)) are in Upstash Redis, added through Vercel's marketplace, with `@upstash/ratelimit` 2.2.4 and `@upstash/redis` 1.41.1. `site/app/api/chat/store.ts` holds them.
- The route reads the store's address and token from `KV_REST_API_URL` and `KV_REST_API_TOKEN`, the names the marketplace's integration sets, and from no other.
- **With no store,** the chat runs with no limits when it is asked at `127.0.0.1` or `localhost`, and is closed under any other name, and on Vercel, which sets `VERCEL`, under every name. **With a store that fails** or doesn't answer in 5 seconds, the request is refused, where the library would let it by.
- A client is known by `x-forwarded-for`, which Vercel writes over whatever the client sends. The address is part of a count's key, which goes with its window, a minute or a day. The library's analytics and the client's telemetry are off.
- This amends [ADR 0173](0173-the-route-reads-its-model-from-chat-model-with-no-default-and-says-in-the-chat-when-it-or-the-key-is-missing.md)'s line that the route keeps nothing: it keeps these counts, and nothing of a conversation.

**Why:** Serverless instances share no memory, so a count needs a store. Vercel's firewall can count by the minute with none, but not by the day nor for the whole site. Only the limits guard the month's free credit on a public site, so a missing or failing store closes the chat. The name a page is asked at tells a site from a local run with no setting to forget, and `VERCEL` covers a client that makes that name up.

**Consequences:** Upstash's trouble closes the chat, and Manual goes on. Upstash holds addresses for up to a day, which the notice says. Its free plan gives 500,000 commands a month and one database, as its pricing page had it on 2026-12-22. Behind another proxy than Vercel's, the header would be the client's to choose.
