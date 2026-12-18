# 0190. The worker gives a Guitar Pro file's tracks, a short list of changes and a stored zip, and keeps nothing

- **Status:** Accepted
- **Date:** 2026-12-17

Two calls join the worker's allowlist ([ADR 0114](0114-the-worker-api-takes-the-file-s-bytes-and-display-name-and-answers-an-error-as-error.md)). Each takes the file's bytes and display name again, and keeps no session and no file.

- **`gp_tracks`** gives each track's name, whether it is a drum kit and the first guess at what plays it, with the guitars of `data/guitars/`.
- **`gp_to_midi`** takes an instrument and the answers so far for each track that isn't skipped. It gives the requests left and the refusals, each by the track's index, and what was changed. With `download` set and nothing left to ask, it gives the zip.
- **The list of changes** has one line for each track and kind of change, with its bars. It holds at most 40 lines of 120 characters, each with at most 6 runs of bars, beside the count of all of them. It includes the drums a kit plays as another and those left out.
- **The zip** holds `<track>-<instrument>.mid` for each track, even for one track. A name keeps its letters, digits, spaces, `-` and `_`, is cut at 50 characters, is "Track N" when nothing is left, and is numbered when it repeats in any case of letters. The entries are stored, not compressed, with one fixed date.
- **The download** is `<name>-converted-<n>.zip`, with `n` counting the visit's downloads from every tab.

**Why:** Calls that keep nothing follow Remap's ([ADR 0133](0133-the-remap-tool-takes-paths-kits-and-every-answer-so-far-keeps-no-session-and-writes-one-file.md)), so there is nothing more to delete. A clock in the zip, or a compressor of another version, would give other bytes for the same file and choices. Windows and macOS take two names that differ in case for one file.

**Consequences:** Each call reads the file again: the largest real one takes about a second a call in the browser.
