# 0201. Strings and frets go where the hand moves least

- **Status:** Proposed
- **Date:** 2026-12-18

Where no string key decides, a beat's notes take the strings that keep them within a four-fret stretch, then move the hand least, then use the lowest frets. The hand is where the last fretted notes were, on average, and an open string or a natural harmonic doesn't move it. A chord's notes go on strings of their own, in the order of their pitches unless string keys choose every one ([ADR 0198](0198-odin-iii-s-keys-and-the-pitch-wheel-are-read-back-as-their-nearest-technique.md)). Where they can't all have one, as few as must share a string, each where the hand is nearest, and the beat is listed. A natural harmonic is played at the lowest overtone a string has at its pitch, at the place Guitar Pro writes it, and listed and played plainly where none has it.

**Why:** the plan's section 5 asks for the least movement. The lowest frets settle a tie between an open string and a fretted note where the hand already is.

**Consequences:** a part played high up the neck on purpose is written there only while the notes before keep the hand there.
