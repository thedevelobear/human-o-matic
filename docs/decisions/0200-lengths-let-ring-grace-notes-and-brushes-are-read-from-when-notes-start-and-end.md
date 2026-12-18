# 0200. Lengths, let ring, grace notes and brushes are read from when notes start and end

- **Status:** Proposed
- **Date:** 2026-12-18

- **An end** snaps to the grid of the beat it falls in that has every onset of that beat, as `normalize/grid.py` scores grids, the 16th unless another saves more than its penalty. One that ends within a 32nd of the next onset, that included, as played or once snapped, is closed up to it, one past it is cut there, and none is shorter than a 32nd.
- **Let ring:** a note that sounds on past the next onset by more than a 16th, the most `to_midi.py` lets a slurred note sound into the next.
- **A grace note** is one that ends before the next onset, or is slurred into it, which comes under 45 ms later by a gap that isn't a step of a grid, as Re-perform reads flams, in a run of them no longer than a 16th ([ADR 0203](0203-notes-closer-than-a-32nd-snap-to-32nds-and-notes-that-meet-are-listed.md)). Each set of them struck at once, within the limb window on drums or pitches of their own, a note's while those before still sound, is a grace beat of its own, written as a 32nd before the beat. A slur goes on through them as `to_midi.py` plays it: a note's origin is on its string in the grace notes before its beat, or else in the beat just before. A hammer-on or pull-off with neither is picked, and listed.
- **A brush:** a chord whose notes each come under 45 ms after the one before, while those before still sound, is struck at its first note, brushed down when its pitches rise and up when they fall.
- **Values** are the longest plain or dotted ones that fit, or triplets for a length that isn't a whole number of 256ths, tied over bar lines. A tied note holds its vibrato, let ring and palm mute on each tie, and ends with its slide out or slur.

**Why:** the plan's section 5 gives onsets and the 32nd; these are the smallest rules that bring a song from `to_midi.py` back as it was written.

**Consequences:** a grace note alone, which `to_midi.py` plays a 32nd before its beat, comes back as a 32nd note at any tempo, since that gap is a step of the grid. Two or more come back as grace notes from 84 BPM, where each 64th is under 45 ms. A drum's, 25 ms apart, come back as grace notes under 187.5 BPM: faster, 25 ms is within 15 ms of a 32nd, a step of the grid, so they are notes.
