# 0198. Odin III's keys and the pitch wheel are read back as their nearest technique

- **Status:** Proposed
- **Date:** 2026-12-18

What each key below Odin III's lowest note reads back as is data, `read` in `data/guitars/odin-iii.toml`, as section 4 of the Guitar Pro plan gives it, with these choices of this app's:
- Every mute depth is a palm mute, and keeps its stroke only when it is up, since 28 is the down stroke's and the one held with no stroke. A dead note keeps its stroke.
- 8 is the note and the fifth above it, listed. 16 and 17 are a whole-tone bend reaching its top at a quarter of the note, and at its end, unheard.
- Velocity with no key held plays its band: up to 14 a dead note, 15 to 34 a palm mute, and 127 a pinch harmonic. A note held at 35, the softest Odin III is sent, is *ppp*.
- A string key goes with the notes struck at its tick or up to a 32nd after it, once, and a chord's keys with its notes in the order of their pitches. A key whose string can't reach its note is ignored.
- The pitch wheel on a note that turns back three times or more is a vibrato, slight up to 0.375 of a semitone each way and wide beyond. Otherwise it is a bend along where it starts, its first turn and where it stops, 100 to a whole tone. A long note's slide out, which Odin III plays on the wheel, comes back as such a bend.

**Why:** each is the nearest Guitar Pro has to what the key plays, and what a song taken from Guitar Pro to Odin III and back needs to come back as it went.

**Consequences:** the bend shapes and the long slide out are checked by ear at M10's gate.
