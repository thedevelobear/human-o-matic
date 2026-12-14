# 0152. Each note has the limb that plays it, and the kick draws a noise of its own, fitted on the folders not played on an electronic kit

- **Status:** Proposed
- **Date:** 2026-12-14

- **Limbs.** `instruments/drums.py` gives each note's part a `body`, the limb that plays it:
  - `right_foot`: a kick, and a double kick's right foot;
  - `left_foot`: a double kick's left foot and the hat pedal;
  - `rider`: the riding arms, every note of the rider role;
  - `hand`: everything else, accent cymbals among it.
  
  The timing's `limb` is unchanged.
- **The kick's noise.** The `Style` model has `kick_noise_sd`, scaled by 0.5 plus `dynamic_range` as `noise_sd` is. Every `right_foot` note not typed soft draws with it. Riders keep `rider_noise_sd` ([ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md)), soft notes `soft_sd`, and every other note `noise_sd`, 7.97.
- **Its fit.** `tools/calibrate.py` measures each groove's `kick_noise`: the spread of its right-foot normal notes about the means of their classes, a class being a role, foot, metric level and whether the note is on beat 1. `tools/fit_styles.py` takes the median over the velocity grooves of the folders not played on an electronic kit, less what the energy drift adds, as it fits `noise_sd`. That gives 4.96 over 3,181 grooves. The folders played on one give 9.5 over 1,620, which `fit` prints beside it. With no such grooves, the kick takes the shared noise.
- **The mark.** A folder's entry in `private/data/midi-folders.toml` can say `electronic = true`, with a `map`, when its files were played on an electronic kit, as the Groove MIDI Dataset's were. Each groove carries the mark. Those folders still feed the shared velocity fit ([ADR 0148](0148-the-groove-midi-dataset-s-velocities-join-the-shared-fit.md)) and the lift on beat 1 ([ADR 0155](0155-the-first-beat-of-a-bar-lifts-each-limb-by-its-own-amount-fitted-on-electronic-kits.md)).

**Why:** A kick sounded too random at the shared noise, 7.97, which the dataset widens: its kicks alone spread 9.5. The other folders measure a steadier right foot, 4.96. Only the kick was heard as too random, so the other limbs keep the pooled noise.

**Consequences:**
- [ADR 0057](0057-each-folder-s-kit-is-in-a-gitignored-file-under-private-data.md)'s entries are amended: they gain a key.
- [ADR 0076](0076-riders-draw-their-velocities-with-a-noise-of-their-own.md)'s every other role keeping `noise_sd` is amended: the right foot draws its own.
- [ADR 0068](0068-what-calibration-fits-and-what-stays-modelled.md)'s one noise for every role is amended too.
- At the defaults, a kick on beat 3 of a rock beat spreads 4.4 over four 256-bar takes.
