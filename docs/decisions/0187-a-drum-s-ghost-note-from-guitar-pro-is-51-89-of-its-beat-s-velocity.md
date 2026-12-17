# 0187. A drum's ghost note from Guitar Pro is 51/89 of its beat's velocity

- **Status:** Proposed
- **Date:** 2026-12-17

A ghost note on a drum track of a `.gp` file is written at 51/89 of the velocity its beat would have, rounded: 51 at *f*, where a normal hit is 89, and 58 at *ff*. On a guitar, and in plain MIDI, a ghost note is one step of the dynamics softer.

**Why:** Re-perform reads a group of hits as soft when it is at most 60% as loud as the normal ones. One dynamic step is 85% at *f*, so it took the ghosts for the normal hits and the backbeats for accents. A fixed number of steps isn't enough either: three are 57% at *f* and 63% at *ff*. A ratio holds at every dynamic.

**Consequences:** Guitar Pro's own MIDI export plays a ghost as loud as any other note, so there is no figure of its own to keep. A ghost under a louder beat is louder too, and one at *ff* is above a normal hit at *p*.
