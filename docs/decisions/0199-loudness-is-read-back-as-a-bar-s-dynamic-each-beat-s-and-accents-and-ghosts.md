# 0199. Loudness is read back as a bar's dynamic, each beat's, and accents and ghosts

- **Status:** Proposed
- **Date:** 2026-12-18

A note's velocity is a level of `to_midi.py`'s scale, tenths of 127. Each bar takes the dynamic, *ppp* to *fff*, that writes the most of its beats with no dynamic of their own, then the bar before's, then the most common. A beat takes the bar's, with an accent on a note one level louder, a heavy accent on one two louder and, but on a drum, a ghost on one a level softer. A beat whose notes the bar's can't write so takes the loudest dynamic that can, or its loudest note's. A drum under 60% of its beat's loudest, of the bar's dynamic, or for a grace note of its main hit's velocity, is a ghost, as `to_midi.py` plays one at 51/89 of its beat's level. Velocities that play a technique on Odin III take the bar's dynamic. A grace note is a beat of its own, with its own dynamic and marks.

A drum track whose every velocity is one `to_midi.py` plays from Guitar Pro's dynamics and marks is read exactly. Those are 25, 38, 51, 64, 76, 89, 102, 114 and 127 struck, and 14, 22, 29, 37, 44, 51, 58, 65 and 73 as a ghost. There, a velocity only a ghost has is a ghost, one only a struck drum has isn't, and 51, which is both, is read as the 60% rule has it, else struck at *p*, else a ghost at *f*, whichever one dynamic writes its beat with. Each beat's dynamic is then chosen for its ghosts too: one that writes each at the dynamic itself where one can, else with an accent or two, as any other note.

**Why:** taken back through `to_midi.py`, every velocity of a song from Guitar Pro is as it was, and a bar of even playing shows one dynamic. A track of other velocities, such as a drummer's, is read only by the 60% rule, so a hi-hat at 65 among louder hits isn't made a ghost at *fff*.

**Consequences:** exactly what isn't held:
- In a drum track of Guitar Pro's velocities, a beat whose notes are more than two levels apart, as no beat of Guitar Pro's is but rows merged into one track, or notes snapped together, can be, is read by the 60% rule, and its ghosts come back at the beat's dynamic.
- 51 comes back as 51, but as a ghost at *f* or struck at *p*, whichever it was, only where the rest of its beat tells them apart.
- In any other drum track, such as one with a hairpin, a ghost comes back at its beat's dynamic, and a velocity between levels at the nearest.
- A drum part whose hits differ by a level or more, such as accented eighths on a hi-hat, changes dynamic from beat to beat. Whether that reads well is for M10's gate.
