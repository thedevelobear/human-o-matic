# 0181. A .gp file's titles, credits and sound changes are passed over

- **Status:** Proposed
- **Date:** 2026-12-17

Reading a `.gp` file leaves out its title, artist, album and credits, how the score looks and sounds in Guitar Pro, and a track's changes of sound in the middle of the song. It doesn't report them. Everything else it doesn't know is reported, with its track and bar.

**Why:** Neither conversion uses them: a MIDI file plays the sounds of the instrument it is dragged onto. Nearly every file has some of them, so reporting them would bury what matters.

**Consequences:** A `.gp` file this app writes has no title or credits. The page doesn't say that a track changed its sound, such as from clean to distorted.
