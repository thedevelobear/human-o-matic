# 0202. Odin III's lowest note is set by its string count, and a note under it is kept and listed

- **Status:** Accepted
- **Date:** 2026-12-18

Odin III sounds nothing under note 46 with six strings, 41 with seven and 36 with eight, whatever the tuning, as its window showed on 2026-12-18. So no six-string tuning plays 40. These are `lowest_played` in `data/guitars/odin-iii.toml`.

Taken from Guitar Pro, a note that would be a key, under 36 or over 100, is still refused. One from 36 up to under the lowest for its track's string count stays in the file, silent, and is listed by its bars, saying to set Odin III to seven or eight strings for that track. A track of fewer than six strings is counted as six, and one of more than eight as eight.

**Why:** the file still holds every note, so setting Odin III to more strings plays it, and the list says why it is silent until then.

**Consequences:** a bass part sent to Odin III in a six-string tuning keeps its low notes, silent, and is listed.
