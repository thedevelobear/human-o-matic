# 0196. A note out of reach of every string refuses its row

- **Status:** Accepted
- **Date:** 2026-12-18

A guitar's or a bass's note that no string of its tuning plays between fret 0 and fret 24, the blank project's, refuses its row, naming the bar, and the song isn't written. The user chooses another tuning or another type of row.

**Why:** a note below the lowest string, or past the last fret, has no place in the score without moving it, and the form can offer another tuning.

**Consequences:** real Guitar Pro files hold negative frets, so one taken to MIDI and back may be refused in its own tuning.
