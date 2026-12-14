# 0057. The kit that reads each folder of performed MIDI is in a gitignored file under `private/data/`

- **Status:** Accepted. Its rule that no tracked file names what a folder holds is amended by [ADR 0147](0147-the-groove-midi-dataset-is-credited-beside-the-styles-and-no-tracked-file-says-where-it-is-kept.md), and its entries by [ADR 0149](0149-the-timing-drift-s-spread-is-fitted-on-long-takes-played-to-a-click.md) and [ADR 0152](0152-each-note-has-the-limb-that-plays-it-and-the-kick-draws-a-noise-of-its-own-fitted-off-electronic-kits.md)
- **Date:** 2026-11-10

- `private/data/midi-folders.toml` says, for each folder of `private/midi/` or a folder inside one, the built-in kit that reads it (`map = "library/kit"`, or `"library"` for a library with one kit) or why it is left out (`exclude = "..."`). Its keys are paths under `private/midi/`, and a file follows the longest key its path starts with.
- An entry with a `map` can list pitches to leave out (`leave_out = [...]`): notes the kit would read by a name the folder doesn't play. Their notes are left out of every statistic and counted, rather than read wrongly, so a folder can be read through a kit that fits all but a few of its notes.
- The tracked tools read it through `tools/midi_folders.py`, which checks that each entry has a map or a reason, that each map is a built-in kit, and that pitches are left out only with a map. Folders are found by listing `private/midi/`, following links, and no tracked file names a folder, a file in one, or what a folder holds ([ADR 0007](0007-local-only-files-live-in-private.md)). A built-in map's library id is public, as its map is, and a folder's or a pack's name is not.
- `tools/infer_map.py --map LIBRARY[/KIT]` reads any folder through any kit, whatever the file says and with no pitch left out, so a folder can be checked before it is assigned. A folder whose notes no built-in kit reads, or that copies another, is left out with its reason, and calibration leaves it out too.

**Why:** Which folder holds which library is itself something `private/` holds, so it stays there. A file can be reviewed and changed without code, and a key per subfolder can leave out one pack, or read it through another kit, where matching folders to library ids by name could do neither.

**Consequences:** The assignments are local, like the files they describe, so CI never reads them, and the private tests check that each assigned folder reads as recorded.
