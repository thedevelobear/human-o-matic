# 0201. Strings and frets go where the hand moves least

- **Status:** Accepted
- **Date:** 2026-12-18

Where no string key decides, a beat's notes take the strings that keep them within a four-fret stretch, then are nearest the hand, then use the lowest frets. The hand is where fretted notes are, on average, and an open string or a natural harmonic doesn't move it. A beat aims at the mean of where the hand is after the notes before it and where it is before the notes after it, or at either alone, or the nut with neither. Where it is before the notes after is found first, coming from the song's end. A chord's notes go on strings of their own, in the order of their pitches unless string keys choose every one ([ADR 0198](0198-odin-iii-s-keys-and-the-pitch-wheel-are-read-back-as-their-nearest-technique.md)). Where they can't all have one, as few as must share a string, each where the hand is nearest, and the beat is listed.

Every way to play a chord of up to eight notes is weighed. Past eight, as merged rows may stack, not every way is: in the order of their pitches, each note takes the lowest string of its own above the one before, or any free one where keys choose every string, a string its keys choose first. The rest share where the hand is nearest. Where each note's strings are a range, as in every tuning here, that shares as few as must, in time that grows with the chord. A natural harmonic is played at the lowest overtone a string has at its pitch, at the place Guitar Pro writes it, and listed and played plainly where none has it.

**Why:** the plan's section 5 asks for the least movement, and the hand is placed by the beats around it, so the first chord, or one after open strings, goes where the next are, not by the nut. The lowest frets settle a tie between an open string and a fretted note where the hand already is. Weighing every way grows exponentially with a chord's size, and the page runs this in the browser.

**Consequences:** a part played high up the neck on purpose is written there only while the notes around it keep the hand there. A chord of more than eight notes may take other frets than weighing every way would.
