# 0191. The size of a .gp file is its one limit

- **Status:** Accepted
- **Date:** 2026-12-17

A `.gp` over 2 MB is refused before anything in it is read. Its unzipped size, tracks, bars, notes and the events made from them have no limit. What makes a file valid stays checked: every number is in its range, the XML has no document type, and the song fits what a MIDI file can hold. The limits on MIDI files ([ADR 0098](0098-the-site-is-open-to-anyone-with-its-link-held-by-limits-and-keeps-no-user-s-midi.md)) are unchanged.

**Why:** A whole song is about 100 to 220 KB, and the conversion runs in the user's own browser tab.

**Consequences:** A file made to be huge once unzipped can only slow or crash the tab of the person who opened it.
