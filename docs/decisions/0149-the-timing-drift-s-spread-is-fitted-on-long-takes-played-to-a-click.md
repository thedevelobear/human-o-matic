# 0149. The timing drift's spread is fitted on long takes played to a click

- **Status:** Proposed
- **Date:** 2026-12-14

- A folder's entry in the assignments file can say `drift = true`, but only with a `map`. That marks its files as played to a click at the tempo they give. Only these folders feed the drift fit, because a take's slow drift can be told from its tempo only against a click.
- **Takes.** `tools/calibrate.py measure` reads each whole file of such a folder as one take. A take counts if the whole file has performed timing that the grid fits, by the rules for grooves ([ADR 0060](0060-a-groove-held-to-the-grid-is-left-out-of-timing.md), [ADR 0064](0064-grooves-the-grid-does-not-fit-are-left-out-of-the-timing-fits.md)), and if it spans 64 quarter notes or more. The other statistics keep their 16-bar windows ([ADR 0059](0059-calibration-measures-files-in-windows-of-at-most-16-bars.md)).
- **What a take keeps.** Grace notes are left out. Each limb's mean offset is taken out, and so is the take's own mean at each place in the bar, so a swing or a pattern repeated every bar isn't drift. Each onset's offset is the mean of its hits. A take then keeps only aggregates, not its offsets: half the squared difference between two onsets' offsets, summed over every pair and binned by their lag, from 0.5 to 1024 quarter notes, with each bin's count of pairs and sum of lags.
- **The fit.** `tools/fit_styles.py` fits the engine's drift variogram, sd² (1 − mean of exp(−lag / T)), with Appendix A's time constants T of 16, 64 and 256 quarter notes in equal shares. Only the total sd is fitted. The fit is least squares with one constant per take for its onsets' own spread, and each bin is weighted by its pairs. It needs takes from at least 2 packs, and otherwise keeps the placeholder's.
- The fit takes the takes the grid fits. The same fit with the misfit takes kept in is printed beside it.
- One drift is shared by the three styles. The spread it adds within 16 bars is taken out of each band's shared spread, as before ([ADR 0068](0068-what-calibration-fits-and-what-stays-modelled.md)). The energy drift stays modelled.

| Drift | Takes | Packs | `drift_sd` | The onsets' own spread |
|---|---|---|---|---|
| Appendix A, the placeholder and the styles before | | | 2.5 ms | |
| Fitted, the takes the grid fits: the styles | 12 | 3 | 0.84 ms | 8.90 ms |
| Beside it, the misfit takes kept in | 295 | 10 | 3.82 ms | 12.97 ms |

- With the misfit takes kept in, the variogram rises within 1 to 8 quarter notes and stays flat to 720, which isn't the shape of 16, 64 and 256.
- With less drift taken out, each style's shared spread rises:

| Style | Under 150 BPM | From 150 BPM |
|---|---|---|
| `tight` | 0.73 → 1.91 ms | 0.0 → 1.74 ms |
| `medium` | 2.01 → 2.68 ms | 3.11 → 3.58 ms |
| `loose` | 5.6 → 6.13 ms | 7.13 → 7.79 ms |

`loose`'s rise also comes from the grooves of [ADR 0151](0151-loose-takes-the-groove-midi-dataset-s-grooves-and-every-fitted-clip-is-held-at-the-12-ms-cap.md).

**Why:** A click is a reference for a whole take, so its drift can be measured, where performed loops are too short. Pooled over takes of different tightness, long lags come mostly from the loosest and longest takes and pass for drift: they gave 6.93 ms. A constant per take measures each take's drift over its own spread. Before, Appendix A's 2.5 took out more than `tight`'s grooves from 150 BPM hold, which left their shared spread at 0.

**Consequences:**
- [ADR 0057](0057-each-folder-s-kit-is-in-a-gitignored-file-under-private-data.md)'s entries gain `drift`.
- [ADR 0068](0068-what-calibration-fits-and-what-stays-modelled.md)'s kept value for the song's timing drift is amended by this ADR, and so is its reason that a performance is too short to show it.
- The fit rests on 3 drummers' 12 takes.
