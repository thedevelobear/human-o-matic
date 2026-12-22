# human-o-matic Guitar Pro conversion: a song between Guitar Pro and the DAW

> **Status:** Done. Its five PRs are merged and its gate is passed. M10 of [the app's plan](2026-11-08-human-o-matic.md) ([ADR 0176](../decisions/0176-guitar-pro-conversion-is-milestone-m10-built-after-m9-and-is-the-only-guitar-logic.md)), built after M9's PR 3 and before its PR 4 ([ADR 0177](../decisions/0177-m10-is-built-after-m9-s-pr-3-and-before-its-pr-4.md)), so until M9's last PR moves the site the tab runs on localhost.
> A living document. Each PR updates the progress table and the sections its work changes. Decisions are in [`../decisions/`](../decisions/).
> Last updated: 2026-12-22 (`feat/web-midi-to-gp` merged, its check in the browser and the opening of its result in Guitar Pro done, and the gate passed, so ADRs 0204 to 0210 are accepted, in the status, the progress table and section 8). Before: 2026-12-22 (`feat/web-midi-to-gp` in review with the whole site's buttons showing that they work, and its errors scrolled to, in section 8, with ADRs 0209 and 0210 proposed). Before: 2026-12-22 (`feat/web-midi-to-gp` in review after its last fixes: a row's file chosen or a row removed drops every track's unclear beats' answers, in sections 3 and 8, with ADR 0207 changed). Before: 2026-12-19 (`feat/web-midi-to-gp` in review with the song's time signature and tempo changes, given by bar in the second form, in the progress table and sections 3, 5, 7 and 8, with ADR 0208 proposed, ADRs 0206 and 0207 changed and ADRs 0032, 0194 and 0195 amended). Before: 2026-12-19 (`feat/web-midi-to-gp` in review: the tab's second form behind a switch, and the worker's `midi_to_gp` and `gp_instruments`, in the progress table and sections 2, 3, 7 and 8, with ADRs 0204 to 0207 proposed and ADR 0189 amended). Before: 2026-12-18 (`feat/midi-to-gp` merged, so ADRs 0192 to 0203 are accepted, with opening its result in Guitar Pro left for PR 5's check in the browser, and `feat/web-midi-to-gp` started). Before: 2026-12-18 (`feat/midi-to-gp` in review after its fourth fixes: only beats on a 64th grid snap to 32nds with no question, and a drum at 51 is read struck or a ghost, in sections 5 and 8, with ADRs 0194, 0199, 0200 and 0203 changed). Before: 2026-12-18 (`feat/midi-to-gp` in review after its second fixes: brushed and grace chords slurred into, keyed chords, a chord's size, the hand from the beats around it, slurs past other strings, drums' ghost velocities and 64ths at every tempo, in the progress table and sections 4, 5, 8 and 9, with ADRs 0198 to 0203 changed). Before: 2026-12-18 (`feat/midi-to-gp` in review after its first fixes: Odin III's lowest notes by string count, grace notes, runs of 64ths, shared strings, crossed chords and natural harmonics' places, in the progress table and sections 4, 5, 8 and 10, with ADRs 0202 and 0203 proposed and 0192 and 0198 to 0201 changed). Before: 2026-12-18 (`feat/midi-to-gp` in review: `from_midi.py`, with Odin III's and the bass's tunings, in the progress table and sections 2 to 5, 7 and 8, with ADRs 0192 to 0201 proposed). Before: 2026-12-18 (`feat/web-gp-to-midi` merged, so ADRs 0188 to 0191 are accepted, and `feat/midi-to-gp` started). Before: 2026-12-17 (`feat/web-gp-to-midi` in review: the Guitar Pro tab with its first form, the file's size as its one limit and drums on one note merged, in the progress table and sections 2, 3, 4, 7 and 8, with ADRs 0188 to 0191 proposed). Before: 2026-12-17 (`feat/gp-to-midi` merged, so ADRs 0182 to 0187 are accepted, and `feat/web-gp-to-midi` started). Before: 2026-12-17 (`feat/gp-to-midi` in review: `to_midi.py`, with timing, drums, plain MIDI and Odin III, the listening tests' answers, the figures of Guitar Pro's own MIDI export and Odin III's tunings, in the progress table and sections 2, 4 and 6 to 10, with ADRs 0182 to 0187 proposed). Before: 2026-12-17 (`feat/gp-file` merged, so ADRs 0177 to 0181 are accepted, and `feat/gp-to-midi` started). Before: 2026-12-17 (`feat/gp-file` in review: `gpif.py`, the blank project and the technique file Guitar Pro 8.1.5 saved, which confirms the stored form of its techniques, in the progress table and sections 2, 4 and 6 to 10, with ADR 0181 proposed). Before: 2026-12-17 (`feat/gp-file` started, with section 9's choices answered, ADRs 0177 to 0180 proposed). Before: 2026-12-17 (written).

Handoff document for an implementing agent with no prior context. Read [`AGENTS.md`](../../AGENTS.md), [the app's plan](2026-11-08-human-o-matic.md) and [ADR 0176](../decisions/0176-guitar-pro-conversion-is-milestone-m10-built-after-m9-and-is-the-only-guitar-logic.md) first. Anything not measured or read from a source named here is marked unverified.

## Progress

| # | PR | Needs from the owner | Status |
|---|---|---|---|
| 1 | `feat/gp-file`: read and write `.gp` files | Opening the written files in Guitar Pro, and saving the technique file again there, done | Merged ([#34](https://github.com/thedevelobear/human-o-matic/pull/34)). Its exit criterion was met: the four local-only files and the technique file read and write back equal, and a blank project, the technique file and a real song written back open in Guitar Pro 8.1.5 |
| 2 | `feat/gp-to-midi`: the engine from `.gp` to one MIDI file per track | The two listening tests of section 4, done | Merged ([#35](https://github.com/thedevelobear/human-o-matic/pull/35)). Its exit criterion was met: each row of section 4's table has a test, a property test keeps every note's pitch and velocity out of the keyswitch ranges, every built-in kit converts a drum track or asks, and the same file and choices give the same bytes. What section 4 leaves unheard is for M10's gate |
| 3 | `feat/web-gp-to-midi`: the Guitar Pro tab, with its first form | A check in the browser, done | Merged ([#36](https://github.com/thedevelobear/human-o-matic/pull/36)). Its exit criterion was met: the built page goes from a file to the zip with only the questions that came up, the bytes are the same natively and under Pyodide, vibrato included, and no request carries the file or its name |
| 4 | `feat/midi-to-gp`: the engine from MIDI files to one `.gp` | Opening the result in Guitar Pro, done with PR 5's check in the browser | Merged ([#37](https://github.com/thedevelobear/human-o-matic/pull/37)). Its exit criterion was met: the result opens in Guitar Pro, section 5's rules each have a test, and a property test takes songs of up to three tracks, Odin III's in each of its tunings, a bass's and another instrument's, with grace chords, slurred chords and brushes, to MIDI and back with every onset, pitch, length and technique, or its nearest, kept, and Odin III's strings, and the same MIDI from them again |
| 5 | `feat/web-midi-to-gp`: the tab's second form | A check in the browser, with opening the result in Guitar Pro, PR 4's too, then the gate, all done | Merged ([#38](https://github.com/thedevelobear/human-o-matic/pull/38)). Its exit criterion was met: the built page goes from MIDI files to the `.gp` with only the questions that came up, and the song's time signature and tempo changes given by bar, a `.gp` of three rows with a change of each has the same SHA-256 natively and under Pyodide, and no request carries a file or its name |

PR 1 came first because half of M10 depends on Guitar Pro opening a file this app writes. It does.

## 1. Goal, scope, non-goals

**Goal:** a band whose members write in Guitar Pro and in a DAW exchange songs without editing MIDI by hand. Today a drum hit exported from the DAW is a 16th whatever the rhythm, a palm mute is a low note, guitars sit an octave apart, and each drum library has its own notes.

**Scope:** the site's manual mode gains a **Guitar Pro** tab beside Re-perform and Remap, with two forms:

- **Guitar Pro to DAW:** upload one `.gp`, choose an instrument for each track or skip it, and download a zip with one MIDI file per track.
- **DAW to Guitar Pro:** add a row for each exported MIDI file, choose its instrument, and download one `.gp`.

The instruments are every built-in drum kit, Odin III for guitars, and plain MIDI for bass, synths and everything else. Every playing technique Guitar Pro writes and every one Odin III plays is converted (section 4). Files stay in the browser, as on the other tabs ([ADR 0098](../decisions/0098-the-site-is-open-to-anyone-with-its-link-held-by-limits-and-keeps-no-user-s-midi.md)).

**Non-goals:**
- Reading Ableton's `.als`, a DAW bridge, an MCP tool, or a tool for M9's agent.
- Merging an edited file into an existing project. Each conversion makes new files.
- Re-performing guitars. A converted drum file can be taken through Re-perform afterwards.
- `.gp3`, `.gp4`, `.gp5` and `.gpx`. The tab asks for a file saved by Guitar Pro 7 or later.
- Repeats, alternate endings and jumps: the file is refused, naming the bar. None of the four real files measured has one.
- Splitting one Guitar Pro drum track over two kits.

## 2. What exists, and what is missing

| Need | Existing | Missing |
|---|---|---|
| Read and write MIDI | `midi/io.py`, `midi/tempo.py` | |
| Choose a grid for each beat, triplets included | `normalize/grid.py`, and `guitarpro/from_midi.py` for note ends ([ADR 0200](../decisions/0200-lengths-let-ring-grace-notes-and-brushes-are-read-from-when-notes-start-and-end.md)) | |
| Drum notes between kits | `maps/convert.py`, the `guitar-pro` kit and every other | |
| Questions about notes a kit lacks | The `unmapped_notes` and `conversion` requests and the Remap tab's forms | |
| `.gp` files | `guitarpro/gpif.py`, with `zipfile` and `xml.etree.ElementTree`: no new dependency | |
| MIDI files from a song | `guitarpro/to_midi.py` | Nothing |
| A song from MIDI files | `guitarpro/from_midi.py` | Nothing |
| Odin III | `data/guitars/odin-iii.toml`, read by `guitarpro/guitars.py`, with its tunings and what its keys read back as | Its guessed tunings checked at M10's gate ([ADR 0192](../decisions/0192-odin-iii-s-tunings-are-worked-out-from-their-names-and-the-guesses-are-checked-at-m10-s-gate.md)) |
| A bass's tunings | `data/guitarpro/bass.toml` ([ADR 0193](../decisions/0193-the-bass-has-four-tunings-kept-as-data.md)) | |
| The forms | The site's Guitar Pro tab, both its forms, over `web/guitar_pro.py` | |
| Several files in one worker call | `midi_to_gp`, every row's file one after another in the bytes the worker takes ([ADR 0206](../decisions/0206-midi-to-gp-takes-every-row-s-file-one-after-another-and-gp-instruments-gives-the-tunings.md)) | |

New code goes in `src/human_o_matic/guitarpro/`: `gpif.py` reads and writes the file, `to_midi.py` and `from_midi.py` convert, and `guitars.py` reads a guitar's data. What the page asks for is in `web/guitar_pro.py`. Odin III's keyswitches, strings, velocity bands and tunings go in `data/guitars/odin-iii.toml`, so the code names no instrument, as with drum libraries ([ADR 0008](../decisions/0008-library-neutral-drum-maps.md)).

## 3. The two forms

### Guitar Pro to DAW
1. Choose a `.gp`.
2. Each track shows its name and a choice: **Skip**, **Odin III**, a drum kit, or **Plain MIDI**. The first guess follows the file: a drum track takes the last kit chosen on the tab in this visit, or waits for one, an electric or steel guitar takes Odin III, and the rest take plain MIDI ([ADR 0189](../decisions/0189-the-guitar-pro-tab-has-a-file-of-its-own-and-delete-my-file-now-clears-both.md)). A drum track takes a kit or Skip, and any other Skip, Odin III or plain MIDI.
3. **Convert.** Only drum notes the chosen kit can't play are asked about, in the Remap tab's forms, and a guitar that can't play a track's notes is refused under that track.
4. The page lists what was changed or left out, by track and bar, short and with a count ([ADR 0190](../decisions/0190-the-worker-gives-a-guitar-pro-file-s-tracks-a-short-list-of-changes-and-a-stored-zip-and-keeps-nothing.md)).
5. Download the zip: `<track>-<instrument>.mid` for each track, all starting at bar 1, each with the song's tempo map and time signatures.

### DAW to Guitar Pro
1. Enter the **BPM**, bar 1's tempo. It is required: none of 18 clips exported from Ableton Live held a tempo. **+ Add a change** adds a time signature or a tempo from a bar, counted from 1 as the DAW's ruler counts it, since a clip holds neither: Ableton Live writes 4/4 and no tempo whatever the arrangement holds. Until the first time signature given, the files' holds, and files that disagree are refused ([ADR 0208](../decisions/0208-the-midi-form-takes-the-song-s-time-signature-and-tempo-changes-each-from-a-bar.md)).
2. **+ Add instrument** adds a row: a MIDI file, a track name, filled from the file's name, and a type: a drum kit, **Odin III**, **Bass** or **Other**.
3. Odin III and Bass rows also take a **tuning**, since MIDI has none and Guitar Pro places each note on a string. Odin III offers the plug-in's own twelve ([ADR 0192](../decisions/0192-odin-iii-s-tunings-are-worked-out-from-their-names-and-the-guesses-are-checked-at-m10-s-gate.md)), and Bass four ([ADR 0193](../decisions/0193-the-bass-has-four-tunings-kept-as-data.md)). A row with a note no string of its tuning reaches is refused, naming the bar ([ADR 0196](../decisions/0196-a-note-out-of-reach-of-every-string-refuses-its-row.md)), and an Other row is written on a six-string lowered by octaves ([ADR 0197](../decisions/0197-a-row-of-anything-else-is-written-on-a-six-string-lowered-by-octaves.md)).
4. Rows with the same track name become one Guitar Pro track, so drums split over two libraries come back together. They must be one instrument in one tuning, though drum rows may each have their own kit, and what is asked or refused is shown under its row ([ADR 0194](../decisions/0194-midi-files-become-a-song-by-rows-asked-about-and-refused-by-row.md)). A file with no time signature takes the others' ([ADR 0195](../decisions/0195-a-midi-file-without-a-time-signature-takes-the-others.md)).
5. Download the `.gp`, with the same list of changes.

The page says that each file must cover the song from bar 1 as one clip.

A switch at the top of the tab, "Guitar Pro → MIDI" first, shows one form at a time, and each keeps what it holds ([ADR 0204](../decisions/0204-the-guitar-pro-tab-switches-between-its-two-forms-and-each-keeps-what-it-holds.md)). In this one, a chosen file names its row's track until the user does, a drum row takes the last kit chosen on the tab, a guitar or the bass its standard tuning, "Remove this row" takes a row away, a changed row drops its answers, its track's unclear beats' and the result, a row's file chosen or a row removed every track's unclear beats' too, a time signature changed drops every track's unclear beats', every row's refusal and the result, and a tempo changed the result alone ([ADR 0207](../decisions/0207-the-midi-form-is-a-row-for-each-file-and-a-changed-row-drops-its-answers-and-its-track-s-unclear-beats.md)). The download is `<first row's file name>-converted-<n>.gp` ([ADR 0205](../decisions/0205-a-gp-of-midi-files-is-named-after-the-first-row-s-file-converted.md)).

## 4. Techniques

### Odin III's map
Read from the plug-in's own Keyswitch List. Its octaves count from C-2 as MIDI note 0, so middle C is C3, as in Ableton Live. Songs of the owner's agree: they hold 28 under palm-muted notes, and 33 to 35 were measured as dead mutes.

| Note | Plays | Note | Plays | Note | Plays |
|---|---|---|---|---|---|
| 0 | Slide slow from up | 12 | Down open palm mute | 24 | Alternate picked |
| 1 | Slide slow from down | 13 | Hammer-on | 25 | Down picked |
| 2 | Slide slow to down | 14 | Pull-off | 26 | Up picked |
| 3 | Slide slow to up | 15 | Up open palm mute | 27 | Alternate mute semi closed |
| 4 | Slide fast from up | 16 | Bend up fast | 28 | Down mute semi closed |
| 5 | Slide fast from down | 17 | Bend up slow | 29 | Up mute semi closed |
| 6 | Slide fast to down | 18 | Auto slide (*) | 30 | Alternate mute closed |
| 7 | Slide fast to up | 19 | Scrapes | 31 | Down mute closed |
| 8 | Auto power chord (*) | 20 | Tremolo picked | 32 | Up mute closed |
| 9 | Finger pluck open | 21 | Natural harmonic | 33 | Alternate mute dead |
| 10 | Finger pluck dead | 22 | Pinch harmonic | 34 | Down mute dead |
| 11 | Thumb slap | 23 | Nasty pinch harmonic | 35 | Up mute dead |

- **Strings:** 101 to 108 choose strings 8 to 1.
- **Velocity:** 127 plays a pinch harmonic, 35 to 126 alternate picking, 25 to 34 a palm mute, 15 to 24 a closed one and 0 to 14 a dead one. The list is right, and a keyswitch held under the note beats its velocity.
- **Slides:** the names say what the slide does to the note sent. "From up" and "from down" start at its pitch and leave it, up for 0 and 4 and down for 1 and 5, which was heard. "To down" and "to up" arrive at it, from above for 2 and 6 and from below for 3 and 7. That is inferred from the names, and from 2, which was heard to slide down as its note began. 3, 6 and 7 are unheard. All four are to be heard at M10's gate.
- (*) The list marks these two with an asterisk it doesn't explain. Both work only while they are held: 8 makes a power chord of a note, and 18 slides between two notes that overlap.

Notes are written 12 above Guitar Pro's pitch, so 6str E Standard's low E, 40, is Odin's 52. A note that would land on 35 or lower, or on 101 or higher, is refused, naming its bar and its track, because it would be a key. The user then chooses another instrument for that track. Odin III sounds nothing under 46 with six strings, 41 with seven and 36 with eight, whatever the tuning, `lowest_played` in `data/guitars/odin-iii.toml`. A note from 36 up to under its track's lowest stays in the file, silent, and is listed by its bars, saying to set Odin III to more strings for that track ([ADR 0202](../decisions/0202-odin-iii-s-lowest-note-is-set-by-its-string-count-and-a-note-under-it-is-kept-and-listed.md)).

**How a keyswitch is held,** as the listening tests settled:
- One at a time, under its notes and no others. Two held together don't combine. A note that asks for two plays one, in the order scrape, dead note, palm mute, harmonic, slap, pop, tremolo, legato slide, hammer-on or pull-off, slide in, slide out and pick stroke. A chord whose notes ask for different ones plays the one most of them ask for. Both are listed.
- It changes the notes struck at its tick or while it is held, and never one that already sounds. So it is pressed at its note's own tick, or before it for the three below, and let go before the next note without it is struck. Each strike of a trill or of tremolo picking is a note of its own here: the first has a slide in, and the last a slide out. A technique that starts on a tied note isn't played, and is listed.
- 13, 14 and 18 need the note before to sound on into theirs, since notes that only touch are picked. It does for a quarter of a beat, and at most half of the second note. The key is pressed a 32nd before the second note, and never in the first half of the note before.
- A string key is pressed with each note, at its tick and just before it. A chord takes one for each note.

### Guitar Pro to Odin III, and back
Names in the second column are the file's own, read in four real files or in alphaTab's source (section 10). Guitar Pro 8.1.5 opened the technique file and saved every one of them back as written, so each is confirmed as notation, but `Accent` 2, staccatissimo, and the rasgueado patterns beside `ii_1`, which the file doesn't have: those are alphaTab's alone, unverified.

What the fourth column leaves open, such as the mute strokes, 8's fifth, 16 and 17's shapes and the wheel's vibrato, is in [ADR 0198](../decisions/0198-odin-iii-s-keys-and-the-pitch-wheel-are-read-back-as-their-nearest-technique.md).

| Technique | In the `.gp` | Written for Odin III | Read from Odin III |
|---|---|---|---|
| Palm mute | `PalmMuted` | 28, or 29 on an up stroke ([ADR 0179](../decisions/0179-a-guitar-pro-palm-mute-plays-odin-iii-s-semi-closed-mute.md)) | 12, 15, 27 to 32, or velocity 15 to 34 |
| Dead note | `Muted` | 33, 34 down, 35 up | 10, 33 to 35, or velocity up to 14 |
| Pick stroke | `PickStroke` | 25 down, 26 up | 25, 26, and the stroke of a mute |
| Hammer-on, pull-off | `HopoOrigin`, `HopoDestination` | 13 when the pitch rises, 14 when it falls, the note before sounding on into it | 13, 14, joined to the note before |
| Tapping | `Tapped`, `LeftHandTapped` | As a hammer-on. With no other pitch before it on its string it has no keyswitch, so it is picked, and listed | As a hammer-on |
| Legato slide | `Slide` 2 | 18, the first note sounding on into the next. A keyswitch of the first note's own ends as 18 starts | 18 |
| Shift slide | `Slide` 1 | The next note struck with the slide in from the first one's side: 7 going up, 6 going down. A next note with a keyswitch of its own keeps that one, and the slide is listed | 2, 3, 6 or 7 on a note struck as another ends |
| Slide out | `Slide` 4 down, 8 up | 1 or 5 down, 0 or 4 up: the slow one for a quarter note, the fast one under it. They slide from the note's start, so a longer one, its ties counted, moves 2 semitones on the pitch wheel instead, as in plain MIDI, over the end of its last tied note, unheard | 0, 1, 4, 5 |
| Slide in | `Slide` 16 from below, 32 from above | 3 or 7 from below, 2 or 6 from above: slow from a quarter note up | 2, 3, 6, 7 |
| Pick scrape | `Slide` 64, 128 | 19 | 19, as 64 |
| Bend, pre-bend, release | `Bended` and its points | The pitch wheel, along the points, up to 2 semitones. 16 and 17 bend a whole tone up and aren't written | The pitch wheel, 16, 17 |
| Tremolo bar | `Whammy` and its points | The pitch wheel, along the points | As a bend |
| Vibrato | `Vibrato`, `VibratoWTremBar` | The pitch wheel, a shallow or a wide wave | A wave on the wheel |
| Harmonics | `Harmonic`, `HarmonicType`, `HarmonicFret` | Natural 21, its note an octave under where it sounds; artificial, pinch, tap and semi 22, and feedback 23, at the fretted note | 21 natural; 22, 23 or velocity 127 pinch |
| Tremolo picking | `Tremolo` | Written out at `1/2` and `1/4`. 20 at `1/8`, but written out when a mute, a harmonic, a scrape, a slap or a pop has the key, when another voice strikes a note meanwhile, or when the note is held on after its tremolo. Before a hammer-on, a pull-off or a legato slide it is not: 20 is let go as the slur's key is pressed, up to a 32nd before the note ends | 20, as `1/8` |
| Trill | `Trill` | Written out with 13 and 14, each note sounding on into the next | As the notes played |
| Grace note | `GraceNotes` | A short note before or on the beat | A very short note just before another |
| Brush, arpeggio, rasgueado | `Brush`, `Arpeggio`, `Rasgueado` | The chord's notes spread in time | Spread chord notes, as a brush |
| Slap, pop | `Slapped`, `Popped` | 11, 9 | 11, 9 |
| Let ring | `LetRing` | Held until its string plays again | Notes held past the next one |
| Staccato | `Accent` 1, 2 | Half, and a quarter, of the length | As the length played |
| Ghost, accent, heavy accent | `AntiAccent`, `Accent` 8, 4 | Velocity | Velocity, against the notes around it |
| Dynamics, hairpins | `Dynamic`, `Hairpin` | Velocity | Velocity |
| String and fret | `String`, `Fret` | 101 to 108, with each note | 101 to 108, else section 5's choice |
| Power chord | Its notes | Its notes | 8, as its notes |

- **Where a harmonic sounds** is in `HarmonicFret`, not in the note's pitch, which is always the fretted one. For a natural harmonic it is the place on the string, 2.4, 3.2, 4, 5, 5.8, 7 or 12 in the real files, where the note's `Fret` is the nearest whole fret. For the other kinds it is the place above the fretted note. 12 sounds an octave up, 7 an octave and a fifth, 5 two octaves. These are a string's overtones, the nearest to the place given. alphaTab's table gives the same at every place in the real files. Guitar Pro's own MIDI export confirms the one at 12, the only one measured. The technique file has 12 in every harmonic bar, so its natural harmonic sounds at the pitch its fret plays anyway.
- **Velocity stays between 35 and 126** for every note but a pinch harmonic. Without this an accented *fff* note could play a pinch harmonic and a *ppp* one a mute. The four real files hold 412 *fff* beats.
- **No sound in Odin III:** wah, golpe, fades and volume swells. They are listed on the page by bar, never dropped silently.
- **Lost on the way back:** Odin's mute depths, the kinds of harmonic beyond natural and pinch, tapping and the tremolo bar come back as their nearest technique above.

### Plain MIDI
Pitch, length, velocity, let ring, grace notes, spread chords, written-out tremolo and trills, and bends, slides, vibrato and the tremolo bar on the pitch wheel, within two semitones ([ADR 0185](../decisions/0185-plain-midi-bends-within-two-semitones-and-sends-no-range-message.md)). A legato slide within the range holds its first note. Mutes, harmonics and strokes have no plain form and are listed. A harmonic plays the pitch it sounds at, as in Guitar Pro's own export. A hammered or pulled note is a step softer than its dynamic. Read back, the wheel gives bends and vibrato.

The wheel bends every note of the channel, so it follows the last struck of the notes that bend, and the bars where another sounds with it are listed. It goes back to the centre as the next note is struck, or at once when another still sounds. Odin III's wheel is the same, but that keyswitches play its slides, except out of a long note: it reaches 2 semitones each way and ignores the message that sets a range. Every bend and tremolo bar move in the real files is a whole tone at most.

One pitch twice at once is one note, the louder, and is listed. A note ends where its pitch is struck again.

### Drums
Ghosts and accents are velocities, a grace note is a flam 25 ms before its hit ([ADR 0186](../decisions/0186-a-drum-s-grace-notes-from-guitar-pro-are-a-flam-25-ms-before-the-hit.md)), tremolo is written out, and chokes, rimshots and open hats are articulations through the maps. A note names its drum by its place in its track's own list of articulations, and each of those has a number, which is the note of the `guitar-pro` map. The `.gp` is read by these articulations, not through Guitar Pro's MIDI numbers for playback: there a rimshot, 91, sounds as a plain snare, 38, and a half-open hat, 92, as an open one, 46. The track is written with those numbers and remapped from the `guitar-pro` kit by `remap.py`, so what a kit can't play is asked as the Remap tab asks it. Drums that the kit plays with one note at one tick are then one note, the louder, and are listed ([ADR 0188](../decisions/0188-guitar-pro-drums-that-a-kit-plays-with-one-note-at-one-tick-are-one-note-the-louder.md)).

### Time
- **Bars** last their time signature. A short one ends in silence. A long one is cut at its line, and listed when a note is cut or left out. In the real files only rests and the ends of notes are lost, never a note's start.
- **Swing** moves the notes ([ADR 0182](../decisions/0182-a-guitar-pro-bar-with-a-swing-feel-is-written-swung.md)), a **pickup bar** is a full one with silence first ([ADR 0183](../decisions/0183-a-guitar-pro-pickup-bar-is-written-as-a-full-bar-with-silence-first.md)), and a **fermata** is only listed ([ADR 0184](../decisions/0184-a-guitar-pro-fermata-is-listed-and-never-played.md)).
- **Every file** is one track of format 0, so one clip in Ableton Live, and ends at the song's last bar line. It has the song's tempo map, time signatures and sections, as marker events, which Re-perform reads as sections. A tempo that moves evenly to the next one goes in steps of at most 1 BPM.
- **Two staves** of a track, as a piano's, are one file.

### How loud, how long and how far
They are constants at the top of `to_midi.py`. "Measured" is in Guitar Pro's own MIDI export of the technique file. "This app's" are drafted unheard, and may change at M10's gate. The export plays mutes, slides, vibrato, the tremolo bar, brushes, let ring, strokes, ghosts, accents and hairpins as plain notes at one velocity, so it says nothing on those.

| What | Figure | Source |
|---|---|---|
| Dynamics | *ppp* to *fff* are 25, 38, 51, 64, 76, 89, 102 and 114: 2 to 9 tenths of 127, and *f* when a beat has none | Measured. *f* is alphaTab's |
| Ghost, accent, heavy accent | A step of that scale softer, one louder, two louder | alphaTab, on its own scale |
| A drum's ghost | 51/89 of its beat's velocity: 51 at *f*, 58 at *ff* | This app's, so that Re-perform reads it as a ghost ([ADR 0187](../decisions/0187-a-drum-s-ghost-note-from-guitar-pro-is-51-89-of-its-beat-s-velocity.md)) |
| A hammered or pulled note, plain MIDI only | A step softer | alphaTab, on its own scale. The export doesn't |
| Hairpin | Evenly by time to the next dynamic, or a step louder or softer when that one goes the other way or is missing | This app's |
| Grace notes | One lasts a 32nd | Measured, before the beat and on it |
| | Two last a 64th each, and three or more a 128th each | alphaTab |
| | At most half of the beat they take it from | This app's |
| Trill | 32nds, and a speed of its own is listed | Measured. Where the file keeps a speed isn't known: the technique file's trill has no extended property, and the real files have no trill |
| Tremolo picking | `1/2`, `1/4` or `1/8` of a quarter note | Measured on a quarter, and at `1/4` on a half |
| | The same share of the note's own length under a quarter | Notation's own rule, unverified. The real files have such notes |
| Brush | What the file says, else a quarter of the beat divided by its notes, and the whole beat for an arpeggio | alphaTab |
| | At most half of the beat | This app's |
| Rasgueado | One brush downwards, listed | This app's |
| Staccato, staccatissimo | Half, and a quarter | Half is measured. The second is this app's: alphaTab has a third |
| Let ring | Until the string is struck again, the voice rests or a bar's length has passed | alphaTab |
| Bend | Straight between its points, where 100 is a whole tone | Measured |
| A bend tied on | Goes on over the ties, up to one with a bend of its own | alphaTab |
| Slide in or out, plain MIDI | Two semitones over a quarter of the note | This app's. alphaTab has three, past the wheel's range |
| Slide to the next note, plain MIDI | Over the second half of the note | alphaTab |
| Vibrato | Slight: a quarter tone from top to bottom, every 360 ticks of 960 to a quarter note. Wide: a semitone, every 240 | alphaTab |
| Tremolo bar vibrato | Wide: a semitone each way, every 480 ticks | alphaTab |
| | Slight: half that | This app's. alphaTab has the wide one's depth for both |

### The listening tests
The owner plays generated MIDI files through Odin III, in its 6str E Standard tuning, with a bar for each question. What they settled, on 2026-12-17:
1. Two keyswitches held together don't combine: 1 with 2 sounded doubled, and a palm mute beat a slide out.
2. A string key works at its note's own tick. One for a whole chord and one for each of its notes both lose nothing. A key whose string can't reach the note is ignored.
3. 21 sounds an octave above the note sent. The second test's harmonics varied but seemed right. 22's pitch wasn't clear.
4. The wheel reaches 2 semitones each way, and the range message is ignored.
5. 8 and 18 work while they are held and not after. 18 needs the notes to overlap, as 13 and 14 do.
6. The velocity bands are always on with no keyswitch held, and a held one beats them.
7. 16 and 17 bend a whole tone up from the note.
8. 1 and 5 start at the note's pitch and slide down, and 0 and 4 slide up. 4 and 5 are the faster ones. They start as soon as the key and the note are both there.
9. A keyswitch does nothing to a note that already sounds: 2, 3, 6 and 7 were pressed on the third beat of one.
10. A keyswitch works at its note's own tick, and stops when it is let go.
11. 18 pressed just before the second of two overlapping notes slides into it, and so does a chain of them.
12. Odin III sounds nothing under 46 with six strings, 41 with seven and 36 with eight, whatever the tuning, as its window showed on 2026-12-18 ([ADR 0202](../decisions/0202-odin-iii-s-lowest-note-is-set-by-its-string-count-and-a-note-under-it-is-kept-and-listed.md)).

Left for M10's gate: that 2, 3, 6 and 7 arrive at their note, a long note's slide out on the wheel, the end of a `1/8` tremolo that is slurred into the next note, and every figure above marked as this app's.

### Odin III's tunings
From the plug-in's menu, 2026-12-17: 8str F# Standard, 8str Double Drop E, 8str Double Drop D, 8str Double Drop C, 7str B Standard, 7str Drop A, 7str Drop G, 7str Drop F, 6str E Standard, 6str Drop D, 6str Drop C and 6str Drop B. The menu gives names only, so each string's pitch is worked out from its name by standard intervals, from Guitar Pro's 40 45 50 55 59 64 for 6str E Standard ([ADR 0192](../decisions/0192-odin-iii-s-tunings-are-worked-out-from-their-names-and-the-guesses-are-checked-at-m10-s-gate.md)), and kept in `data/guitars/odin-iii.toml`, lowest first.

| Tuning | Guitar Pro's pitches | |
|---|---|---|
| 8str F# Standard | 30 35 40 45 50 55 59 64 | |
| 8str Double Drop E | 28 35 40 45 50 55 59 62 | Unverified |
| 8str Double Drop D | 26 33 38 43 48 53 57 60 | Unverified |
| 8str Double Drop C | 24 31 36 41 46 51 55 58 | Unverified |
| 7str B Standard | 35 40 45 50 55 59 64 | |
| 7str Drop A | 33 40 45 50 55 59 64 | |
| 7str Drop G | 31 38 43 48 53 57 62 | Unverified |
| 7str Drop F | 29 36 41 46 51 55 60 | Unverified |
| 6str E Standard | 40 45 50 55 59 64 | |
| 6str Drop D | 38 45 50 55 59 64 | |
| 6str Drop C | 36 43 48 53 57 62 | Unverified |
| 6str Drop B | 35 42 47 52 56 61 | Unverified |

"Double Drop" is read as on a six-string, the lowest and the highest strings a whole tone down, and a drop below D as every string lowered with the lowest: those are guesses. What the plug-in shows, read on 2026-12-18: a string key forces its string, F6 to C7 being strings 8 to 1, notes 101 to 108, and the lowest note sounds by string count alone, A#1 (46) on every six-string, F1 (41) on every seven-string and C1 (36) on every eight-string. Double Drop C's low C, 24, is 36 in Odin III, and Drop F's low F, 29, is 41: both match. 6str Drop B's low B, 35, would be 47, one above 46, which isn't explained.

The lowest notes are 46 on a six-string, 41 on a seven-string and 36 on an eight-string, whatever the tuning ([ADR 0202](../decisions/0202-odin-iii-s-lowest-note-is-set-by-its-string-count-and-a-note-under-it-is-kept-and-listed.md)). Live shows Odin III's tuning only as its choice of these twelve names, "Tuning Scale Choice", and no string's open note, as read on 2026-12-18. So each guess is checked by ear at M10's gate, a string's open note at a time.

## 5. Notation from MIDI

- **Onsets** snap to the grid `normalize/grid.py` picks for each beat, at the tempo given for its bar, and the bars are those of the time signatures the files and the user give ([ADR 0208](../decisions/0208-the-midi-form-takes-the-song-s-time-signature-and-tempo-changes-each-from-a-bar.md)). Unclear beats are asked about as they are today, on the track's first row, and the song waits for the answer ([ADR 0194](../decisions/0194-midi-files-become-a-song-by-rows-asked-about-and-refused-by-row.md)). In one humanized song, 840 of 1,059 drum notes were off the grid, by a median of about 5 ms and at most 40. Notes within the limb window are one chord, a strummed one is a brush, and a note just before another is a grace note, a grace beat for each set struck at once ([ADR 0200](../decisions/0200-lengths-let-ring-grace-notes-and-brushes-are-read-from-when-notes-start-and-end.md)). A run of such notes longer than a 16th, such as 64ths, is notes. A beat that a 64th grid fits better than the others, by `normalize/grid.py`'s measure, has its notes on 32nds, at any tempo, with no question, and listed. Every other unclear beat is asked about, notes under a 32nd apart included, and notes that snap to one step are struck at once and listed ([ADR 0203](../decisions/0203-notes-on-a-64th-grid-snap-to-32nds-and-notes-that-meet-are-listed.md)).
- **Drum lengths** are ignored. A hit lasts until the track's next hit or the barline, written as the longest single value that fits, dotted included, then rests. Drums are never tied, so one hit in a bar of 4/4 is a whole note.
- **Other lengths** snap to the grid, and one that ends within a 32nd of the next onset is closed up to it. A note over a barline is split and tied. The grid is the one of the beat it ends in that has every onset there, and a note held past the next is let ring ([ADR 0200](../decisions/0200-lengths-let-ring-grace-notes-and-brushes-are-read-from-when-notes-start-and-end.md)).
- **One voice** a track, as in the drum tracks of the files measured ([ADR 0180](../decisions/0180-drums-written-to-guitar-pro-take-one-voice.md)).
- **Strings and frets:** string keys decide where there are any. A chord's keys choose its strings, and where they fit its notes in more than one way, the way nearest the hand is taken, not the order of the pitches. A key whose string can't reach its note is ignored for that note ([ADR 0198](../decisions/0198-odin-iii-s-keys-and-the-pitch-wheel-are-read-back-as-their-nearest-technique.md)). Otherwise the choice nearest the hand in the beats before and after, with each chord's notes on strings of their own and within a four-fret stretch where possible. Where they can't all have one, as few as must share a string, and the beat is listed. A chord of more than eight notes takes its strings in the order of its pitches, as every way of playing it isn't weighed ([ADR 0201](../decisions/0201-strings-and-frets-go-where-the-hand-moves-least.md)).
- **How loud:** each bar's dynamic and each beat's, with accents and ghosts, so that every velocity of a song from Guitar Pro comes back the same through `to_midi.py`, but in a drum beat whose notes no one dynamic writes. 51, struck at *p* and a ghost at *f*, is read whichever way one dynamic writes its beat. A drum track of other velocities is read by its ghosts' share of the louder notes, and comes back near ([ADR 0199](../decisions/0199-loudness-is-read-back-as-a-bar-s-dynamic-each-beat-s-and-accents-and-ghosts.md)).
- **Crashes:** Guitar Pro has two, so a kit's third and fourth become its second, and the list says so, as "crash.3.hit is written as crash.2.hit". Drums that Guitar Pro writes as one note at one tick are one, the louder, and listed.

## 6. The `.gp` file

- A zip of `VERSION` and `Content/`, with the score in `Content/score.gpif`, as XML, and `BinaryStylesheet`, `PartConfiguration`, `LayoutConfiguration` and `Preferences.json` beside it. Guitar Pro 8 adds `Content/ScoreViews/`, `Content/Stylesheets/` and `meta.json`, all layout, and still writes 7.0 in `VERSION`.
- The app writes Guitar Pro 7's parts, with an empty stylesheet. Guitar Pro 8.1.5 opens the result and fills in the rest as it saves. Whether it opens a file with the score alone is untested.
- Bars, voices, beats, notes and rhythms are flat lists that refer to each other by ID. A bend or tremolo bar value of 100 is a whole tone, and its offsets are percentages of the note.
- **What a read keeps:** bars, voices, beats, notes, every technique above, tunings, capos, keys, time signatures, the tempo map, texts, and since PR 2 `TripletFeel`, `Anacrusis`, fermatas and section markers. How the file stores those four, and a tempo that moves evenly to the next, is alphaTab's alone, unverified: neither the real files nor the technique file has one, and no file with them will be made in Guitar Pro.
- **What it passes over, on purpose,** since no conversion uses it, as `PASSED_OVER` in `gpif.py` lists it ([ADR 0181](../decisions/0181-a-gp-file-s-titles-credits-and-sound-changes-are-passed-over.md)): how the score looks and sounds in Guitar Pro, a track's changes of sound in the middle of the song included, the title, artist, album and credits, and the spelling of a pitch, which a write gives in sharps.
- **Everything else it doesn't know** is reported, with its track and bar: an element, or a word such as a new kind of fade. A number out of its range is a malformed file, and is refused.
- **What real files hold:** bars whose beats don't fill the time signature, in three of the four, from three and a half quarter notes short to one too long, and negative frets, in one. A note's pitch is its `Midi`. `TransposedPitch` isn't reliable: in two files it is 18 above the pitch where the track is written 12 above.
- Writing fills a blank project of this app's own, text in `data/guitarpro/blank.toml` with the fewest parts Guitar Pro needs, written from the format's facts, with its list of 95 drum sounds taken from alphaTab's source code ([ADR 0178](../decisions/0178-the-blank-guitar-pro-project-is-this-app-s-own-data-and-the-technique-file-is-saved-by-guitar-pro.md)).
- alphaTab is MPL-2.0: take facts about the format from it, and no code.

## 7. Limits and safety

The one limit on a `.gp` is its size, 2 MB, checked before anything is read ([ADR 0191](../decisions/0191-the-size-of-a-gp-file-is-its-one-limit.md)). A whole song is about 100 to 220 KB, and the conversion runs in the user's own browser tab. Only the score is read from the zip. XML with a document type is refused, and so are a number out of its range and a song longer than a MIDI file can hold. A tempo after the last bar is reported and left out, and so is a time signature or a tempo given in the MIDI form from after the last bar of its song. That form takes at most 64 changes, from bars 1 to 10,000, time signatures of 1 to 32 beats of 1, 2, 4, 8, 16 or 32, as Guitar Pro 8 takes them, and tempos from 3.577 to 1000 BPM, none from bar 1, whose tempo is the BPM.

MIDI files keep [ADR 0098](../decisions/0098-the-site-is-open-to-anyone-with-its-link-held-by-limits-and-keeps-no-user-s-midi.md)'s limits, with at most 32 rows. File names in the zip are made from track names with anything but letters, digits, spaces, `-` and `_` removed, and numbered when they repeat ([ADR 0190](../decisions/0190-the-worker-gives-a-guitar-pro-file-s-tracks-a-short-list-of-changes-and-a-stored-zip-and-keeps-nothing.md)). "Delete my file now" clears this tab's files too, the rows' included ([ADR 0189](../decisions/0189-the-guitar-pro-tab-has-a-file-of-its-own-and-delete-my-file-now-clears-both.md), [ADR 0207](../decisions/0207-the-midi-form-is-a-row-for-each-file-and-a-changed-row-drops-its-answers-and-its-track-s-unclear-beats.md)).

## 8. PRs, tests and the gate

1. **`feat/gp-file`.** Exit: each local-only file in `private/`, and the technique file, reads and writes back with every bar, beat, note and technique equal, and the owner opens a written one in Guitar Pro. The technique file is built in the tests, opened in Guitar Pro and saved again there, and the saved copy, in Guitar Pro's own words, is what confirms each technique's stored form.
2. **`feat/gp-to-midi`.** `to_midi(song, choices)` takes a choice for each track, a drum kit with its answers, a guitar of `data/guitars/` or plain MIDI, and gives the files, what was changed or couldn't be played by track and bar, and the questions a drum kit leaves. A track with no choice is skipped. Exit: a test for every row of section 4's table, and for velocities and pitches staying out of the keyswitch ranges; every built-in kit converts a drum track or asks; the same file and choices give the same bytes.
3. **`feat/web-gp-to-midi`.** Exit: the form goes from a file to the zip with only the questions that came up, natively and under Pyodide the same bytes, and no request carries the file. As built:
   - The worker's `gp_tracks` and `gp_to_midi` are in `web/guitar_pro.py` ([ADR 0190](../decisions/0190-the-worker-gives-a-guitar-pro-file-s-tracks-a-short-list-of-changes-and-a-stored-zip-and-keeps-nothing.md)), and the page's third tab is in `useManual.ts` and `Manual.tsx`, over the Remap tab's forms ([ADR 0189](../decisions/0189-the-guitar-pro-tab-has-a-file-of-its-own-and-delete-my-file-now-clears-both.md)).
   - Drums that a kit plays with one note at one tick are one note ([ADR 0188](../decisions/0188-guitar-pro-drums-that-a-kit-plays-with-one-note-at-one-tick-are-one-note-the-louder.md)). The real files make 4,338 such pairs over 158 of the 161 kits.
   - A note outside a guitar's range is in `Converted.refused`, by the track's index, and the other tracks are still converted, so the form offers another instrument for that track.
   - 12 numbers of the blank project's kit aren't in the `guitar-pro` map, such as 30, a reverse cymbal, which one real song uses, so they are asked about whatever the kit. The question doesn't offer `from_map` here.
   - The two zips of `tests/web/flow.json` have the same SHA-256 natively and under Pyodide. Both are of the technique file, which has vibrato. So do the zips of the four real files.
   - The largest real file, 219 KB, takes 0.5 seconds to list and 0.9 to read and convert under Pyodide in Node. In headless Chrome, on the built page, its tracks show after 0.75 seconds, and a conversion and the zip take about 1.1 each.
4. **`feat/midi-to-gp`.** Exit: section 5's rules each have a test; a property test that a song taken from `.gp` to MIDI and back keeps every onset, pitch, string and length, and each technique or its nearest in section 4; the result opens in Guitar Pro. As built:
   - `from_midi(rows, bpm)` in `guitarpro/from_midi.py` gives the song, what was changed, the questions and the refusals, each by row ([ADR 0194](../decisions/0194-midi-files-become-a-song-by-rows-asked-about-and-refused-by-row.md)).
   - The property test draws songs of one to three tracks in 4/4, 3/4 or 2/4: Odin III's in any of its tunings, a bass's in any of its four, and another instrument's. They have chords on strings in any order, some brushed, triplets, ties, including over bar lines, and runs of two or three grace notes or chords of two. Odin III's also have every technique that has a key, slurs between notes or chords, brushed chords slid or slurred into, slides, bends, vibrato and natural harmonics at each of Guitar Pro's places, and the nearest of section 4 for the other kinds of harmonic, the scrape up and the palm mute on a down stroke. A bass's and the other's have the wheel's bends and vibrato. Every onset, pitch, length and technique comes back, and Odin III's strings, a chord's as the strings it is on ([ADR 0198](../decisions/0198-odin-iii-s-keys-and-the-pitch-wheel-are-read-back-as-their-nearest-technique.md)). Sent to MIDI again, the result gives the same notes and velocities.
   - Left out of the property test, as its docstring gives, with why:
     - drums, whose lengths and kits have tests of their own;
     - a lone grace note, which comes back as a 32nd note. Grace notes are two or three, notes or chords of two, from 90 BPM, with no technique or slur, before a chord with any, and only after a note of one plain value with none, since after a tie, a triplet or a rest the note before may come back too short for them;
     - tapping, which comes back picked where no note comes before it;
     - techniques on a tied note, or just before grace notes, which move with the note's end, and bends and vibrato but on a note alone of a quarter or more, as the wheel needs the time;
     - a slurred chord whose keys fit its notes more than one way, which comes back paired as the hand chooses ([ADR 0198](../decisions/0198-odin-iii-s-keys-and-the-pitch-wheel-are-read-back-as-their-nearest-technique.md)), one hammered up on a string and pulled down on another, or shifted into, which ask for keys by the way each note goes, and one onto a pitch the chord before holds, which MIDI can't sound twice;
     - a brush that comes back as notes, where its notes don't rise with its strings, spread over less than half a 32nd or come 45 ms apart or more, and a brushed chord with a technique but a slide in or a slur into it;
     - let ring, trills, staccato and hairpins, which have tests of their own, since they come back as what is played;
     - slurs, slides and the keys' techniques on plain rows, which have no keys.
   - Other tests hold each of: a brushed chord or a grace chord slid or hammered into, a key whose string can't reach its note, the hand placed by the notes around it, a keyed chord placed by the note after it, a chord of 32 notes placed in under a second, about a millisecond natively, slurs past notes on other strings and with nothing before them, a drum track's ghosts at their own velocities, sixteen 64ths at 90, 120, 150, 187 and 200 BPM, and three beats played loose at 120 BPM, notes under a 32nd apart among them, that are asked about.
   - The technique file comes back from Odin III's MIDI with each technique or its nearest, but a long slide out, which comes back as a bend ([ADR 0198](../decisions/0198-odin-iii-s-keys-and-the-pitch-wheel-are-read-back-as-their-nearest-technique.md)), a lone grace note, which is a 32nd note at any tempo ([ADR 0200](../decisions/0200-lengths-let-ring-grace-notes-and-brushes-are-read-from-when-notes-start-and-end.md)), tapping with no note before it, which is picked, a trill, which is its notes slurred, and a staccato note, which is its length. A test holds what each bar comes back as.
   - The four real files' tracks, taken to MIDI and back, take 0.3 to 0.6 seconds a song natively. Three tracks of one are refused for their negative frets ([ADR 0196](../decisions/0196-a-note-out-of-reach-of-every-string-refuses-its-row.md)), four tracks of two others ask about beats with triplets or 32nds, and two tracks of the fourth have beats on a 64th grid, which are on 32nds with no question, and listed.
5. **`feat/web-midi-to-gp`.** Exit: as PR 3, with several files. As built:
   - The worker's `gp_instruments` and `midi_to_gp` are in `web/guitar_pro.py` ([ADR 0206](../decisions/0206-midi-to-gp-takes-every-row-s-file-one-after-another-and-gp-instruments-gives-the-tunings.md)): every row's file comes one after another in the bytes the worker takes, each within [ADR 0098](../decisions/0098-the-site-is-open-to-anyone-with-its-link-held-by-limits-and-keeps-no-user-s-midi.md)'s limits, and what is asked, refused or changed comes by row. Each guitar's and the bass's standard tuning is in its data file.
   - The song's time signature and tempo changes are given by bar, below the BPM, and `from_midi(rows, bpm, times, bpms)` and `midi_to_gp` take them by bar from 0. The files' time signature holds until the first given, a tempo starts at its bar's start, and one given from after the last bar is listed for the whole song and left out ([ADR 0208](../decisions/0208-the-midi-form-takes-the-song-s-time-signature-and-tempo-changes-each-from-a-bar.md)). Tests hold a song from 4/4 to 5/4, with its bars, ties and drums' lengths to the new bar lines, tempos changed, with a beat asked at its own tempo and not at the BPM, grace notes before a bar of another tempo, a beat's answer left out at a tempo where it has no notes, a drum row's question counting bars through the changes, the `.gp` and the MIDI `to_midi` makes of it with the same time signatures and tempos, and every refusal. PR 4's property test also draws a change of meter and tempo from a bar after the first, given as the form gives them. Another draws loose drums or guitar notes, on any 96th of a quarter, some in flams and strums around a beat line, at a tempo from 40 to 240 BPM, and answers whatever is asked with a grid the page offers: it ends in a song with no beat asked twice, and the same answers at another tempo from 40 to 240 BPM end in one too, with new questions only and never an error. It also holds a beat that a note is played early into, answered, as asked once.
   - The form is `ToGp` in `Manual.tsx`, over `useManual.ts`, behind the tab's switch ([ADR 0204](../decisions/0204-the-guitar-pro-tab-switches-between-its-two-forms-and-each-keeps-what-it-holds.md), [ADR 0207](../decisions/0207-the-midi-form-is-a-row-for-each-file-and-a-changed-row-drops-its-answers-and-its-track-s-unclear-beats.md)).
   - `tests/web/flow.json`'s `to_gp` takes the check song as three rows: two drum rows of one track, through General MIDI and Addictive Drums 2, whose note 47 is asked about and left out, and a bass in 5str B Standard, with 7/8 from bar 153 and 160 BPM from bar 77. The `.gp` has the same SHA-256 natively and under Pyodide. A row of its 304 bars takes about 0.5 seconds natively, and the flow, two calls of three rows, 5.6 seconds under Pyodide in Node with the engine's loading.
   - The hook's tests run the form with a stand-in for the worker and a `fetch` that fails the test, so no request leaves the page, and a document that finds the tab's elements only once React has drawn them, so a focus moved before is missed, as in the browser. They hold what each change drops and how a change that can't be sent is marked.
   - On the whole site, the manual page's three tabs and the chat, a button that starts work shows it until the engine answers and starts nothing twice ([ADR 0209](../decisions/0209-a-button-shows-that-it-works-until-the-engine-answers.md)), and an error is scrolled to smoothly, at its first mark or else at the alert line ([ADR 0210](../decisions/0210-an-error-is-scrolled-to-smoothly-at-its-mark-or-at-the-alert-line.md)). `tests/web/manual.test.mjs`, `hook.test.mjs` and `drawn.test.mjs` hold both, with an engine held until the test lets it answer.
   - The check in the browser, and opening the result in Guitar Pro, PR 4's exit too, are done.

**Gate,** the owner's: a Guitar Pro song of the band's is converted, dragged into Ableton Live onto Odin III and their drum kit, and sounds right; a song of their own is converted to `.gp`, and a band member opens it and can read and edit every track without fixing it first. Passed: a band song sounds right in Ableton Live on Odin III and the drum kit, and a band member can open, read and edit a song converted to `.gp` without fixing it first.

## 9. Inputs only the owner can supply

1. Opening each written file in Guitar Pro. Done for PR 1 in 8.1.5: a blank project and the technique file, both made by this app, and a real song read and written back.
2. Saving the technique file again in Guitar Pro. Done in 8.1.5: that copy is tracked as `tests/guitarpro/techniques.gp` ([ADR 0178](../decisions/0178-the-blank-guitar-pro-project-is-this-app-s-own-data-and-the-technique-file-is-saved-by-guitar-pro.md)).
3. Section 4's listening tests. Done.
4. The technique file exported as MIDI by Guitar Pro. Done, local only.

Answered: a palm mute plays as 28, or 29 on an up stroke ([ADR 0179](../decisions/0179-a-guitar-pro-palm-mute-plays-odin-iii-s-semi-closed-mute.md)), and drums take one voice, not separate hands and feet ([ADR 0180](../decisions/0180-drums-written-to-guitar-pro-take-one-voice.md)).

**The technique file** is in 4/4, with each technique's name as a text on its bar's first beat. The guitar track has one bar for each of: 1 palm mute; 2 dead note; 3 pick stroke down, then up; 4 hammer-on; 5 pull-off; 6 tapping; 7 left-hand tapping; 8 legato slide; 9 shift slide; 10 slide out downwards; 11 slide out upwards; 12 slide in from below; 13 slide in from above; 14 pick scrape down; 15 pick scrape up; 16 bend; 17 bend and release; 18 pre-bend; 19 pre-bend and release; 20 tremolo bar dip; 21 tremolo bar dive; 22 slight vibrato; 23 wide vibrato; 24 slight tremolo bar vibrato; 25 wide tremolo bar vibrato; 26 natural harmonic; 27 artificial harmonic; 28 pinch harmonic; 29 tap harmonic; 30 semi harmonic; 31 feedback harmonic; 32 tremolo picking, one note at each speed; 33 trill; 34 grace note before the beat; 35 grace note on the beat; 36 brush down, then up; 37 arpeggio down, then up; 38 rasgueado; 39 slap; 40 pop; 41 let ring; 42 staccato; 43 ghost note, accent, heavy accent; 44 eight eighth notes from *ppp* to *fff*; 45 crescendo hairpin; 46 decrescendo hairpin; 47 wah open, then closed; 48 golpe, finger then thumb; 49 fade in, fade out, volume swell; 50 a dotted quarter, a triplet and a note tied into bar 51; 51 the end of that tie.

The drum track has: 1 ghost, accent and heavy accent on the snare; 2 a flam as a grace note; 3 rimshot and side stick; 4 closed, half-open and open hi-hat; 5 a choked crash; 6 tremolo on the snare.

## 10. Sources

- Odin III's Keyswitch List, from the plug-in's window, 2026-12-17. No published list of its note numbers was found.
- The technique file, saved again by Guitar Pro 8.1.5, 2026-12-17: the stored form of every technique in its bars. It kept all but the `WhammyBar` flag on the tremolo bar dip, which is beside the dip's `Whammy` in one real file and not in the others, so the app doesn't need it.
- Guitar Pro 8.1.5, 2026-12-17: the owner checked all six kinds of harmonic there and finds them right. No interval was measured.
- Guitar Pro's own MIDI export of the technique file, 2026-12-17, local only: the figures section 4 marks as measured.
- Two listening tests of Odin III, 2026-12-17, local only: generated MIDI files that the owner played through it, a question to a bar. What they settled is in section 4.
- Odin III's tuning menu, 2026-12-17: the names of its twelve tunings.
- Odin III's window, read on 2026-12-18: its string keys, F6 to C7 forcing strings 8 to 1, and the lowest note that sounds, A#1 (46) on every six-string, F1 (41) on every seven-string and C1 (36) on every eight-string, so no six-string tuning plays 40.
- Odin III's parameters in Ableton Live, read on 2026-12-18: its tuning is "Tuning Scale Choice", the twelve names in the menu's order, and no parameter gives a string's open note.
- Four Guitar Pro 7 files, local only: the structure, `blank.toml`'s revision numbers, track colours and channel strip's settings, and the stored form of palm mutes, dead notes, slides 1, 2, 4, 8 and 16, bends, natural harmonics, hammer-ons, tapping, vibrato, tremolo picking, grace notes, fades, accents, ghosts, let ring, slap, brush and the tremolo bar.
- alphaTab's [`GpifParser.ts`](https://github.com/CoderLine/alphaTab/blob/develop/packages/alphatab/src/importer/GpifParser.ts), [`GpifWriter.ts`](https://github.com/CoderLine/alphaTab/blob/develop/packages/alphatab/src/exporter/GpifWriter.ts) and [`Gp7Exporter.ts`](https://github.com/CoderLine/alphaTab/blob/develop/packages/alphatab/src/exporter/Gp7Exporter.ts), read 2026-12-17: the names of the rest, confirmed by the technique file but for the two section 4 names. Its `Note.ts` and `ModelUtils.ts`, read 2026-12-17: where a harmonic sounds. Its `MidiFileGenerator.ts` and `PlayerSettings.ts`, read 2026-12-17: the figures section 4 gives to alphaTab. Its `GpifSoundMapper.ts` and `PercussionMapper.ts`, read 2026-12-17: the list of 95 drum sounds in `blank.toml` was taken from this source code, and is kept as facts of the format.
- 18 clips exported by Ableton Live and one song's set, local only: the missing tempo, the timing and the keyswitches in use.
