# 0194. MIDI files become a song by rows, asked about and refused by row

- **Status:** Accepted. Its one BPM is amended by [ADR 0208](0208-the-midi-form-takes-the-song-s-time-signature-and-tempo-changes-each-from-a-bar.md)
- **Date:** 2026-12-18

`from_midi(rows, bpm)` in `guitarpro/from_midi.py` takes 1 to 32 rows, each a MIDI file, a track name and what played it: a drum kit with its answers, a guitar of `data/guitars/` or a bass in a tuning, or anything else. Rows of one name are one track, in the order of their first rows, and must be played by one instrument in one tuning, though drum rows may each have their own kit. Every track of a file is read as one.

What is asked, refused or changed is given by the row's index: a drum kit's questions on its row, as the Remap tab asks them, and a track's unclear beats, the `ambiguous_bars` request, on its first row, answered there with `grids`. While anything is asked or refused there is no song, so each answer is given before the file is written. A BPM from 3.577 to 1000 is required.

**Why:** the form is a list of rows, so the page shows each question and refusal under the row it came from. A guessed grid would put notes in the wrong place in a score someone reads and edits.

**Consequences:** the page's worker call passes every row and every answer so far each time, as the Remap tab does.
