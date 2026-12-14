# 0148. The Groove MIDI Dataset's velocities join the shared fit

- **Status:** Proposed
- **Date:** 2026-12-14

- The Groove MIDI Dataset's grooves join the velocity fit the three styles share ([ADR 0065](0065-velocities-are-fitted-once-and-shared-by-the-three-styles.md)), by energy rank like the rest. The fit draws on 5,469 grooves from 7 folders and 32 packs, up from 3,321 grooves from 6 folders and 22 packs.
- The dataset plays lower and wider than the private folders, which sit compressed near 127. Over grooves, the median of each role's mean normal velocity, private against the dataset, is kick 115 against 58, backbeat 126 against 114, rider 114 against 76 and accent cymbal 125 against 95. The spread on one drum is 6.3 against 14.9, and the noise 5.1 against 13.4.
- Pooled, the full-energy anchors barely move. Every low anchor drops, the double kick's most, and every half anchor drops but the backbeat's, which rises from 123.13 to 124.0:

| Role, at energy 1.0, 0.5 and 0.2 | Before | Now | The placeholder at 0.2, Appendix A filled in ([ADR 0051](0051-the-tight-style-s-placeholders-fill-in-what-appendix-a-leaves-out.md)) |
|---|---|---|---|
| Kick | 126.93, 111.88, 100.29 | 126.77, 100.0, 61.67 | 85 |
| Double kick | 126.76, 107.5, 99.62 | 126.01, 102.5, 45.5 | 82 |
| Backbeat | 127, 123.13, 114.38 | 127, 124.0, 113.0 | 80 |
| Other snare | 127, 119.5, 105.0 | 127, 118.04, 88.87 | 68 |
| Rider | 126.81, 113.24, 92.52 | 126.24, 102.73, 71.21 | 72 |
| Accent cymbal | 127, 121.0, 118.43 | 127, 118.68, 91.25 | 85 |
| Fill | 123.6, 110.8, 102.43 | 123.04, 109.67, 86.3 | 68 |
| Other | 127, 112.08, 101.33 | 126.79, 97.0, 70.0 | 68 |

| Value | Before | Now |
|---|---|---|
| `noise_sd` | 5.03 | 7.97 |
| `soft`, at `ghost_level` 0 and its range | 28.0, 38.29 | 18.67, 45.0 |
| `soft_sd` | 7.99 | 9.07 |

- The riders keep their own noise, 2.5 ([ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md)). Kick and backbeats at energy 1.0 still play about 124.

**Why:** An e-kit played through a range of dynamics spreads the energies the controls reach. At the defaults, `energy` now takes normal notes from 54.1 to 121.4, where it took them from 88.2 to 120.2.

**Consequences:** The soft notes' range it fits, `soft`, is replaced by a modelled one ([ADR 0156](0156-soft-notes-play-from-70-up-to-just-under-their-drum-s-normal-notes.md)). At the low anchor, a style now plays well below Appendix A's kick, 61.67 where it has 85, and its double kick further, 45.5 where it has 82. The figures the plan quotes from the earlier fit, M3's and those of [ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md) and [ADR 0077](0077-a-rider-s-strong-hits-are-held-under-127-by-a-spread-of-their-noise.md), are updated in the plan, and the ADRs keep theirs.
