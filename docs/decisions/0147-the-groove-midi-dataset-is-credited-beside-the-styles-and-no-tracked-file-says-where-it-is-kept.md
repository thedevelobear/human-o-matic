# 0147. The Groove MIDI Dataset is credited beside the styles, and no tracked file says where it is kept

- **Status:** Accepted
- **Date:** 2026-12-14

- Tracked files can name the Groove MIDI Dataset as a source of the styles and credit it. `data/styles/NOTICE.md` sits beside the styles, as `data/maps/NOTICE.md` sits beside the maps. It cites Gillick, Roberts, Engel, Eck and Bamman, "Learning to Groove with Inverse Sequence Transformations", ICML 2019, and the dataset's page, and gives its licence, Creative Commons Attribution 4.0 International. The notice ships with the styles in the site's `app.zip`.
- No tracked file says where the dataset's files are kept on a machine, or gives the name or path of a folder that holds them.
- What the repository keeps from the dataset is aggregate statistics in the styles, as from any source ([ADR 0007](0007-local-only-files-live-in-private.md)).

**Why:** The licence asks for credit, and the dataset is public, so naming it reveals nothing that `private/` holds. Where a machine keeps its files is that machine's own business, as for any performed MIDI.

**Consequences:**
- [ADR 0007](0007-local-only-files-live-in-private.md)'s line on what the repository keeps derived from local-only files is amended by this ADR: a public source of those statistics is named and credited.
- [ADR 0057](0057-each-folder-s-kit-is-in-a-gitignored-file-under-private-data.md)'s rule that no tracked file names what a folder holds is amended in the same way. Folder names and paths stay unnamed.
