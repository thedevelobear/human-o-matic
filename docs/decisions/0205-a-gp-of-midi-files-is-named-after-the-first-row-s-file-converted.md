# 0205. A .gp of MIDI files is named after the first row's file, `-converted-`

- **Status:** Proposed
- **Date:** 2026-12-19

The `.gp` the second form downloads is `<first row's MIDI file name>-converted-<n>.gp`, the name cleaned and cut as every download's is, with `n` counting the visit's downloads from every tab ([ADR 0190](0190-the-worker-gives-a-guitar-pro-file-s-tracks-a-short-list-of-changes-and-a-stored-zip-and-keeps-nothing.md)). It is given as `application/octet-stream` by the same Blob URL as the other downloads.

**Why:** It follows the zip's `<name>-converted-<n>.zip`, and the first row is the one the user added first. A `.gp` is a zip, but a type of its own keeps a browser from naming it as one.

**Consequences:** Rows reordered would name it otherwise, but rows can't be reordered: only added and removed.
