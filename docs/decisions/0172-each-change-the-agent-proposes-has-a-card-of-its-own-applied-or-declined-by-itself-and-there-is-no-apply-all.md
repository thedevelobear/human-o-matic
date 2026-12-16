# 0172. Each change the agent proposes has a card of its own, applied or declined by itself, and there is no "Apply all"

- **Status:** Proposed
- **Date:** 2026-12-15

- A call that changes the session, `open_session`, `update_sections`, `set_hit_types`, `set_style`, `set_section_controls`, and `render` with a `take`, shows a card and runs only when the user clicks Apply on it. Several at once are as many cards. No button applies more than one.
- The page's code writes the card's words from the call's arguments, once the route has checked them against the tool's schema, and the exact arguments are a click away. The model's words are never in it.
- "Not this" returns "the user declined", with what the user typed, if anything. A call still waiting when the user writes the next message, stops the reply, tries again after an error or attaches another file is closed and never runs. The first file closes none, since no call was about another.
- A call runs at most once, known by its ID. The route gives a call another ID when the conversation already has its own, since a model may count its calls from 0 in each reply.
- A call that another file, or "Delete my file now", overtakes as it runs gives the agent no reply, so nothing is sent until the user writes.
- A download's card gives only the file it describes. A change to the session withdraws the card of the humanized file, and another `remap` that of the remapped one: its button goes, and the user asks for the file again.
- A form the page draws for an open request is the user's own answer, so it runs with no card, and the agent is told what it set.

**Why:** The user approves what will run, whatever a model talked into a change says of it. An "Apply all" would be clicked without reading, on the changes most worth reading. The engine keeps one state of a session and not the one a card was drawn from, so an old card can't give its file again, and one rule serves both kinds.

**Consequences:** A round that sets several groups takes a click for each. The prompt has the agent set a group's repeats in one call.
