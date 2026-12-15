# 0172. Each change the agent proposes has a card of its own, applied or declined by itself, and there is no "Apply all"

- **Status:** Proposed
- **Date:** 2026-12-15

- A call that changes the session, `open_session`, `update_sections`, `set_hit_types`, `set_style`, `set_section_controls`, and `render` with a `take`, shows a card and runs only when the user clicks Apply on it. Several at once are as many cards. No button applies more than one.
- The page's code writes the card's words from the call's arguments, once the route has checked them against the tool's schema, and the exact arguments are a click away. The model's words are never in it.
- "Not this" returns "the user declined", with what the user typed, if anything. A call still waiting when the user writes the next message, or stops the reply, is closed and never runs.
- A form the page draws for an open request is the user's own answer, so it runs with no card, and the agent is told what it set.

**Why:** The user approves what will run, whatever a model talked into a change says of it. An "Apply all" would be clicked without reading, on the changes most worth reading.

**Consequences:** A round that sets several groups takes a click for each. The prompt has the agent set a group's repeats in one call.
