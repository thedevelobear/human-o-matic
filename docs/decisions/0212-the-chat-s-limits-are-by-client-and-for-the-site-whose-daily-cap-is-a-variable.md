# 0212. The chat's limits are by client and for the site, whose daily cap is a variable

- **Status:** Accepted
- **Date:** 2026-12-22

| Who | Limit |
|---|---|
| A client's address | 10 messages a minute |
| | 60 requests a minute |
| | 200 requests a day |
| The whole site | 300 calls of the model a day, or `CHAT_DAILY_CAP` |

- Every request of the page counts toward its client's, a tool's result as a message does. One that the minute refuses doesn't count toward the day. A message is any request but one that ends in the replies to the agent's calls, which the page sends by itself.
- The site's cap counts each call of the model, just before it is made, so one request counts more than once when the model is asked again after a call that doesn't fit its tool, up to 6 times. What the route refuses counts for nothing. A cap reached is told inside the reply's stream, so its status is 200.
- `CHAT_DAILY_CAP` is a whole number. 0 lets nothing by, and anything else than a whole number gives 300.
- Windows are fixed: a minute of the clock, and a day of UTC.
- Past the minute the chat says to wait a minute. Past the day it says to come back tomorrow, and past the site's cap that it rests until tomorrow, and offers the manual mode.

**Why:** Each result of a tool is a request, so a song takes about 30. The cap bounds what one day can spend, and is a variable so that it changes with no code.

**Consequences:** The numbers are a start, to adjust from the first weeks' counts. One client can take two thirds of the site's day. The cap doesn't make the credit last the month: 300 a day is about 9,000 calls a month, and by the plan's estimate, not measured, the credit covers some 1,500 to 5,400, so 5 to 18 days at the cap would spend it, and then the chat rests ([ADR 0214](0214-a-variable-closes-the-chat-the-credit-s-end-rests-it-and-no-refusal-is-asked-again.md)). A client that makes up the replies to calls has 60 requests a minute, not 10, and its day. A change of a variable on Vercel takes a redeploy.
