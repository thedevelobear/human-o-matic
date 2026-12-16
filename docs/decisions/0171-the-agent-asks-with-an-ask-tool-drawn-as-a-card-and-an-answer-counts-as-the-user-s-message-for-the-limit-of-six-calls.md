# 0171. The agent asks with an ask tool, drawn as a card, and an answer counts as the user's message for the limit of six calls

- **Status:** Proposed
- **Date:** 2026-12-15

- The agent has a tool `ask(question, options)`. The page draws it as a card with each option as a button, "your call" and a field for the user's own words, and returns the answer. A question in plain text still works: the user answers it in the composer.
- The page shows how many questions `ask` has asked, and limits none ([ADR 0113](0113-there-is-no-question-budget-questions-are-asked-as-the-engine-suggests-them-counted-and-never-limited.md)). A question in plain text isn't counted, so the prompt has the agent ask with `ask`.
- **The step limit:** the route counts the calls in the conversation it is sent since the user's last message. While they are 6 or fewer, it asks the model again. Once they are more, it asks no model and replies "That took too many steps; say what to do next." So a seventh call still runs, and more when the reply that goes past 6 holds several. An answered `ask` counts as the user's message, so the count starts again after it.
- The 6 is a start: the evals measure what the questions need, and may change it.

**Why:** Buttons make the vocabulary's answers a click, as the manual page has them. Each answer to an `ask` is the result of a call, not a message, so without the last rule a round of questions would reach the limit by itself, though the user had answered every one.

**Consequences:** The limit bounds the requests to the model, and not the calls in one reply, each of which the page checks and runs, or shows as a card, all the same. The conversation comes from the page, so the count holds an agent that loops, not a client that lies. The rate limits hold that one.
