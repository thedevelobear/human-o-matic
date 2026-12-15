# 0171. The agent asks with an ask tool, drawn as a card, and an answer counts as the user's message for the limit of six calls

- **Status:** Proposed
- **Date:** 2026-12-15

- The agent has a tool `ask(question, options)`. The page draws it as a card with each option as a button, "your call" and a field for the user's own words, and returns the answer. A question in plain text still works: the user answers it in the composer.
- The page shows how many questions `ask` has asked, and limits none ([ADR 0113](0113-there-is-no-question-budget-questions-are-asked-as-the-engine-suggests-them-counted-and-never-limited.md)). A question in plain text isn't counted, so the prompt has the agent ask with `ask`.
- **The step limit:** one message of the user's leads to at most 6 calls of the agent's, to start. The route counts the calls in the conversation it is sent since the user's last message, and after a seventh it asks no model and replies "That took too many steps; say what to do next." An answered `ask` counts as the user's message, so the count starts again after it.
- The evals measure what the questions need, and may change the 6.

**Why:** Buttons make the vocabulary's answers a click, as the manual page has them. Each answer to an `ask` is the result of a call, not a message, so without the last rule a round of questions would reach the limit by itself, though the user had answered every one.

**Consequences:** The conversation comes from the page, so the count holds an agent that loops, not a client that lies. The rate limits hold that one.
