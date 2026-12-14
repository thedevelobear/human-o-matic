# 0155. The first beat of a bar lifts each limb by its own amount, fitted on electronic kits

- **Status:** Proposed
- **Date:** 2026-12-14

- A note on its bar's first tick has `beat_one` in its part. One not typed soft and in no fill takes the style's `beat_one` for its limb ([ADR 0152](0152-each-note-has-the-limb-that-plays-it-and-the-kick-draws-a-noise-of-its-own-fitted-off-electronic-kits.md)) above its center, held as a cymbal's lift with the snare is ([ADR 0154](0154-a-cymbal-struck-with-the-snare-is-lifted-by-a-modelled-4.md)). Fills take none: their accents come from `fill_metric`.
- `metric_velocity`'s quarter-note level is now measured without beat 1's notes, so it holds beats 2 to 4 alone. It moves for the kick from 1.42 to 0.5, the double kick from 0.9 to 0.71, the other snare hits from 0.44 to 0, and the other notes from 0.22 to 0.87.
- `tools/calibrate.py` measures each groove's lift per limb: within classes of notes alike but for the beat, at the quarter-note level and in no fill, the mean on beat 1 less the mean on the other beats, averaged over each limb's classes. `tools/fit_styles.py` takes the median over the grooves of the folders played on an electronic kit, and holds a negative lift at 0. `fit` prints the other folders' figure beside each value:

| Limb | `beat_one` | Fitted, over grooves | The other folders, over grooves |
|---|---:|---|---|
| Right foot | 4.46 | 4.46, 1,229 | 0, 2,460 |
| Left foot | 0 | −0.89, held at 0, 710 | 0, 143 |
| Hands | 0 | −0.29, held at 0, 213 | 0, 689 |
| Riders | 2.47 | 2.47, 1,300 | 0, 1,878 |

- At the defaults, over four 256-bar takes of a rock beat, a kick plays 105.1 on beat 1 and 101.1 on beat 3, and its hats 108.4 and 106.0.

**Why:** A drummer plays the 1 harder. The folders not played on an electronic kit, packed near 127, show under 2 steps on beat 1, a median of 0. The Groove MIDI Dataset plays through a range of dynamics and shows the lift, so it gives this one value, where its velocities otherwise stay pooled ([ADR 0148](0148-the-groove-midi-dataset-s-velocities-join-the-shared-fit.md)). A lift is never negative.

**Consequences:** With no grooves from a folder marked `electronic`, each limb keeps the placeholder's 0. The lift is the dataset's own, from 10 drummers on one e-kit, whose velocities spread about 2.4 times the other folders'.
