# 0198. Odin III's keys and the pitch wheel are read back as their nearest technique

- **Status:** Accepted
- **Date:** 2026-12-18

What each key below Odin III's lowest note reads back as is data, `read` in `data/guitars/odin-iii.toml`, as section 4 of the Guitar Pro plan gives it, with these choices of this app's:
- Every mute depth is a palm mute, and keeps its stroke only when it is up, since 28 is the down stroke's and the one held with no stroke. A dead note keeps its stroke.
- 8 is the note and the fifth above it, listed. 16 and 17 are a whole-tone bend reaching its top at a quarter of the note, and at its end, unheard.
- Velocity with no key held plays its band: up to 14 a dead note, 15 to 34 a palm mute, and 127 a pinch harmonic. A note held at 35, the softest Odin III is sent, is *ppp*.
- A string key goes with the notes struck at its tick or up to a 32nd after it, once. A chord's keys choose its strings, one for each note, and where they fit its notes in more than one way with frets of 0 to 24, the way within a four-fret stretch and nearest the hand in the chords before and after it is taken, as [ADR 0201](0201-strings-and-frets-go-where-the-hand-moves-least.md) measures it, not the order of the pitches. A key whose string can't reach its note is ignored for that note, which takes a string of its own: as few notes as must share a string, then as many as can are on strings their keys choose. A brushed chord's keys are struck with each of its notes, so each goes with its own.
- 21 on a note whose pitch an open string has as an overtone is a natural harmonic at the place Guitar Pro's files write it: 12, 7, 5, 4, 3.2, 5.8 or 2.4 for the second overtone to the eighth, with the nearest whole fret.
- The pitch wheel on a note that turns back three times or more is a vibrato, slight up to 0.375 of a semitone each way and wide beyond. Otherwise it is a bend along where it starts, its first turn and where it stops, 100 to a whole tone. A long note's slide out, which Odin III plays on the wheel, comes back as such a bend.

**Why:** each is the nearest Guitar Pro has to what the key plays, and what a song taken from Guitar Pro to Odin III and back needs to come back as it went.

**Consequences:** taken from Guitar Pro to Odin III and back, a chord struck at once keeps its pitches and the strings it is on, but not always which note is on which: a crossed chord written far from where the hand is, or a plain one whose crossed order is nearer it, comes back in the other order. Sent to Odin III again, it plays the same notes on the same strings. A slurred chord paired the other way joins its notes to others on their strings, so sent again it may be held into them, or keyed, otherwise. The bend shapes and the long slide out are checked by ear at M10's gate.
