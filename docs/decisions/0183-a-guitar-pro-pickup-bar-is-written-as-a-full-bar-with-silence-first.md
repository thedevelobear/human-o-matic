# 0183. A Guitar Pro pickup bar is written as a full bar, with silence first

- **Status:** Proposed
- **Date:** 2026-12-17

A song's pickup bar becomes a full bar of its time signature, with silence first and the pickup's notes at its end. It is as long as its longest voice with notes, in any track. No short time signature is added.

**Why:** Every bar line in the DAW then has Guitar Pro's bar number, and every file still starts at bar 1. A bar of one beat would need a time signature of its own, and where that isn't followed every bar line after it is off.

**Consequences:** The song starts later by that silence. A pickup bar looks the same as a short first bar that isn't one but for where its notes are.
