# 0188. Guitar Pro drums that a kit plays with one note at one tick are one note, the louder

- **Status:** Accepted
- **Date:** 2026-12-17

In a drum file made from a `.gp`, two drums that the chosen kit plays with one note at one tick are written as one note, at the louder velocity. The page lists it by track and bar. Guitar and plain MIDI tracks already do this. The Remap tab and the `remap` tool are unchanged, and keep every note ([ADR 0130](0130-a-remap-keeps-every-note-s-tick-length-and-velocity-and-changes-only-its-pitch-and-channel.md)).

**Why:** A note struck twice at one tick sounds once or doubled, as the drum library decides, and its second note off can cut it. A remap promises to keep every note of a MIDI file. A conversion from notation makes a new file, and promises the song.

**Consequences:** The file can hold fewer notes than the score. Taken back to Guitar Pro, the two drums are one.
