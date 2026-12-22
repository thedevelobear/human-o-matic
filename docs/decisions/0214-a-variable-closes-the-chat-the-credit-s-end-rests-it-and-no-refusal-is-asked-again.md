# 0214. A variable closes the chat, the credit's end rests it, and no refusal is asked again

- **Status:** Proposed
- **Date:** 2026-12-22

- **`CHAT_CLOSED`,** set to anything, "0" and "false" too, closes the chat: the route answers that the agentic mode is closed for now. The manual mode never asks the route.
- **The free credit's end** is the gateway's `402`, and the chat then says that it rests until next month. So does a `402` of a budget. The log has the gateway's type, which tells them apart.
- **A refusal is never asked again by itself.** The AI SDK's retries are off, for every error. When the provider stops a reply for its content, finish reason `content-filter`, the reply ends with "I can only help with the feel of drum MIDI."
- Each of these lines, but the last, ends with "The manual mode works as before.", and the page then has "Work manually" in place of "Try again".
- There is no rule in Vercel's firewall and no BotID.

**Why:** A switch that a wrong value leaves open is no switch. A retry of a `429` spends the same limit, and one of a refusal gets the same answer. With no retries, a count of the site's cap is a request to the model, but for a call that doesn't fit its tool.

**Consequences:** A passing error of the gateway's shows "Try again" at once. The switch and the cap are seen at the next message, and not as the page opens. No `402` of a spent credit has been seen yet: its handling follows the gateway's documentation. A firewall rule or a challenge can be added if abuse shows up.
