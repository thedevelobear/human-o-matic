# 0193. The bass has four tunings, kept as data

- **Status:** Accepted
- **Date:** 2026-12-18

A Bass row offers four tunings, in `data/guitarpro/bass.toml`: 4str E Standard (28 33 38 43), 4str Drop D (26 33 38 43), 5str B Standard (23 28 33 38 43) and 5str Drop A (21 28 33 38 43), as Guitar Pro holds them. A bass row is plain MIDI, its notes at Guitar Pro's pitch.

**Why:** Guitar Pro places each note on a string, and a MIDI file has no tuning. Kept as data like Odin III's, a tuning is added without code.

**Consequences:** a bass tuned otherwise takes the nearest of the four that reaches its notes, or is refused ([ADR 0196](0196-a-note-out-of-reach-of-every-string-refuses-its-row.md)).
