# 0185. Plain MIDI bends within two semitones and sends no range message

- **Status:** Accepted
- **Date:** 2026-12-17

Bends, slides, vibrato and the tremolo bar in a plain MIDI file assume a pitch wheel with a range of two semitones each way, and the file doesn't set one. A bend wider than that stops at the limit. A slide wider than that goes as far as the wheel does, and the note it slides to is struck anew. Both are listed.

**Why:** Two semitones is the General MIDI default, so the likeliest range of an instrument told nothing. Not every instrument follows the message that sets a range, and one that does would keep the new range for the rest of the song. A wrong range puts every bend out of tune, while a bend cut short is listed.

**Consequences:** A full bend is exact, and wider ones aren't. An instrument set to another range bends too far or too little until it is set to two.
