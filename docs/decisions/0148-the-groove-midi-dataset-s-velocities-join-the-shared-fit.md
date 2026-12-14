# 0148. The Groove MIDI Dataset's velocities join the shared fit

- **Status:** Proposed
- **Date:** 2026-12-14

- The Groove MIDI Dataset's grooves join the velocity fit the three styles share ([ADR 0065](0065-velocities-are-fitted-once-and-shared-by-the-three-styles.md)), by energy rank like the rest. The fit draws on 5,469 grooves from 7 folders and 32 packs, up from 3,321 grooves from 6 folders and 22 packs.
- The dataset plays lower and wider than the private folders, which sit compressed near 127. Over grooves, the median of each role's mean normal velocity, private against the dataset, is kick 115 against 58, backbeat 126 against 114, rider 114 against 76 and accent cymbal 125 against 95. The spread on one drum is 6.3 against 14.9, and the noise 5.1 against 13.4.
- Pooled, the full-energy anchors barely move, and the half and low anchors drop:

| Value | Before | Now |
|---|---|---|
| Kick at energy 1.0, 0.5 and 0.2 | 126.93, 111.88, 100.29 | 126.77, 100.0, 61.67 |
| Backbeat at energy 1.0, 0.5 and 0.2 | 127, 123.13, 114.38 | 127, 124.0, 113.0 |
| Rider at energy 1.0, 0.5 and 0.2 | 126.81, 113.24, 92.52 | 126.24, 102.73, 71.21 |
| Accent cymbal at energy 0.5 and 0.2 | 121.0, 118.43 | 118.68, 91.25 |
| `noise_sd` | 5.03 | 7.97 |
| `soft`, at `ghost_level` 0 and its range | 28.0, 38.29 | 18.67, 45.0 |
| `soft_sd` | 7.99 | 9.07 |

- The riders keep their own noise, 2.5 ([ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md)). Kick and backbeats at energy 1.0 still play about 124.

**Why:** An e-kit played through a range of dynamics spreads the energies the controls reach. At the defaults, `energy` now takes normal notes from 52.1 to 119.6, where it took them from 88.2 to 120.2.

**Consequences:** At the low anchor, a style now plays well below Appendix A's 85 for the kick. The figures the plan quotes from the earlier fit, M3's and those of [ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md) and [ADR 0077](0077-a-rider-s-strong-hits-are-held-under-127-by-a-spread-of-their-noise.md), are updated in the plan, and the ADRs keep theirs.
