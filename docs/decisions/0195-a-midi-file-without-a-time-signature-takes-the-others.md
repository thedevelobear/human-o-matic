# 0195. A MIDI file without a time signature takes the others'

- **Status:** Accepted
- **Date:** 2026-12-18

The rows' files that set a time signature must set the same changes at the same places, counted in quarter notes, or they are refused, naming two rows. A file that sets none takes theirs, and with none at all the song is in 4/4.

**Why:** a clip exported from a DAW may carry no time signature, and refusing it would refuse files that disagree with nothing.

**Consequences:** a file with no time signature that was meant to be in another is written in the others'.
