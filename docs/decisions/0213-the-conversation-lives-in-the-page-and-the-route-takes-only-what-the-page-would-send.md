# 0213. The conversation lives in the page, and the route takes only what the page would send

- **Status:** Proposed
- **Date:** 2026-12-22

- The conversation is in the page's memory and is sent whole with each request. The route takes it as untrusted and stores none of it.
- **The route refuses,** with its reason and before any model is asked: a body over 256 KB; a tool's reply over 128 KB; any other part of a message over 64 KB, such as a text of the assistant's, or a call with its arguments and its error; a role but the user's and the assistant's; a part of a type the chat doesn't send; a user's text over 500 characters; an empty message; one that repeats the message just before it, with no reply between them, whatever comes after the two; and more than 20 messages of the user's. `site/lib/limits.ts` holds them.
- The same answer to two questions, such as "your call", is no repeat.
- **A reply** of the model's is at most 4,096 tokens, its reasoning too. One cut there ends with a line that says so. The longest replies expected, a round of 12 questions, a confirmation batch of 32 beats, 20 notes and 12 conversions, or 8 groups' sets of every control with a note, are 1,300 to 3,300 characters, so at most about 1,650 tokens at 2 characters each. That is an estimate, with no model's tokenizer, and the rest is for reasoning.
- **The page** keeps to the limits on the user's messages, so that a refused one never stays in a conversation and stops it: its field takes 500 characters, the same message again after an error sends that one again, and the 21st message isn't sent and stays in the field, while the changes proposed can still be applied and the file downloaded. It says how many messages are left from the third to last. A form's answers too long for a message are told as their count. It doesn't hold the sizes: past them the user reads that the conversation is longer than the assistant can take, and starts again or works manually.
- **A track's name,** the one text of the MIDI file's own that a tool's reply gives, is put on one line and cut to 60 characters by the engine, for the MCP server, the CLI's report and the manual page too. The choice of the drum track still reads it whole.

**Why:** Any client can send any history, so its size and shape are checked where they arrive. A system message from a client would be an instruction to the model. A name of any length is room for instructions, and 60 characters still tell one track from another.

**Consequences:** A song that needs more than 20 messages starts over, or goes on in the manual mode. A song of very many dense sections can pass 128 KB in one `get_sections`, and then only the manual mode takes it: the reply is 28 KB for the build's 304-bar song.
