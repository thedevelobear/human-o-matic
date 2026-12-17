# 0186. A drum's grace notes from Guitar Pro are a flam, 25 ms before the hit

- **Status:** Proposed
- **Date:** 2026-12-17

A drum's grace note in a `.gp` file is struck 25 ms before its main hit, the gap of a flam that creative mode adds ([ADR 0092](0092-a-creative-section-adds-by-rules-read-from-its-own-score.md)). Several are 25 ms apart, in their order. The main hit stays on its beat, whether the file plays the grace before the beat or on it. A guitar's grace notes keep the length Guitar Pro plays them at, a 32nd for one alone, whatever length they are written with.

**Why:** Re-perform reads two hits on one drum as a grace and its main only under 45 ms apart ([ADR 0027](0027-hits-on-one-drum-under-45-ms-apart-are-a-grace-and-its-main.md)). Guitar Pro's grace note, a 32nd, is 62 ms at 120 BPM, so a converted flam would be read as two hits of the beat.

**Consequences:** A flam no longer sounds exactly as in Guitar Pro. From 187.5 BPM up, a 32nd is close enough to 25 ms for ADR 0027's exception, and Re-perform reads the flam as two 32nds. A flam on the song's very first beat has no room before it, so its grace is left out and listed. Graces take at most half of the beat before them.
