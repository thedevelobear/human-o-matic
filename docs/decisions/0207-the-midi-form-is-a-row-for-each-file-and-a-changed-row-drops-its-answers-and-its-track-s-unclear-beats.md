# 0207. The MIDI form is a row for each file, and a changed row drops its answers and its track's unclear beats'

- **Status:** Proposed
- **Date:** 2026-12-19

- **The form:** a required BPM, with no guess from a file's tempo, then "+ Add instrument" for each row, up to 32, each with a MIDI file, a track name, a type, and a drum kit for a drum row or a tuning for an Odin III or Bass row. The page says that each file must cover the song from bar 1 as one clip, and that rows of one track name become one track. "Remove this row" takes a row away.
- **A row's first guesses:** a chosen file fills the track name from its own name until the user names it. A type has none until chosen. A drum row takes the last kit chosen on the tab in this visit, in either form, or waits for one, and a kit chosen fills the other drum rows that have none ([ADR 0189](0189-the-guitar-pro-tab-has-a-file-of-its-own-and-delete-my-file-now-clears-both.md)). A guitar or the bass takes its standard tuning ([ADR 0206](0206-midi-to-gp-takes-every-row-s-file-one-after-another-and-gp-instruments-gives-the-tunings.md)).
- **The flow:** as the first form's. "Convert" sends every row and every answer so far. What is asked or refused shows under its row, a refusal marking the row's tuning. Once nothing is, the card lists what was changed or left out, by row and bar, and "Download the .gp" takes the button's place.
- **A change:** a row's file, track name, type, kit or tuning changed, or the row removed, drops that row's answers and what was asked or refused of it, the answers to its track's unclear beats and the questions of that track's rows, before and after the change, and the result. Every other answer stays. The tempo changed drops only the result: a beat's notes are counted in ticks, so its grid's answer still fits.
- **The files:** the rows' files are the form's own, apart from the page's MIDI file and the first form's `.gp`. "Delete my file now" ends the engine and clears them too, with the result and its download links, and the delete and "Change mode" dialogs name each file the page holds.

**Why:** A track's unclear beats are asked on its first row, but they are of every note of the track, so a row joining, leaving or changing a track can leave an answer about a beat that no longer has notes. Dropping the track's answers asks again only where the song changed.

**Consequences:** Renaming a row asks its track's unclear beats again, and an answer typed but not sent on another row of that track is lost.
