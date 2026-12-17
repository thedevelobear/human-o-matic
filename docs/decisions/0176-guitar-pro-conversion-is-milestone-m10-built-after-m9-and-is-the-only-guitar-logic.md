# 0176. Guitar Pro conversion is milestone M10, built after M9, and is the only guitar logic

- **Status:** Accepted. Its place in the order is amended by [ADR 0177](0177-m10-is-built-after-m9-s-pr-3-and-before-its-pr-4.md)
- **Date:** 2026-12-17

- The site's manual mode gains a Guitar Pro tab that converts a `.gp` file to one MIDI file per track, and several MIDI files to one `.gp` file. This is milestone M10 of the app's plan, planned in [`docs/plans/2026-12-17-guitar-pro.md`](../plans/2026-12-17-guitar-pro.md), and built after M9, in the plan's order.
- Its instruments are every built-in drum kit, Odin III for guitars, and plain MIDI for everything else.
- It converts every playing technique that Guitar Pro writes or Odin III plays, to the nearest one where the other side has no equal. One with no sound at all is listed for the user, never dropped silently.
- This is the one exception to "no piano or guitar logic": notation and note layouts, never a performance. Sections, styles and the engine stay for drums alone.
- An instrument's keyswitches, strings and tunings are built-in data, as drum maps are ([ADR 0008](0008-library-neutral-drum-maps.md), [ADR 0010](0010-built-in-maps-only.md)).

**Why:** A band that writes in both Guitar Pro and a DAW now fixes note lengths, octaves, keyswitches and drum notes by hand at each exchange. The grid, the drum maps and the questions about unmapped notes already exist here, and the site needs nothing installed.

**Consequences:** Guitar Pro publishes no specification of its file, so the writer is checked by opening its files in Guitar Pro, by the owner. The page's tabs hold more than one file, which [ADR 0136](0136-the-remap-tab-shares-the-page-s-one-file-reads-the-worker-s-remap-reply-before-its-file-and-names-it-remapped.md) doesn't foresee, so the tab's PR records how.
