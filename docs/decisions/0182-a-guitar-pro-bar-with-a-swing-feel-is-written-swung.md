# 0182. A Guitar Pro bar with a swing feel is written swung

- **Status:** Accepted
- **Date:** 2026-12-17

A bar with a triplet feel in a `.gp` file moves the second note of each pair it swings, as Guitar Pro plays it: to two thirds of the pair for a triplet feel, three quarters for a dotted one and one quarter for a Scottish one, in eighths or in sixteenths. Only two plain notes or rests of that length, starting on a pair's place, are a pair.

**Why:** The MIDI file should sound as the song does in Guitar Pro. Straight notes with a line in the list would leave the swinging to the user, by hand, in every track.

**Consequences:** Every track swings alike, so they stay together. A swung bar has no mark left in the MIDI file that it was written straight. The shares are alphaTab's, and no real file measured has a swing feel, so neither they nor how the file stores one is confirmed by Guitar Pro.
