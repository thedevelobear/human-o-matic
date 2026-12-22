# 0212. The chat's limits are by client and for the site, whose daily cap is a variable

- **Status:** Proposed
- **Date:** 2026-12-22

| Who | Limit |
|---|---|
| A client's address | 10 messages a minute |
| | 60 requests a minute |
| | 200 requests a day |
| The whole site | 300 requests a day, or `CHAT_DAILY_CAP` |

- Every request of the page counts toward its client's, a tool's result as a message does. One that the minute refuses doesn't count toward the day. The site's cap counts only what goes on to the model.
- `CHAT_DAILY_CAP` is a whole number. 0 lets nothing by, and anything else than a whole number gives 300.
- Windows are fixed: a minute of the clock, and a day of UTC.
- Past the minute the chat says to wait a minute. Past the day it says to come back tomorrow, and past the site's cap that it rests until tomorrow, and offers the manual mode.

**Why:** Each result of a tool is a request, so a song takes about 30. The cap spreads the month's free credit, and is a variable so that it changes with no code.

**Consequences:** The numbers are a start, to adjust from the first weeks' counts. One client can take two thirds of the site's day. A model that first makes a call that doesn't fit its tool is asked again within the same request, up to 6 times, which counts once. A change of a variable on Vercel takes a redeploy.
