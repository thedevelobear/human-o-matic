# 0189. The Guitar Pro tab has a file of its own, and "Delete my file now" clears both

- **Status:** Accepted. Its two files are amended by [ADR 0207](0207-the-midi-form-is-a-row-for-each-file-and-a-changed-row-drops-its-answers-and-its-track-s-unclear-beats.md)
- **Date:** 2026-12-17

- **Two files:** the page holds one MIDI file, which Re-perform and Remap share ([ADR 0136](0136-the-remap-tab-shares-the-page-s-one-file-reads-the-worker-s-remap-reply-before-its-file-and-names-it-remapped.md)), and one `.gp`, the third tab's. Choosing one leaves the other as it is. "Delete my file now" ends the engine, which clears both and everything made from them, the links to the visit's downloads included.
- **The flow:** as Remap's: one card with the file, what plays each track, and "Convert". The requests that came up show below it, under their track, and "Convert" sends again with every answer so far. Then the card lists what was changed or left out, and "Download the zip" takes the button's place.
- **What plays a track:** a drum track takes a kit or Skip, and any other takes Skip, a guitar or plain MIDI. The `guitar-pro` kit is what keeps a drum track's own numbers.
- **The last kit chosen** is the last one chosen on this tab in this visit, since the page stores nothing. Until there is one, a drum track has no guess, and the user chooses before converting. A kit chosen for one drum track also fills the others that have none.
- **A changed instrument** drops that track's answers and the result, and keeps the other tracks' answers.
- **A guitar that can't play a track's notes** is refused under that track, and the other tracks are still converted and asked about.
- **`from_map`,** another kit to read the file with, isn't offered: a `.gp` names its drums itself.

**Why:** The two sides convert different songs, and a conversion made into a MIDI file can go through Re-perform next, so neither should clear the other. One button that deletes everything is the promise the page already makes.

**Consequences:** The page can hold two songs at once, and its delete and "Change mode" dialogs speak for both.
