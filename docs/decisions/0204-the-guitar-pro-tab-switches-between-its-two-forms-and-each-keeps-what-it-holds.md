# 0204. The Guitar Pro tab switches between its two forms, and each keeps what it holds

- **Status:** Proposed
- **Date:** 2026-12-19

The Guitar Pro tab opens with a two-way switch at its top, "Guitar Pro → MIDI" and "MIDI → Guitar Pro", the design's row of option buttons over native radios, with the first shown. Each form keeps its files, choices, answers and result while the other is shown, and only the shown one is drawn. The second form asks the worker for its guitars' and the bass's tunings the first time it is shown.

**Why:** The two forms convert different songs in opposite directions, so a user can go between them without losing either. Radios are what a choice of one view of two is, and the keyboard moves between them.

**Consequences:** The tab can hold a `.gp` and several MIDI files at once, which "Delete my file now" and the dialogs speak for ([ADR 0207](0207-the-midi-form-is-a-row-for-each-file-and-a-changed-row-drops-its-answers-and-its-track-s-unclear-beats.md)).
