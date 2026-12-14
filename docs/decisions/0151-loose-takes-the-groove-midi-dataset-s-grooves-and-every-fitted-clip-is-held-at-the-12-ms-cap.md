# 0151. `loose` takes the Groove MIDI Dataset's grooves, and every fitted clip is held at the 12 ms cap

- **Status:** Proposed
- **Date:** 2026-12-14

- The Groove MIDI Dataset's grooves join the timing fits under the same rules as any other ([ADR 0060](0060-a-groove-held-to-the-grid-is-left-out-of-timing.md), [ADR 0064](0064-grooves-the-grid-does-not-fit-are-left-out-of-the-timing-fits.md)), and the bands stay cut at 3 and 6 ms ([ADR 0067](0067-the-bands-are-cut-at-3-and-6-ms.md)).
- The grid doesn't fit 1,550 of the dataset's 1,652 performed grooves. The 102 it fits spread 7.33 to 14.37 ms, and 8.19 to 12.71 from the 5th to the 95th percentile, so all of them land in `loose`, which starts at 6 ms. `loose` now draws on 439 grooves from 3 folders and 17 packs, up from 337 grooves from 2 folders and 9 packs. `tight` and `medium` are as they were.
- `tools/fit_styles.py` holds any fitted `jitter_clip`, a hit's own offset clip, at the guards' cap, `MAX_OFFSET_MS`, 12 ms, and prints the fitted value beside it. `loose` under 150 BPM fits 12.07 ms and takes 12.

| `loose` | Before | Now |
|---|---|---|
| Under 150 BPM: `jitter_sd`, `jitter_clip` | 8.98 and 5.39, 11.98 | 9.05 and 5.43, 12 (fitted 12.07) |
| From 150 BPM: `jitter_sd`, `jitter_clip` | 5.82 and 3.49, 7.76 | 8.97 and 5.38, 11.96 |
| From 150 BPM: the snare's and riders' offsets | 1.17, −1.13 ms | 0.69, 0.81 ms |
| `feel_ms`, laid back and pushed | 4.03, 3.38 | 4.24, 3.53 |

**Why:** The dataset's drummers play loosely against their click, and the ones the grid fits are as loose as `loose` is meant to be. A clip past the cap the guards hold every note to would be a value no note can reach.

**Consequences:**
- `loose`'s riders from 150 BPM no longer play early, so [ADR 0071](0071-the-fit-is-the-default-and-research-fills-what-a-performance-can-t-give.md)'s third premise no longer runs against the fit.
- `loose` rests more on the dataset's 8 packs.
