# 0192. Odin III's tunings are worked out from their names, and the guesses are checked at M10's gate

- **Status:** Proposed
- **Date:** 2026-12-18

Odin III's twelve tunings are in `data/guitars/odin-iii.toml`, each string's open pitch as Guitar Pro holds it, lowest first, with Odin III's notes 12 above. The plug-in shows names only, so each is worked out from its name by standard intervals from Guitar Pro's usual pitches, 6str E Standard being 40 45 50 55 59 64. A drop lowers the lowest string to the note named. "Double Drop" is read as on a six-string, the lowest and the highest strings a whole tone down, and a drop below D as every string lowered with the lowest. 8str Double Drop E, D and C, 7str Drop G and F, and 6str Drop C and B are guesses, marked unverified in the data and the plan.

What the plug-in does show: a string key forces its string, F6 to C7 being strings 8 to 1, notes 101 to 108, and the lowest note sounds by string count alone, A#1 (46) on every six-string, F1 (41) on every seven-string and C1 (36) on every eight-string. 8str Double Drop C's low C, 24 in Guitar Pro, is 36 in Odin III, and 7str Drop F's low F, 29, is 41: both match. 6str Drop B's low B, 35, is 47, one above 46, which isn't explained.

**Why:** a MIDI file has no tuning, and Guitar Pro places each note on a string, so an Odin III row needs one. Standard intervals are the plain reading of each name.

**Consequences:** at M10's gate each guess is checked by holding a string's key and finding the lowest note that sounds. Listening test 12 found Odin note 40, Guitar Pro's 28, sounding in 6str E Standard and nothing lower, against the 46 above for every six-string. That is unresolved, and `to_midi.py`'s range, from 36, is unchanged.
