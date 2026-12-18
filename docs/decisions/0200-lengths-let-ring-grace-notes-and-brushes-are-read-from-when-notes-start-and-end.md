# 0200. Lengths, let ring, grace notes and brushes are read from when notes start and end

- **Status:** Proposed
- **Date:** 2026-12-18

- **An end** snaps to the grid of the beat it falls in that has every onset of that beat, as `normalize/grid.py` scores grids, the 16th unless another saves more than its penalty. One within a 32nd of the next onset, that included, is closed up to it, one past it is cut there, and none is shorter than a 32nd.
- **Let ring:** a note that sounds on past the next onset by more than a 16th, the most `to_midi.py` lets a slurred note sound into the next.
- **A grace note** is one that ends before the next onset, which comes under 45 ms later by a gap that isn't a step of a grid, as Re-perform reads flams. It is written as a 32nd before the beat.
- **A brush:** a chord whose notes each come under 45 ms after the one before, while those before still sound, is struck at its first note, brushed down when its pitches rise and up when they fall.
- **Values** are the longest plain or dotted ones that fit, or triplets for a length that isn't a whole number of 256ths, tied over bar lines. A tied note holds its vibrato, let ring and palm mute on each tie, and ends with its slide out or slur.

**Why:** the plan's section 5 gives onsets and the 32nd; these are the smallest rules that bring a song from `to_midi.py` back as it was written.

**Consequences:** a 32nd grace note at a slow tempo, over 45 ms, comes back as a 32nd note.
