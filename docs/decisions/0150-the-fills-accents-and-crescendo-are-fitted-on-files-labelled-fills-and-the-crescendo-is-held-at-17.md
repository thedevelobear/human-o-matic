# 0150. The fills' accents and crescendo are fitted on files labelled fills, and the crescendo is held at 17

- **Status:** Proposed
- **Date:** 2026-12-14

- **Labels.** A folder of performed MIDI can hold an `info.csv` with the columns `midi_filename` and `beat_type`, as the Groove MIDI Dataset does. `tools/calibrate.py` reads it, and each groove of a file takes that file's label, `beat` or `fill`. A folder without one is read as before.
- **Fill accents.** The fills' accents by metric level, `fill_metric`, come from the grooves of files labelled `fill`, on the engine's fill roles ([ADR 0047](0047-roles-come-from-canonical-families-and-the-score.md), [ADR 0061](0061-calibration-measures-the-engine-s-statistics-with-feel-against-the-kick.md)). They are the dataset's own, unscaled: [2.29, 0, −0.83, −1.68] before, and [3.61, 0.41, −2.61, −0.21] now. With no labelled fills they come from every groove, as before.
- **Fill centres.** These stay fitted on every groove, as the other roles' are. Labelled fills don't reach every energy: just 1 of them ranks in the top tenth.
- **Crescendo.** For each labelled fill it is the rise of its late notes over its early ones, divided by 0.5 times how much further into the crescendo the late notes are, which is the engine's own relation at the default `fill_intensity`. `fill_crescendo` is the median over 478 of 539 labelled-fill grooves from 4 packs, which is 19.22. With no labelled fills it keeps the placeholder's.
- `tools/fit_styles.py` holds a crescendo above 17, `MAX_FILL_CRESCENDO`, at 17, and prints the fitted value beside it. The styles take 17, where Appendix A has 11.

| `fill_crescendo` | `fill_rise` at `fill_intensity` 0, 0.25, 0.5, 0.75 and 1 |
|---|---|
| 19.22, the fit | −6.01, −2.52, 0.60, 2.49, 1.98 |
| 18 | its last step 2.23 → 2.12 |
| 17.9 | its last step 2.20 → 2.16 |
| 17.8 | its last step 2.14 → 2.19 |
| 17, the styles | −6.01, −2.96, −0.02, 1.95, 2.22 |
| 11, Appendix A | −6.01, −3.85, −1.90, −0.19, 1.16 |

**Why:** The dataset labels its fills, so the fills' accents and crescendo can be measured on real fills. Earlier, the private grooves fitted no crescendo ([ADR 0071](0071-the-fit-is-the-default-and-research-fills-what-a-performance-can-t-give.md)). At 19.22, a full-intensity fill's last notes are centred past 127, about 136 on a snare, and reflection below 127 brings them down. The fill rise then falls from `fill_intensity` 0.75 to 1, which breaks [ADR 0052](0052-each-control-is-tested-against-the-statistic-it-mainly-drives.md)'s test. 17 is the largest whole value that keeps it rising in every style. It still rises at 17.8 and first falls at 17.9. Lowering the noise or keeping the old accents doesn't fix it.

**Consequences:**
- [ADR 0071](0071-the-fit-is-the-default-and-research-fills-what-a-performance-can-t-give.md)'s kept fill crescendo is amended by this ADR.
- [ADR 0068](0068-what-calibration-fits-and-what-stays-modelled.md)'s fill accents and crescendo, fitted on every groove, are amended too.
- The crescendo comes from the dataset's velocities, whose spread is about 2.4 times the private folders'.
- Its fills come mostly from 2 of its 10 drummers.
- The hold changes only with M3's exit test.
