# 0172. One Enter applies every change a reply proposes, and any other message closes them all

- **Status:** Proposed
- **Date:** 2026-12-16

- A call that changes the session, `open_session`, `update_sections`, `set_hit_types`, `set_style`, `set_section_controls`, and `render` with a `take`, runs only once the user applies it. The changes of a reply are listed in the conversation as lines of text, and applied or left together, with nothing applied by itself.
- The page's code writes the lines from each call's arguments, once the route has checked them against the tool's schema, and the exact arguments are a click away. The model's words are never in them. A call the page has no words for shows its arguments as they are, so no change is proposed without a line.
- **Applying:** Enter in the empty composer, its button, which then says Apply, or a message of only y, yes, ok, okay or apply, in any case. The calls run in the reply's order, the reads between them too. One the engine refuses doesn't stop those after it. Each line then says whether it was applied, and the agent gets each call's own reply.
- **Anything else** the user sends closes them all unrun, and goes to the agent, which is told that none ran. So do Stop, "Try again" after an error, another file and a form's message. The first file closes none, since no call was about another.
- Enter applies nothing while a reply comes or a call runs, nor from a key held down. When Stop or the form goes, the focus goes to the conversation and not to the composer, so an Enter meant for it applies nothing.
- A call runs at most once, known by its ID. The route gives a call another ID when the conversation already has its own, since a model may count its calls from 0 in each reply.
- Calls run one at a time. An applied one that waits its turn is closed as any other, and never runs. The one already on the engine is never closed, since it has run: the next message, or "Try again", waits for its reply and sends it. After another file nothing is sent until the user writes. "Delete my file now" clears the conversation, so its call has no one to answer.
- A download's line gives only the file it describes. A change to the session withdraws the line of the humanized file, and another `remap` that of the remapped one: its button goes, and the user asks for the file again.
- The form for an open request is the user's own answer, so it runs with no second approval, and the agent is told what it set.

**Why:** The user approves what will run, whatever a model talked into a change says of it. The changes of a reply are one answer to a round, so a click for each is work that tells the user nothing more, and a change to one of them is easier said than clicked. The engine keeps one state of a session and not the one a line was drawn from, so an old line can't give its file again, and one rule serves both kinds. A change told to the model as not run, though it has, or the other way round, would have it work from a song that isn't there.

**Consequences:** An Enter pressed without reading applies the whole reply, so each line is shown whole, a screen reader hears them with how to apply them, and they stay in the conversation, marked as applied. To keep some of a reply's changes and not others, the user says so, and the agent proposes them again.
