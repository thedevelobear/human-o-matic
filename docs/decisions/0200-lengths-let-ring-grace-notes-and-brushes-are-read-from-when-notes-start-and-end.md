# 0200. Lengths, let ring, grace notes and brushes are read from when notes start and end

- **Status:** Proposed
- **Date:** 2026-12-18

- **An end** snaps to the grid of the beat it falls in that has every onset of that beat, as `normalize/grid.py` scores grids, the 16th unless another saves more than its penalty. One that ends within a 32nd of the next onset, that included, as played or once snapped, is closed up to it, one past it is cut there, and none is shorter than a 32nd.
- **Let ring:** a note that sounds on past the next beat's last note struck by more than a 16th, the most `to_midi.py` lets a slurred note sound into the next, which in a brush is struck after its first.
- **A grace note** is one that ends before the next onset, or is slurred into it, which comes under 45 ms later by a gap that isn't a step of a grid, as Re-perform reads flams, in a run of them no longer than a 16th ([ADR 0203](0203-notes-closer-than-a-32nd-snap-to-32nds-and-notes-that-meet-are-listed.md)). Each set of them struck at once, within the limb window on drums or pitches of their own, a note's while those before still sound, past its middle where it is slurred, is a grace beat of its own, written as a 32nd before the beat. A slur goes on through them, and through notes on other strings, as `to_midi.py` plays it: a note's origin is the last note on its string while no rest comes between. A hammer-on or pull-off with none is picked, and a legato slide with none is left out, each listed.
- **A brush:** a chord whose notes each come under 45 ms after the one before, while those before still sound, past its middle where it is slurred, is struck at its first note, brushed down when its pitches rise and up when they fall. `to_midi.py` holds a slur's origin at most halfway into it, so a note slurred from one of them is struck apart, and a fast run of hammer-ons stays notes.
- **Values** are the longest plain or dotted ones that fit, or triplets for a length that isn't a whole number of 256ths, tied over bar lines. A tied note holds its vibrato, let ring and palm mute on each tie, and ends with its slide out or slur.

**Why:** the plan's section 5 gives onsets and the 32nd; these are the smallest rules that bring a song from `to_midi.py` back as it was written.

**Consequences:** what comes back from `to_midi.py` as grace notes, and from what tempo to what:
- A grace note alone, played a 32nd before its beat, is a 32nd note at any tempo, since that gap is a step of the grid.
- Two, played as 64ths, are grace notes from 84 BPM, where a 64th is under 45 ms, to under 250 BPM, where it comes within 15 ms of a 32nd. Faster, they are notes closer than a 32nd, struck at once and listed ([ADR 0203](0203-notes-closer-than-a-32nd-snap-to-32nds-and-notes-that-meet-are-listed.md)).
- Three to eight, played as 128ths, are grace notes from 42 BPM, where a 128th is under 45 ms, to under 375 BPM, where it is 5 ms, and so struck at once.
- A drum's, 25 ms apart, are grace notes under 187.5 BPM, where 25 ms comes within 15 ms of a 32nd, and only while the run takes no more than a 16th: up to 150 BPM for four, 120 for five, 100 for six, 85 for seven and 75 for eight. Past those, they are notes, snapped as any note and asked about where their grid is unclear.
