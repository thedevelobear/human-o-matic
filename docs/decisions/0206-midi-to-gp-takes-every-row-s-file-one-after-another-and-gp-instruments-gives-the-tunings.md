# 0206. `midi_to_gp` takes every row's file one after another, and `gp_instruments` gives the tunings

- **Status:** Proposed
- **Date:** 2026-12-19

Two calls join the worker's allowlist ([ADR 0114](0114-the-worker-api-takes-the-file-s-bytes-and-display-name-and-answers-an-error-as-error.md)), in `web/guitar_pro.py`. Like `gp_tracks` and `gp_to_midi`, they keep no session and no file.

- **`midi_to_gp`** takes `bpm`, the song's time signature and tempo changes as `times` and `bpms`, each by its bar from 0 ([ADR 0208](0208-the-midi-form-takes-the-song-s-time-signature-and-tempo-changes-each-from-a-bar.md)), and 1 to 32 `rows`, each its file's display name, its `size`, its track name, its `instrument`, a built-in kit as `library/kit`, a guitar's ID, `bass` or `other`, its `tuning`, and its answers so far, `unmapped` and `substitutions` for a drum row and `grids` on a track's first row. Every row's file comes in the one buffer the worker already takes, one after another in the rows' order, and the sizes must add up to it. Each file is checked against the browser's limits ([ADR 0098](0098-the-site-is-open-to-anyone-with-its-link-held-by-limits-and-keeps-no-user-s-midi.md)) by its name before anything is converted. The reply gives the song's track count, the requests and refusals each by `row`, and the short list of changes ([ADR 0190](0190-the-worker-gives-a-guitar-pro-file-s-tracks-a-short-list-of-changes-and-a-stored-zip-and-keeps-nothing.md)) by `row`. With `download` set and nothing asked or refused, it gives the `.gp` that `write_gp` writes from `from_midi`'s song.
- **`gp_instruments`** gives each guitar of `data/guitars/` with its ID, name and tunings, and the bass's tunings, each with `standard`, the tuning a row takes first: Odin III's 6str E Standard and the bass's 4str E Standard, kept in their data files. A guitar's or the bass's row with no `tuning` takes it.

**Why:** One buffer keeps the page's worker and the engine's loader as they are, with one file beside each call. The tunings are data, so the page names no instrument and no tuning, as with kits ([ADR 0008](0008-library-neutral-drum-maps.md)).

**Consequences:** The page sends every file again with each call, as the other tabs do. A `.gp` of three rows of 304 bars takes about 0.5 seconds a row natively.
