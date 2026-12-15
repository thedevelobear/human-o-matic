# 0152. Each note has the limb that plays it, and the kick draws a noise of its own, fitted on the folders not played on an electronic kit

- **Status:** Proposed
- **Date:** 2026-12-14

- **Limbs.** `instruments/drums.py` gives each note's part a `body`, the limb that plays it:
  - `right_foot`: a kick, and a double kick's right foot;
  - `left_foot`: a double kick's left foot and the hat pedal;
  - `rider`: the riding arms, every note of the rider role;
  - `hand`: everything else, accent cymbals among it.
  
  The timing's `limb` is unchanged.
- **The kick's noise.** The `Style` model has `kick_noise_sd`, scaled by 0.5 plus `dynamic_range` as `noise_sd` is. Every kick hit not typed soft draws with it, either foot's, a double kick's left foot among them: the role picks the noise, `kick` and `double_kick`. Riders keep `rider_noise_sd` ([ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md)), soft notes `soft_sd`, and every other note `noise_sd`, 7.97, the hat pedal among them, though it is the left foot too.
- **Its fit.** `tools/calibrate.py` measures each groove's `kick_noise`: the spread of its normal kick hits, either foot's, about the means of their classes, a class being a role, foot, metric level and whether the note is on beat 1. `tools/fit_styles.py` takes the median over the velocity grooves of the folders not played on an electronic kit, less what the energy drift adds, as it fits `noise_sd`. That gives 4.93 over 3,181 grooves. The folders played on one give 9.51 over 1,621, which `fit` prints beside it. With no such grooves, the kick takes the shared noise.
- **The mark.** A folder's entry in `private/data/midi-folders.toml` can say `electronic = true`, with a `map`, when its files were played on an electronic kit. Each groove carries the mark. Those folders still feed the shared velocity fit ([ADR 0148](0148-the-groove-midi-dataset-s-velocities-join-the-shared-fit.md)) and the lift on beat 1 ([ADR 0155](0155-the-first-beat-of-a-bar-lifts-each-limb-by-its-own-amount-fitted-on-electronic-kits.md)).

**Why:** A kick sounded too random at the shared noise, 7.97, which the folders played on an electronic kit widen: their kicks alone spread 9.51. The other folders measure a steadier kick, 4.93. Every kick hit is steady, whichever foot plays it. Only the kick was heard as too random, so the other limbs, the hat pedal among them, keep the pooled noise.

**Consequences:**
- [ADR 0057](0057-each-folder-s-kit-is-in-a-gitignored-file-under-private-data.md)'s entries are amended: they gain a key.
- [ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md)'s every other role keeping `noise_sd` is amended: the kick draws its own.
- [ADR 0068](0068-what-calibration-fits-and-what-stays-modelled.md)'s one noise for every role is amended too.
- At the defaults, over four 256-bar takes, a kick on beat 3 of a rock beat spreads 4.4. In a double kick on beat 3's 16ths, the right foot spreads 5.3 and the left 5.0 to 5.4, where the left foot drew the shared noise and spread about 8.2. The hat pedal spreads 7.9 to 8.0.
