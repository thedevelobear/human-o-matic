# 0171. The agent asks a round at once in words, and the count of six calls starts again at a change the user applied

- **Status:** Proposed
- **Date:** 2026-12-16

- The agent writes a round's questions in one short message, numbered when there are several, and the user answers in their own words in the composer. There is no question card, no button and no tool to ask with.
- It asks nothing that the user has already said. Each question `get_sections` suggests still gets an answer, from the user's words, from "your call" or by being asked ([ADR 0113](0113-there-is-no-question-budget-questions-are-asked-as-the-engine-suggests-them-counted-and-never-limited.md)). One about feel that the user leaves out of an answer is taken as "your call", and the agent says so. What the agent can't decide, remap or re-perform, the kits, the tempo or the drum track, is asked again instead. Remap or re-perform is always asked ([ADR 0132](0132-the-skill-asks-first-whether-to-remap-only-or-re-perform.md)), in the first round, before the kits.
- What the file leaves open, the requests in `decisions`, is asked the same way, with the answer their facts suggest, if they suggest one, and never values made up to choose from. "Answer in a form", closed until the user opens it, holds the manual page's form for them, for a long list. It isn't there while a reply comes or a change is proposed.
- The chat shows no count of questions, unlike [ADR 0090](0090-the-skill-counts-its-questions-the-confirmation-batch-as-one.md). Only the model could count questions in its own text, and its count couldn't be checked. The count limits nothing.
- **The step limit:** the route counts the calls in the conversation it is sent since the user's last act: their last message, or the last change they applied. While they are 6 or fewer, it asks the model again. Once they are more, it asks no model and replies "That took too many steps; say what to do next." So a seventh call still runs, and more when the reply that goes past 6 holds several.
- The 6 is a start: the evals measure what the questions need, and may change it.

**Why:** A question a card, each with its buttons, takes as many clicks as the manual page, where the chat is for saying it in a sentence. A tool to ask with, beside the page's form, asked for one fact twice. Changes applied with one Enter are the user's answer as a message is, and the round after them needs its own calls.

**Consequences:** Whether a round is whole, and whether the agent asks again what it was told, rests on the model, so the evals check both. The limit bounds the requests to the model, and not the calls in one reply, each of which the page checks and runs, or proposes, all the same. The conversation comes from the page, so the count holds an agent that loops, not a client that lies. The rate limits hold that one.
