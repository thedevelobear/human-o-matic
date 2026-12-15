# 0156. Soft notes play from 70 up to just under their drum's normal notes

- **Status:** Accepted
- **Date:** 2026-12-14

- A soft-typed note's center runs from `soft`, 70, up to its top, its role's normal center at the note's energy less `soft_sd`. Where the top is under 70, the center starts at the top. In `render/compiler.py`'s `soft_center`:
  - `top = center(role, energy) - soft_sd`;
  - `low = min(soft, top)`;
  - `mix = ghost_level + soft_groove × (groove - 0.5)`, held to 0 to 1, with `soft_groove` 0.2;
  - the center is `low + mix × (top - low)`.
- Energy moves soft notes through their top, which follows the role's normal notes.
- They draw with `soft_sd`, 9.07, fitted as before. The guard that holds a soft note under the normal notes of its drum in its section ([ADR 0050](0050-guards-hold-every-backend-and-keep-each-section-independent.md)) is kept.
- `soft` and `soft_groove` are modelled, kept from the placeholder in `tools/fit_styles.py`'s `KEPT`. They replace `soft`, the range [18.67, 45] fitted on the grooves' soft means ([ADR 0148](0148-the-groove-midi-dataset-s-velocities-join-the-shared-fit.md)), and `soft_mix`. It holds for every kit.
- Over M3's exit groove, `ghost_level` takes the soft notes' mean from 71.6 to 98.2, and `groove` from 86.6 to 92.6. Snare ghosts between backbeats average 69.9 at `ghost_level` 0, 89.4 at 0.5 and 107.8 at 1, every one under the backbeats.

**Why:** In a mix, a ghost note under about 70 is barely heard. Appendix A's 25 to 55, and the fit's 18.67 to 45, put most of them there.

**Consequences:**
- Appendix A's soft-typed row is replaced.
- [ADR 0068](0068-what-calibration-fits-and-what-stays-modelled.md)'s fitted soft center and kept `soft_mix` are amended.
- At `ghost_level` 0, with a spread of 9.07 about 70, about half the soft notes still play under 70.
