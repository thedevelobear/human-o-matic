# 0203. Notes closer than a 32nd snap to 32nds, and notes that meet are listed

- **Status:** Proposed
- **Date:** 2026-12-18

Read from MIDI, a run of notes each under 45 ms after the one before, by a gap that isn't a step of a grid, is grace notes only while its first starts no more than a 16th before the note it leads to. A longer run, such as 64ths, is notes, and they snap to the grid like any other, 32nds at the finest. Notes under half a 32nd apart are one chord, so notes a 64th apart are not, and a guitar's are one only while those before still sound. Notes struck apart that snap to one step of the grid are struck at once, and the beat is listed by its bar. Two on one pitch, or on one drum, are then one note, the louder, also listed.

**Why:** Guitar Pro's shortest grid here is the 32nd. Writing a run of 64ths as grace notes would hide it as ornaments, so the run is kept as notes, and whatever it loses is listed.

**Consequences:** sixteen 64ths at 200 BPM come back as eight 32nds, listed. `to_midi.py` plays up to eight grace notes on a string within a 16th before their beat, so they come back as grace notes. A lone one is the exception: it is a 32nd before its beat, a step of the grid ([ADR 0200](0200-lengths-let-ring-grace-notes-and-brushes-are-read-from-when-notes-start-and-end.md)). A drum's grace notes are 25 ms apart, so at 200 BPM four or more take longer than a 16th and come back as notes.
