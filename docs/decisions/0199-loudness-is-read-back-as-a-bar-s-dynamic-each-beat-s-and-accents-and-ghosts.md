# 0199. Loudness is read back as a bar's dynamic, each beat's, and accents and ghosts

- **Status:** Proposed
- **Date:** 2026-12-18

A note's velocity is a level of `to_midi.py`'s scale, tenths of 127. Each bar takes the dynamic, *ppp* to *fff*, that writes the most of its beats with no dynamic of their own, then the bar before's, then the most common. A beat takes the bar's, with an accent on a note one level louder, a heavy accent on one two louder and, but on a drum, a ghost on one a level softer. A beat whose notes the bar's can't write so takes the loudest dynamic that can, or its loudest note's. A drum under 60% of its beat's loudest, or of the bar's dynamic, is a ghost, as `to_midi.py` plays one at 51/89. Velocities that play a technique on Odin III take the bar's dynamic. A grace note is a beat of its own, with its own dynamic and marks, and a drum's is a ghost under 60% of its main hit's velocity as well.

**Why:** taken back through `to_midi.py`, every velocity is as it was, and a bar of even playing shows one dynamic.

**Consequences:** a drum part whose hits differ by a level or more, such as accented eighths on a hi-hat, changes dynamic from beat to beat. Whether that reads well is for M10's gate.
