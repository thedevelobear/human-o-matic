# 0218. The chat's notice names no AI provider

- **Status:** Proposed
- **Date:** 2027-01-01

The chat's notice stays as it is now that the model is chosen ([ADR 0217](0217-the-chat-s-model-is-deepseek-v4-1-flash-chosen-on-one-run-a-case-and-the-jailbreak-has-no-rubric.md)): it says "an AI provider" and names none. The route pins no provider.

**Why:** The gateway serves the model through several providers, so a name could be wrong for any one message, and "an AI provider" is true whichever serves it.

**Consequences:** A user can't tell from the notice which provider gets their messages. If the route ever pins one, the notice can name it.
