# 0178. The blank Guitar Pro project is this app's own data, and the technique file is saved by Guitar Pro

- **Status:** Accepted
- **Date:** 2026-12-17

- The blank project a written `.gp` starts from is `data/guitarpro/blank.toml`: the few parts Guitar Pro needs beside the music, as text, written from the format's facts in alphaTab's source code. Its revision numbers, its track colours and its channel strip's settings are values read in real `.gp` files. No part of the zip is copied out of a real `.gp` file or out of the Guitar Pro application.
- Its list of 95 drum sounds was taken from alphaTab's source code, and is kept as facts of the format.
- The technique file, with each technique of the Guitar Pro plan in a bar of its own, is built in code in the tests, and opened and saved again in Guitar Pro. That saved copy, in Guitar Pro's own words, is tracked as `tests/guitarpro/techniques.gp`, so CI checks every technique on a file Guitar Pro wrote. It is checked for names, addresses and paths before it is committed. It is the one `.gp` file in the repo, since it holds no one's music: `.gitignore` excludes every other, as it does MIDI files ([ADR 0007](0007-local-only-files-live-in-private.md)).
- A technique that only this app's reader and writer agree on is marked unverified in the plan. It is confirmed when Guitar Pro's copy of the technique file keeps it.

**Why:** A `.gp` file is a zip of XML, so a small template does what a saved project would. A file this app both writes and reads proves only that the two halves agree, and Guitar Pro is the one program that says what a `.gp` file means.

**Consequences:** Whether Guitar Pro opens a written file is checked by hand, in Guitar Pro, by the owner.
