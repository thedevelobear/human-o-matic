"""MIDI files as one Guitar Pro song: the inputs of section 3 of
`docs/plans/2026-12-17-guitar-pro.md`, the rules of its section 5, and a song taken from `.gp` to
Odin III's MIDI and back. Times are in quarter notes, and ticks are counted at 960 to a quarter."""

from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from gp_files import DRUM_KIT, GUITAR
from gp_files import bar as gp_bar
from gp_files import beat as gp_beat
from gp_files import drum as gp_drum
from gp_files import note as gp_note
from gp_files import song as gp_song
from gp_files import track as gp_track
from human_o_matic.guitarpro.from_midi import (
    MAX_ROWS,
    NO_OVERTONE,
    ONE_DRUM,
    ONE_STEP,
    POWER_CHORD,
    SHARED_STRING,
    Made,
    Row,
    Strings,
    from_midi,
)
from human_o_matic.guitarpro.gpif import (
    Bar,
    Beat,
    Curve,
    MasterBar,
    Note,
    Rhythm,
    Song,
    Staff,
    Tempo,
    Track,
    read_gp,
    write_gp,
)
from human_o_matic.guitarpro.guitars import bass, guitars
from human_o_matic.guitarpro.to_midi import (
    DRUMS_KIT,
    NO_ORIGIN,
    NOTE_VALUES,
    UNISON,
    Choice,
    Drums,
    to_midi,
)
from human_o_matic.maps.loader import find_kit
from human_o_matic.midi.io import MidiSong, parse_midi
from human_o_matic.normalize.answers import AnswerError
from human_o_matic.normalize.grid import Grid
from midi_files import build, off, on, signature
from midi_files import track as midi_track

ODIN = guitars()["odin-iii"]
GP_KIT = Drums(kit=find_kit(DRUMS_KIT))
E_STANDARD = ODIN.tunings["6str E Standard"]
KICK, SNARE, HAT = 36, 38, 42

type Played = tuple[int, float, float] | tuple[int, float, float, int]
"""A note's pitch, start and end, and its velocity, 89 when it isn't given."""


def midi(
    *notes: Played, time: tuple[int, int] | None = (4, 4), ppq: int = 960, channel: int = 0
) -> MidiSong:
    """A file of one track."""
    items: list[tuple[int, int, Any]] = []
    if time is not None:
        items.append((0, 0, signature(*time)))
    for pitch, start, end, *velocity in notes:
        items.append((round(start * ppq), 2, on(pitch, velocity[0] if velocity else 89, channel)))
        items.append((round(end * ppq), 1, off(pitch, channel)))
    items.sort(key=lambda item: item[:2])
    messages = midi_track(*((tick, message) for tick, _, message in items))
    return parse_midi(build(messages, midi_format=0, ppq=ppq))


def drums(*notes: Played, name: str = "Drums", **file: Any) -> Row:
    return Row(name=name, song=midi(*notes, channel=9, **file), played=GP_KIT)


def odin(*notes: Played, tuning: tuple[int, ...] = E_STANDARD, **file: Any) -> Row:
    return Row(name="Guitar", song=midi(*notes, **file), played=Strings(tuning=tuning, guitar=ODIN))


def made(*rows: Row, bpm: float = 120) -> Song:
    out = from_midi(rows, bpm)
    assert out.song is not None, (out.decisions, out.refused)
    return out.song


def through(sent: Song, choice: Choice, played: Drums | Strings | Literal["other"]) -> Made:
    """A song's first track sent to MIDI and brought back as a row of its own."""
    there = parse_midi(to_midi(sent, {0: choice}).files[0])
    row = Row(name=sent.tracks[0].name, song=there, played=played)
    return from_midi([row], sent.tempos[0].bpm)


def listed(out: Made) -> list[tuple[str, tuple[int, ...]]]:
    return [(change.what, change.bars) for change in out.changes]


def guitar_song(*beats: Beat, bpm: float = 200) -> Song:
    return gp_song(
        gp_track("Guitar", "electricGuitar", GUITAR, [gp_bar(*beats)], octave=-1), bpm=bpm
    )


def drum_song(*beats: Beat, bpm: float = 120) -> Song:
    return gp_song(
        gp_track("Drums", "drumKit", (0,) * 6, [gp_bar(*beats, clef="Neutral")]), bpm=bpm
    )


ON_ODIN = Strings(tuning=E_STANDARD, guitar=ODIN)


def voice(song: Song, number: int = 0) -> list[Beat]:
    return [beat for each in song.tracks[number].staves[0].bars for beat in each.voices[0] or ()]


def length(beat: Beat) -> Fraction:
    """How long a beat lasts, in quarters: a grace note takes no time of its own."""
    if beat.grace_notes is not None:
        return Fraction(0)
    rhythm = beat.rhythm
    size = NOTE_VALUES[rhythm.note_value] * (2 - Fraction(1, 2**rhythm.augmentation_dot))
    if rhythm.primary_tuplet is not None:
        size = size * rhythm.primary_tuplet[1] / rhythm.primary_tuplet[0]
    return size


type Written = tuple[int, Fraction, Fraction, tuple[int, ...]]
"""A beat's bar, its start from the bar line and length, and its notes' pitches."""


def written(song: Song, number: int = 0) -> list[Written]:
    """The beats of a track's one voice."""
    found: list[Written] = []
    for index, each in enumerate(song.tracks[number].staves[0].bars):
        assert each.voices[1:] == (None, None, None)
        at = Fraction(0)
        for beat in each.voices[0] or ():
            found.append((index, at, length(beat), tuple(note.midi for note in beat.notes)))
            at += length(beat)
    return found


def notes(song: Song, number: int = 0) -> list[Note]:
    return [
        note
        for each in song.tracks[number].staves[0].bars
        for beat in each.voices[0] or ()
        for note in beat.notes
    ]


# Section 3: what the form takes


def test_the_tempo_is_required_and_kept() -> None:
    row = drums((SNARE, 0, 1))
    assert made(row, bpm=97.5).tempos == (Tempo(bar=0, position=0, bpm=97.5),)
    for bpm in (0, 3.5, 1001):
        with pytest.raises(ValueError, match="BPM"):
            from_midi([row], bpm)


def test_a_song_takes_one_to_32_rows_each_with_a_name() -> None:
    row = drums((SNARE, 0, 1))
    assert len(made(*[row] * MAX_ROWS).tracks) == 1
    for rows in ([], [row] * (MAX_ROWS + 1), [drums((SNARE, 0, 1), name=" ")]):
        with pytest.raises(ValueError, match="row"):
            from_midi(rows, 120)


def test_files_must_agree_on_their_time_signatures() -> None:
    three = drums((KICK, 0, 1), name="Kick", time=(3, 4))
    unset = drums((SNARE, 3, 4), name="Snare", time=None)
    song = made(three, unset)
    assert [bar.time for bar in song.master_bars] == [(3, 4), (3, 4)]
    assert written(song, 1) == [(1, 0, Fraction(3), (SNARE,))]
    assert [bar.time for bar in made(unset).master_bars] == [(4, 4)]
    # The same changes in ticks of another resolution agree.
    assert made(three, drums((HAT, 0, 1), name="Hat", time=(3, 4), ppq=480))
    with pytest.raises(ValueError, match="rows 1 and 2 are in different time signatures"):
        from_midi([three, drums((HAT, 0, 1), name="Hat")], 120)


def test_rows_with_one_name_are_one_track() -> None:
    superior = find_kit("superior-drummer-3")
    snare = superior.write("snare.center").pitch
    rows = (
        drums((KICK, 0, 1)),
        Row(name="Bass", song=midi((40, 0, 4)), played=Strings(tuning=(28, 33, 38, 43))),
        Row(name="Drums", song=midi((snare, 0, 1)), played=Drums(kit=superior)),
    )
    song = made(*rows)
    assert [(track.name, track.instrument) for track in song.tracks] == [
        ("Drums", "drumKit"),
        ("Bass", "electricBass"),
    ]
    assert written(song)[0] == (0, 0, Fraction(4), (KICK, SNARE))


@pytest.mark.parametrize(
    "other",
    [
        Row(name="Guitar", song=midi((52, 0, 1)), played="other"),
        Row(name="Guitar", song=midi((52, 0, 1)), played=Strings(tuning=E_STANDARD)),
        odin((64, 0, 1), tuning=ODIN.tunings["6str Drop D"]),
    ],
)
def test_rows_of_one_track_are_played_by_one_instrument_in_one_tuning(other: Row) -> None:
    with pytest.raises(ValueError, match="different instruments or tunings"):
        from_midi([odin((64, 0, 1)), other], 120)


def test_each_type_of_row_is_its_family_of_the_blank_project() -> None:
    rows = (
        drums((SNARE, 0, 1)),
        odin((64, 0, 1)),
        Row(
            name="Bass",
            song=midi((40, 0, 1)),
            played=Strings(tuning=bass().tunings["4str E Standard"]),
        ),
        Row(name="Keys", song=midi((30, 0, 1), (72, 0, 1)), played="other"),
    )
    song, _ = read_gp(write_gp(made(*rows)))
    assert [(t.instrument, t.octave, t.staves[0].bars[0].clef) for t in song.tracks] == [
        ("drumKit", 0, "Neutral"),
        ("electricGuitar", -1, "G2"),
        ("electricBass", -1, "F4"),
        ("acousticPiano", 0, "G2"),
    ]
    # Anything else is written on a six-string lowered an octave at a time to its lowest note.
    assert song.tracks[3].staves[0].tuning == tuple(pitch - 12 for pitch in GUITAR)
    assert [(n.midi, n.string, n.fret) for n in notes(song, 3)] == [(30, 0, 2), (72, 5, 20)]


def test_the_song_ends_at_the_last_file_s_end() -> None:
    late = Row(name="Late", song=midi((64, 0, 1), (64, 8, 9)), played="other")
    song = made(drums((SNARE, 0, 1)), late)
    assert len(song.master_bars) == 3
    assert [bar.voices for bar in song.tracks[0].staves[0].bars[1:]] == [(None,) * 4] * 2


# Section 5: notation from MIDI


def test_onsets_snap_to_the_grid() -> None:
    # 5 ms off at 120 BPM is a hundredth of a quarter note.
    hits = [(HAT, step / 4 + (-1) ** step * 0.01, step / 4 + 0.2) for step in range(16)]
    assert [beat[:2] for beat in written(made(drums(*hits)))] == [
        (0, Fraction(step, 4)) for step in range(16)
    ]


def test_unclear_beats_are_asked_and_the_answer_places_them() -> None:
    row = drums((SNARE, 0, 0.1), (SNARE, 0.3, 0.4))
    out = from_midi([row], 120)
    assert out.song is None
    assert [request.kind for request in out.decisions[0]] == ["ambiguous_bars"]
    answers: list[tuple[Grid, Fraction]] = [
        ("16th", Fraction(1, 4)),
        ("8th_triplet", Fraction(1, 3)),
    ]
    for grid, at in answers:
        answered = Row(name="Drums", song=row.song, played=GP_KIT, grids={(0, 0): grid})
        assert [beat[1] for beat in written(made(answered)) if beat[3]] == [0, at]
    with pytest.raises(AnswerError):
        from_midi([Row(name="Drums", song=row.song, played=GP_KIT, grids={(0, 3): "16th"})], 120)


def test_a_drum_lasts_until_the_next_hit_or_the_bar_line_as_one_value_then_rests() -> None:
    song = made(drums((KICK, 0, 0.1), (SNARE, 1.25, 1.3), (KICK, 7, 7.1)))
    assert written(song) == [
        (0, 0, Fraction(1), (KICK,)),
        (0, 1, Fraction(1, 4), ()),
        (0, Fraction(5, 4), Fraction(2), (SNARE,)),
        (0, Fraction(13, 4), Fraction(3, 4), ()),
        (1, 0, Fraction(3), ()),
        (1, 3, Fraction(1), (KICK,)),
    ]
    assert not any(note.tie_origin or note.tie_destination for note in notes(song))
    assert written(made(drums((SNARE, 0, 0.1))))[0] == (0, 0, Fraction(4), (SNARE,))


def test_other_lengths_snap_close_up_to_the_next_note_and_tie_over_bar_lines() -> None:
    row = odin((64, 0, 0.55), (66, 1, 1.94), (67, 2, 2.2), (69, 3, 5), (71, 5, 9))
    song = made(row)
    assert written(song) == [
        (0, 0, Fraction(1, 2), (52,)),
        (0, Fraction(1, 2), Fraction(1, 2), ()),
        (0, 1, Fraction(1), (54,)),
        (0, 2, Fraction(1, 4), (55,)),
        (0, Fraction(9, 4), Fraction(3, 4), ()),
        (0, 3, Fraction(1), (57,)),
        (1, 0, Fraction(1), (57,)),
        (1, 1, Fraction(3), (59,)),
        (2, 0, Fraction(1), (59,)),
        (2, 1, Fraction(3), ()),
    ]
    ties = [(n.tie_origin, n.tie_destination) for n in notes(song)]
    assert ties == [(False, False)] * 3 + [(True, False), (False, True)] * 2


def test_a_note_is_closed_up_from_where_it_ends_before_its_end_snaps() -> None:
    """It ends a 32nd before the next triplet, which is nearer a 16th triplet than the next."""
    song = made(odin((64, 0, 200 / 960), (66, 1 / 3, 2 / 3), (67, 2 / 3, 1)))
    assert [beat[2] for beat in written(song)][:3] == [Fraction(1, 3)] * 3


def test_a_track_is_one_voice_and_a_note_held_past_the_next_rings() -> None:
    song = made(odin((64, 0, 3), (69, 1, 2), (71, 2, 2.2)))
    assert written(song)[:3] == [
        (0, 0, Fraction(1), (52,)),
        (0, 1, Fraction(1), (57,)),
        (0, 2, Fraction(1, 4), (59,)),
    ]
    assert [note.let_ring for note in notes(song)] == [True, False, False]


def test_a_string_key_decides_the_string() -> None:
    keyed = made(odin((62, 0, 1), (103, 0, 1), (62, 1, 2)))
    assert [(n.string, n.fret) for n in notes(keyed)] == [(0, 10), (2, 0)]


def test_a_string_that_cannot_reach_the_note_leaves_the_choice_to_the_hand() -> None:
    assert [(n.string, n.fret) for n in notes(made(odin((62, 0, 1), (108, 0, 1))))] == [(2, 0)]


def test_the_hand_moves_least() -> None:
    # After the 12th fret, D is played there, not on the open string.
    song = made(odin((88, 0, 1), (74, 1, 2)))
    assert [(n.string, n.fret) for n in notes(song)] == [(5, 12), (2, 12)]


def test_a_chord_s_notes_are_on_strings_of_their_own_within_four_frets() -> None:
    chord = [(pitch + 12, 0, 1) for pitch in (43, 47, 50, 55, 59, 67)]
    assert [(n.string, n.fret) for n in notes(made(odin(*chord)))] == [
        (0, 3),
        (1, 2),
        (2, 0),
        (3, 0),
        (4, 0),
        (5, 3),
    ]
    stretched = [(pitch + 12, 0, 1) for pitch in (45, 52, 57)]
    frets = [n.fret or 0 for n in notes(made(odin(*stretched)))]
    assert max(frets) - min(frets) <= 3


def test_a_note_no_string_reaches_is_refused_by_bar() -> None:
    low = Row(
        name="Bass", song=midi((40, 0, 1), (20, 5, 6)), played=Strings(tuning=(28, 33, 38, 43))
    )
    out = from_midi([drums((SNARE, 0, 1)), low], 120)
    assert out.song is None
    assert out.refused == {1: "a note in bar 2 is out of reach of every string of Bass"}


def test_a_kit_s_third_crash_is_its_second_and_listed() -> None:
    superior = find_kit("superior-drummer-3")
    crash = superior.write("crash.3.hit").pitch
    out = from_midi([Row(name="Drums", song=midi((crash, 0, 1)), played=Drums(kit=superior))], 120)
    assert out.song is not None
    assert [note.midi for note in notes(out.song)] == [
        find_kit(DRUMS_KIT).write("crash.2.hit").pitch
    ]
    assert [(change.what, change.track, change.bars) for change in out.changes] == [
        ("crash.3.hit is written as crash.2.hit", 0, (0,))
    ]


def test_a_drum_struck_twice_at_once_is_one_note_the_louder_and_listed() -> None:
    out = from_midi([drums((SNARE, 0, 1, 60)), drums((SNARE, 0, 1, 100))], 120)
    assert out.song is not None
    assert len(notes(out.song)) == 1
    assert [(change.what, change.track) for change in out.changes] == [(ONE_DRUM, 1)]


def test_every_drum_of_the_guitar_pro_map_is_in_guitar_pro_s_kit() -> None:
    for articulation in find_kit(DRUMS_KIT).articulations:
        assert all(binding.note in DRUM_KIT for binding in articulation.bindings)


def test_a_flam_is_a_grace_note_before_its_hit() -> None:
    song = made(drums((SNARE, 1 - 0.05, 1), (SNARE, 1, 1.1)))
    beats = song.tracks[0].staves[0].bars[0].voices[0] or ()
    assert [(beat.grace_notes, length(beat)) for beat in beats if beat.notes] == [
        ("BeforeBeat", 0),
        (None, 3),
    ]


def test_a_soft_drum_is_a_ghost_and_a_loud_one_accented() -> None:
    song = made(drums((SNARE, 0, 1, 89), (SNARE, 1, 2, 51), (SNARE, 2, 3, 102), (SNARE, 3, 4, 114)))
    beats = [beat for each in song.tracks[0].staves[0].bars for beat in each.voices[0] or ()]
    assert {beat.dynamic for beat in beats} == {"F"}
    marks = [(n.anti_accent, n.accent) for n in notes(song)]
    assert marks == [(None, 0), ("Normal", 0), (None, 8), (None, 4)]


def test_one_pitch_twice_at_once_is_one_note_and_listed() -> None:
    out = from_midi([odin((64, 0, 1, 60)), odin((64, 0, 1, 100))], 120)
    assert out.song is not None
    assert [n.midi for n in notes(out.song)] == [52]
    assert [change.what for change in out.changes] == [UNISON]


# Grace notes, and notes closer than a 32nd


def test_a_run_of_grace_notes_is_a_grace_beat_for_each() -> None:
    graces = [gp_beat("Eighth", gp_note(1, fret), grace_notes="BeforeBeat") for fret in (7, 9)]
    sent = guitar_song(gp_beat("Half"), *graces, gp_beat("Half", gp_note(1, 10)))
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    assert [(b.grace_notes, [n.midi for n in b.notes]) for b in voice(out.song) if b.notes] == [
        ("BeforeBeat", [52]),
        ("BeforeBeat", [54]),
        (None, [55]),
    ]
    drag = [gp_beat("Eighth", gp_drum(SNARE), grace_notes="BeforeBeat")] * 2
    out = through(
        drum_song(gp_beat("Half"), *drag, gp_beat("Half", gp_drum(SNARE))), GP_KIT, GP_KIT
    )
    assert out.song is not None
    assert [b.grace_notes for b in voice(out.song) if b.notes] == ["BeforeBeat"] * 2 + [None]
    assert out.changes == ()


def test_flams_struck_together_are_one_grace_chord() -> None:
    both = gp_drum(SNARE), gp_drum(43)
    flams = gp_beat("Eighth", *both, grace_notes="BeforeBeat")
    out = through(drum_song(gp_beat("Half"), flams, gp_beat("Half", *both)), GP_KIT, GP_KIT)
    assert out.song is not None
    assert [(b.grace_notes, [n.midi for n in b.notes]) for b in voice(out.song) if b.notes] == [
        ("BeforeBeat", [SNARE, 43]),
        (None, [SNARE, 43]),
    ]


def test_a_grace_note_keeps_its_own_loudness() -> None:
    """A drum's grace under 60% of its main hit is a ghost, and a note's has its own dynamic."""
    flam = voice(made(drums((SNARE, 1 - 0.05, 1, 40), (SNARE, 1, 1.1, 114))))
    assert [(b.grace_notes, n.anti_accent, n.accent) for b in flam for n in b.notes] == [
        ("BeforeBeat", "Normal", 0),
        (None, None, 4),
    ]
    graces = [gp_beat("Eighth", gp_note(1, 7), grace_notes="BeforeBeat", dynamic="PP")] * 2
    sent = guitar_song(gp_beat("Half"), *graces, gp_beat("Half", gp_note(1, 10), dynamic="FF"))
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    assert played(out.song) == played(sent)


def test_a_grace_note_a_32nd_before_its_beat_is_a_32nd_note() -> None:
    """One alone is played a 32nd before its beat, a step of the grid at any tempo."""
    for bpm in (90, 200):
        sent = guitar_song(
            gp_beat("Half"),
            gp_beat("Eighth", gp_note(1, 7), grace_notes="BeforeBeat"),
            gp_beat("Half", gp_note(1, 10)),
            bpm=bpm,
        )
        out = through(sent, ODIN, ON_ODIN)
        assert out.song is not None
        assert [beat[1:] for beat in written(out.song) if beat[3]] == [
            (Fraction(15, 8), Fraction(1, 8), (52,)),
            (Fraction(2), Fraction(2), (55,)),
        ]


def test_a_slur_goes_through_grace_notes_and_one_with_no_origin_is_listed() -> None:
    origin = gp_beat("Half", gp_note(1, 5, hopo_origin=True))
    graces = [gp_beat("Eighth", gp_note(2, fret), grace_notes="BeforeBeat") for fret in (4, 2)]
    destination = gp_beat("Half", gp_note(1, 7, hopo_destination=True))
    sent = guitar_song(origin, *graces, destination)
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    hammered = [(n.hopo_origin, n.hopo_destination) for n in notes(out.song)]
    assert hammered == [(True, False), (False, False), (False, False), (False, True)]
    assert played(out.song) == played(sent)
    into = [
        gp_beat("Eighth", gp_note(1, 4), grace_notes="BeforeBeat"),
        gp_beat("Eighth", gp_note(1, 5, hopo_origin=True), grace_notes="BeforeBeat"),
    ]
    sent = guitar_song(gp_beat("Half", gp_note(1, 2)), *into, destination)
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    assert [(b.grace_notes, b.notes[0].hopo_origin) for b in voice(out.song) if b.notes] == [
        (None, False),
        ("BeforeBeat", False),
        ("BeforeBeat", True),
        (None, False),
    ]
    # Alone, the grace is a 32nd note on another string between the slur's two notes.
    sent = guitar_song(origin, graces[0], destination)
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    assert not any(n.hopo_origin or n.hopo_destination for n in notes(out.song))
    assert listed(out) == [(NO_ORIGIN, (0,))]


def test_notes_closer_than_a_32nd_snap_to_32nds_and_those_that_meet_are_listed() -> None:
    """Sixteen 64ths at 200 BPM are eight 32nds: on one drum, one hit each, and on a guitar,
    chords."""
    snare = [(SNARE, step / 16, (step + 1) / 16) for step in range(16)]
    out = from_midi([drums(*snare)], 200)
    assert out.song is not None
    assert [beat[1:] for beat in written(out.song) if beat[3]][:8] == [
        (Fraction(step, 8), Fraction(1, 8), (SNARE,)) for step in range(7)
    ] + [(Fraction(7, 8), Fraction(3), (SNARE,))]
    assert sorted(listed(out)) == [(ONE_DRUM, (0,)), (ONE_STEP, (0,))]
    run = [(64 + step % 3, step / 16, (step + 1) / 16) for step in range(16)]
    out = from_midi([odin(*run)], 200)
    assert out.song is not None
    chords = [beat[3] for beat in written(out.song) if beat[3]]
    assert chords == [
        (52, 53),
        (52, 54),
        (53, 54),
        (52, 53),
        (52, 54),
        (53, 54),
        (52, 53),
        (52, 54),
    ]
    assert listed(out) == [(ONE_STEP, (0,))]


# Strings and frets


def test_notes_share_a_string_only_where_they_must_and_it_is_listed() -> None:
    """On a four-string bass, three notes under the second string's are on the lowest, and the
    fourth has a string of its own. Seven notes on six strings share one."""
    low = Strings(tuning=bass().tunings["4str E Standard"])
    out = from_midi(
        [Row(name="Bass", song=midi((28, 0, 1), (29, 0, 1), (30, 0, 1), (50, 0, 1)), played=low)],
        120,
    )
    assert out.song is not None
    assert [(n.string, n.fret) for n in notes(out.song)] == [(0, 0), (0, 1), (0, 2), (3, 7)]
    assert listed(out) == [(SHARED_STRING, (0,))]
    chord = [(pitch, 0, 1) for pitch in (48, 52, 55, 60, 64, 67, 72)]
    out = from_midi([Row(name="Keys", song=midi(*chord), played="other")], 120)
    assert out.song is not None
    strings = [n.string for n in notes(out.song)]
    assert len(strings) - len(set(strings)) == 1
    assert listed(out) == [(SHARED_STRING, (0,))]


@pytest.mark.parametrize(
    ("place", "fret"), [(2.4, 2), (3.2, 3), (4, 4), (5, 5), (5.8, 6), (7, 7), (12, 12)]
)
def test_a_natural_harmonic_comes_back_at_the_place_guitar_pro_writes(
    place: float, fret: int
) -> None:
    harmonic = gp_note(2, fret, harmonic=True, harmonic_type="Natural", harmonic_fret=place)
    out = through(guitar_song(gp_beat("Whole", harmonic)), ODIN, ON_ODIN)
    assert out.song is not None
    (note,) = notes(out.song)
    assert (note.string, note.fret, note.harmonic_fret, note.midi) == (2, fret, place, 50 + fret)


def test_a_natural_harmonic_no_string_has_is_the_note_it_sounds_and_listed() -> None:
    """Odin III's 61 with the key of a natural harmonic sounds an octave up, at Guitar Pro's 61,
    which is no overtone of an open string in E standard."""
    out = from_midi([odin((61, 0, 1), (21, 0, 1))], 120)
    assert out.song is not None
    (note,) = notes(out.song)
    assert (note.midi, note.harmonic) == (61, False)
    assert listed(out) == [(NO_OVERTONE, (0,))]


def test_a_chord_s_string_keys_go_with_its_notes_nearest_the_hand() -> None:
    """D on the lowest string and A open on the next are keyed alike, crossed or not."""
    chord = (62, 1, 2), (57, 1, 2), (103, 1, 2), (104, 1, 2)
    alone = made(odin(*chord))
    assert [(n.midi, n.string, n.fret) for n in notes(alone)] == [(45, 0, 5), (50, 1, 5)]
    after = made(odin((62, 0, 0.5), (103, 0, 0.5), *chord))
    assert [(n.midi, n.string, n.fret) for n in notes(after)][1:] == [(45, 1, 0), (50, 0, 10)]


# What Odin III plays and comes back as the notes played


def test_a_strummed_chord_is_a_brush() -> None:
    down = made(odin((52, 0, 1), (57, 0.04, 1), (62, 0.08, 1)))
    up = made(odin((62, 0, 1), (57, 0.04, 1), (52, 0.08, 1)))
    for song, way in ((down, "Down"), (up, "Up")):
        (beat,) = [b for b in voice(song) if b.notes]
        assert (beat.brush, [n.midi for n in beat.notes]) == (way, [40, 45, 50])


def test_a_trill_staccato_and_hairpin_come_back_as_what_is_played() -> None:
    sent = guitar_song(
        gp_beat("Quarter", gp_note(2, 5, trill=57), dynamic="P", hairpin="Crescendo"),
        gp_beat("Quarter", gp_note(2, 5, accent=1), dynamic="P", hairpin="Crescendo"),
        gp_beat("Half", gp_note(2, 7), dynamic="FF"),
        bpm=120,
    )
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    assert [beat[2:] for beat in written(out.song)] == [
        *[(Fraction(1, 8), (pitch,)) for pitch in (55, 57) * 4],
        (Fraction(1, 2), (55,)),
        (Fraction(1, 2), ()),
        (Fraction(2), (57,)),
    ]
    assert played(out.song) == played(sent)


# Drum rows and plain rows


def test_a_drum_row_asks_what_its_kit_cannot_place_and_takes_the_answers() -> None:
    gm = find_kit("gm")
    song = midi((SNARE, 0, 1), (20, 1, 2), channel=9)
    out = from_midi([Row(name="Drums", song=song, played=Drums(kit=gm))], 120)
    assert out.song is None
    assert [request.kind for request in out.decisions[0]] == ["unmapped_notes"]
    answered = Drums(kit=gm, unmapped={20: "drop"})
    out = from_midi([Row(name="Drums", song=song, played=answered)], 120)
    assert out.song is not None
    assert [n.midi for n in notes(out.song)] == [SNARE]
    assert listed(out) == [("Drum sound 20 is left out", (0,))]


@pytest.mark.parametrize("instrument", ["electricBass", "acousticPiano"])
def test_the_wheel_bends_and_vibrates_on_bass_and_other_rows(instrument: str) -> None:
    tuning = bass().tunings["4str E Standard"] if instrument == "electricBass" else GUITAR
    bend = Curve(origin_value=0, origin_offset=0, destination_value=100, destination_offset=50)
    bars = [
        gp_bar(
            gp_beat("Half", gp_note(1, 3, tuning, bended=True, bend=bend)),
            gp_beat("Half", gp_note(1, 5, tuning, vibrato="Wide")),
        )
    ]
    sent = gp_song(gp_track("Part", instrument, tuning, bars, octave=-1))
    played_as: Strings | Literal["other"] = (
        Strings(tuning=tuning) if instrument == "electricBass" else "other"
    )
    out = through(sent, "plain", played_as)
    assert out.song is not None
    bent, shaken = notes(out.song)
    assert (bent.bend, shaken.vibrato) == (bend, "Wide")


TECHNIQUES = read_gp((Path(__file__).parent / "guitarpro" / "techniques.gp").read_bytes())[0]
NOTE_FIELDS = (
    *("palm_muted", "muted", "hopo_origin", "hopo_destination", "tapped", "left_hand_tapped"),
    *("slide", "harmonic_type", "harmonic_fret", "bended", "vibrato", "let_ring", "trill"),
    *("accent", "anti_accent"),
)
BEAT_FIELDS = (
    *("pick_stroke", "slapped", "popped", "tremolo", "brush", "arpeggio", "rasgueado"),
    *("grace_notes", "vibrato_w_trem_bar", "hairpin", "wah", "golpe", "fadding"),
)
NEAREST: dict[int, set[tuple[str, object]]] = {
    6: set(),
    7: set(),
    10: {("bended", True)},
    11: {("bended", True)},
    15: {("slide", 64)},
    20: {("bended", True)},
    21: {("bended", True)},
    24: {("vibrato", "Wide")},
    25: {("vibrato", "Wide")},
    **{bar: {("harmonic_type", "Pinch"), ("harmonic_fret", 12.0)} for bar in (27, 29, 30, 31)},
    32: {("tremolo", "1/8")},
    33: {("hopo_origin", True), ("hopo_destination", True)},
    34: set(),
    35: set(),
    37: {("brush", "Down"), ("brush", "Up")},
    38: {("brush", "Down")},
    42: set(),
    44: {("anti_accent", "Normal"), ("accent", 8), ("accent", 4)},
    45: {("accent", 8)},
    46: {("anti_accent", "Normal")},
    47: set(),
    48: set(),
    49: set(),
}
"""By bar, from 1, what the technique file's guitar comes back with from Odin III where it isn't
what was sent: section 4's nearest, or what is played. Tapping with no note before it is picked,
the tremolo bar is the wheel, a trill is slurred 32nds, a lone grace note is a 32nd, a staccato
note is its length played, and dynamics and hairpins are their velocities."""


def techniques(each: Bar) -> set[tuple[str, object]]:
    found: set[tuple[str, object]] = set()
    for beat in each.voices[0] or ():
        found |= {(name, getattr(beat, name)) for name in BEAT_FIELDS if getattr(beat, name)}
        for note in beat.notes:
            found |= {(name, getattr(note, name)) for name in NOTE_FIELDS if getattr(note, name)}
    return found


def test_the_technique_file_comes_back_from_odin_iii_with_each_technique_or_its_nearest() -> None:
    guitar = TECHNIQUES.model_copy(update={"tracks": TECHNIQUES.tracks[:1]})
    tuning = guitar.tracks[0].staves[0].tuning
    out = through(guitar, ODIN, Strings(tuning=tuning, guitar=ODIN))
    assert out.song is not None
    sent, back = guitar.tracks[0].staves[0].bars, out.song.tracks[0].staves[0].bars
    assert len(back) == len(sent) == 51
    for number, (there, again) in enumerate(zip(sent, back, strict=True), start=1):
        assert techniques(again) == NEAREST.get(number, techniques(there)), number


# Odin III's keys


@pytest.mark.parametrize(
    ("velocity", "technique"),
    [
        (14, (False, True, None)),
        (15, (True, False, None)),
        (34, (True, False, None)),
        (35, (False, False, None)),
        (126, (False, False, None)),
        (127, (False, False, "Pinch")),
    ],
)
def test_odin_iii_s_velocity_bands_are_read(
    velocity: int, technique: tuple[bool, bool, str | None]
) -> None:
    (note,) = notes(made(odin((64, 0, 1, velocity))))
    assert (note.palm_muted, note.muted, note.harmonic_type) == technique


def test_a_power_chord_is_its_note_and_the_fifth_and_listed() -> None:
    out = from_midi([odin((52, 0, 1), (8, 0, 1))], 120)
    assert out.song is not None
    assert [n.midi for n in notes(out.song)] == [40, 47]
    assert [change.what for change in out.changes] == [POWER_CHORD]


def test_a_natural_harmonic_is_placed_where_a_string_has_it() -> None:
    (note,) = notes(made(odin((62, 0, 1), (21, 0, 1))))
    assert (note.midi, note.string, note.fret, note.harmonic_type, note.harmonic_fret) == (
        62,
        2,
        12,
        "Natural",
        12.0,
    )
    (fifth,) = notes(made(odin((69, 0, 1), (21, 0, 1))))
    assert (fifth.string, fifth.fret, fifth.harmonic_fret) == (2, 7, 7.0)


def test_keys_16_and_17_bend_a_whole_tone() -> None:
    fast, slow = notes(made(odin((64, 0, 1), (16, 0, 1), (64, 1, 2), (17, 1, 2))))
    assert fast.bend == Curve(
        origin_value=0, origin_offset=0, destination_value=100, destination_offset=25
    )
    assert slow.bend is not None
    assert slow.bend.destination_offset == 100


# Data


def test_odin_iii_offers_its_twelve_tunings_with_the_strings_their_names_give() -> None:
    assert list(ODIN.tunings) == [
        f"{strings}str {name}"
        for strings, names in (
            (8, ("F# Standard", "Double Drop E", "Double Drop D", "Double Drop C")),
            (7, ("B Standard", "Drop A", "Drop G", "Drop F")),
            (6, ("E Standard", "Drop D", "Drop C", "Drop B")),
        )
        for name in names
    ]
    for name, tuning in ODIN.tunings.items():
        assert len(tuning) == int(name[0])
        assert list(tuning) == sorted(tuning)
    assert ODIN.tunings["6str E Standard"] == GUITAR
    assert ODIN.tunings["8str Double Drop C"][0] == 24
    assert ODIN.tunings["7str Drop F"][0] == 29


def test_the_bass_has_its_four_tunings() -> None:
    assert bass().tunings == {
        "4str E Standard": (28, 33, 38, 43),
        "4str Drop D": (26, 33, 38, 43),
        "5str B Standard": (23, 28, 33, 38, 43),
        "5str Drop A": (21, 28, 33, 38, 43),
    }


def test_every_key_of_odin_iii_is_read_back() -> None:
    assert set(ODIN.read) == set(range(ODIN.lowest))


# A song taken from `.gp` to Odin III and back


SIXTEENTHS: dict[int, tuple[str, int]] = {
    16: ("Whole", 0),
    8: ("Half", 0),
    6: ("Quarter", 1),
    4: ("Quarter", 0),
    3: ("Eighth", 1),
    2: ("Eighth", 0),
    1: ("16th", 0),
}
"""Each value drawn, by its 16ths. A beat of three triplet eighths is drawn as well."""
TRIPLET = Rhythm(note_value="Eighth", primary_tuplet=(3, 2))
DYNAMIC_NAMES = ("PPP", "PP", "P", "MP", "MF", "F", "FF", "FFF")
MARKS: list[dict[str, Any]] = [{}, {"anti_accent": "Normal"}, {"accent": 8}, {"accent": 4}]

type Technique = tuple[dict[str, Any], dict[str, Any]]
"""What a note and its beat are written with."""
PINCH = {"harmonic": True, "harmonic_type": "Pinch", "harmonic_fret": 12.0}
ANY: list[tuple[Technique, Technique]] = [
    (sent, sent)
    for sent in (
        ({}, {}),
        ({"palm_muted": True}, {}),
        ({"palm_muted": True}, {"pick_stroke": "Up"}),
        ({"muted": True}, {}),
        ({"muted": True}, {"pick_stroke": "Down"}),
        ({"muted": True}, {"pick_stroke": "Up"}),
        ({}, {"pick_stroke": "Down"}),
        ({}, {"pick_stroke": "Up"}),
        ({}, {"slapped": True}),
        ({}, {"popped": True}),
        ({"slide": 64}, {}),
        (PINCH, {}),
    )
] + [
    (({"palm_muted": True}, {"pick_stroke": "Down"}), ({"palm_muted": True}, {})),
    (({"slide": 128}, {}), ({"slide": 64}, {})),
    *(
        (({"harmonic": True, "harmonic_type": kind, "harmonic_fret": 12.0}, {}), (PINCH, {}))
        for kind in ("Artificial", "Tap", "Semi", "Feedback")
    ),
]
"""What any beat can be written with, and what comes back: itself, or its nearest in section 4."""
SLURS: list[tuple[dict[str, Any], dict[str, Any]]] = [
    ({"hopo_origin": True}, {"hopo_destination": True}),
    ({"slide": 2}, {}),
    ({"slide": 1}, {}),
]
BEND = Curve(origin_value=0, origin_offset=0, destination_value=100, destination_offset=50)


def _alone(size: int, fret: int, after_rest: bool) -> list[tuple[Technique, Technique]]:
    """What a note on its own can be written with, by how long it is: a slide out has its key up
    to a quarter note, and the wheel needs time for a bend or a vibrato."""
    found = list(ANY)
    if fret == 12:
        natural = {"harmonic": True, "harmonic_type": "Natural", "harmonic_fret": 12.0}
        found.append(((natural, {}), (natural, {})))
    if 0 < size <= 4:
        found += [(({"slide": out}, {}), ({"slide": out}, {})) for out in (4, 8)]
    if size >= 4:
        found += [
            (each, each)
            for each in (
                ({}, {"tremolo": "1/8"}),
                ({"vibrato": "Slight"}, {}),
                ({"vibrato": "Wide"}, {}),
                ({"bended": True, "bend": BEND}, {}),
            )
        ]
    if after_rest:
        found += [(({"slide": into}, {}), ({"slide": into}, {})) for into in (16, 32)]
    return found


@st.composite
def odin_songs(draw: st.DrawFn) -> tuple[Song, Song]:
    """A song of one track that Odin III plays, in one of its tunings, with notes on the 16th or
    the triplet grid and chords on strings in any order, and the song it comes back as."""
    tuning = draw(st.sampled_from(sorted(ODIN.tunings.values())))
    reach = [(s, f) for s in range(len(tuning)) for f in range(25) if 24 <= tuning[s] + f <= 88]
    sent: list[list[Beat]] = []
    back: list[list[Beat]] = []
    slur: tuple[int, int, dict[str, Any]] | None = None
    """The string and fret of a note slurred or slid into the next, and what the next takes."""
    rest = True

    def beat(size: int, chord: Sequence[tuple[int, int]], technique: Technique) -> Beat:
        rhythm = (
            TRIPLET
            if size == 0
            else Rhythm(note_value=SIXTEENTHS[size][0], augmentation_dot=SIXTEENTHS[size][1])  # type: ignore[arg-type]
        )
        on, fields = technique
        played = tuple(
            Note(midi=tuning[s] + f, string=s, fret=f).model_copy(update=on) for s, f in chord
        )
        return Beat(rhythm=rhythm, notes=played).model_copy(update=fields)

    for _ in range(draw(st.integers(1, 3))):
        sent.append([])
        back.append([])
        left = 16
        while left:
            if left % 4 == 0 and draw(st.integers(0, 4)) == 0:
                sizes = [0, 0, 0]
                left -= 4
            else:
                sizes = [draw(st.sampled_from([s for s in SIXTEENTHS if s <= left]))]
                left -= sizes[0]
            for size in sizes:
                kind = draw(st.sampled_from(("rest", "chord", "chord", "alone", "slur")))
                if slur is not None:
                    string, fret, then = slur
                    frets = [f for s, f in reach if s == string and f != fret]
                    chord, techniques, slur = (
                        [(string, draw(st.sampled_from(frets)))],
                        ((then, {}),) * 2,
                        None,
                    )
                elif kind == "rest":
                    chord, techniques = [], (({}, {}),) * 2
                elif kind == "slur":
                    chord = [draw(st.sampled_from(reach))]
                    first, then = draw(st.sampled_from(SLURS))
                    techniques, slur = ((first, {}),) * 2, (*chord[0], then)
                elif kind == "alone":
                    chord = [draw(st.sampled_from(reach))]
                    techniques = draw(st.sampled_from(_alone(size, chord[0][1], rest)))
                else:
                    count = draw(st.integers(1, 3))
                    strings = draw(
                        st.lists(
                            st.sampled_from(range(len(tuning))),
                            min_size=count,
                            max_size=count,
                            unique=True,
                        )
                    )
                    chord = [
                        (s, draw(st.sampled_from([f for t, f in reach if t == s])))
                        for s in sorted(strings)
                    ]
                    pitches = [tuning[s] + f for s, f in chord]
                    # Two strings on one pitch are one note (UNISON).
                    assume(len(set(pitches)) == len(pitches))
                    techniques = draw(st.sampled_from(ANY))
                dynamic = {"dynamic": draw(st.sampled_from(DYNAMIC_NAMES))}
                marks = [draw(st.sampled_from(MARKS)) for _ in chord]
                for beats, (note_on, fields) in zip((sent, back), techniques, strict=True):
                    made = beat(size, chord, (note_on, fields | dynamic))
                    notes = tuple(
                        n.model_copy(update=m) for n, m in zip(made.notes, marks, strict=True)
                    )
                    beats[-1].append(made.model_copy(update={"notes": notes}))
                rest = not chord
    assume(slur is None)

    def song(bars: list[list[Beat]]) -> Song:
        staff = Staff(
            tuning=tuning, bars=tuple(Bar(voices=(tuple(b), None, None, None)) for b in bars)
        )
        return Song(
            tracks=(Track(name="Guitar", instrument="electricGuitar", octave=-1, staves=(staff,)),),
            master_bars=tuple(MasterBar(time=(4, 4)) for _ in bars),
            tempos=(Tempo(bar=0, position=0, bpm=bpm),),
        )

    bpm = draw(st.integers(60, 200))
    return song(sent), song(back)


NOTE_TECHNIQUES = (
    "palm_muted",
    "muted",
    "hopo_origin",
    "hopo_destination",
    "slide",
    "harmonic",
    "harmonic_type",
    "harmonic_fret",
    "vibrato",
    "let_ring",
    "bended",
)
BEAT_TECHNIQUES = ("pick_stroke", "slapped", "popped", "tremolo")

type Sound = tuple[int, int, int, int, int, dict[str, Any]]
"""A note as it sounds, over its ties: start and end in ticks, pitch, string, fret, and
techniques, a bend by where it starts and ends in semitones. Every bar is in 4/4."""


def sounds(song: Song) -> list[Sound]:
    found: list[list[Any]] = []
    held: dict[int, int] = {}
    for index, each in enumerate(song.tracks[0].staves[0].bars):
        at = index * 3840
        for beat in each.voices[0] or ():
            ticks = round(length(beat) * 960)
            for n in beat.notes:
                if n.tie_destination:
                    found[held[n.string or 0]][1] = at + ticks
                    continue
                techniques = {
                    name: getattr(n, name) for name in NOTE_TECHNIQUES if getattr(n, name)
                } | {name: getattr(beat, name) for name in BEAT_TECHNIQUES if getattr(beat, name)}
                if n.bend is not None:
                    techniques["bend"] = (
                        round((n.bend.origin_value or 0) / 50),
                        round((n.bend.destination_value or 0) / 50),
                    )
                held[n.string or 0] = len(found)
                found.append([at, at + ticks, n.midi, n.string, n.fret, techniques])
            at += ticks
    return [tuple(sound) for sound in found]  # type: ignore[misc]


type Heard = tuple[list[tuple[int, int, int, dict[str, Any]]], dict[int, list[int]]]


def heard(song: Song) -> Heard:
    """Each sound's start, end, pitch and techniques, and the strings struck at each tick. Where a
    chord's string keys fit its notes in more than one order, the order nearest the hand is taken,
    so only the strings are kept, not which note is on each (ADR 0198)."""
    tuning = song.tracks[0].staves[0].tuning
    found = sorted(sounds(song), key=lambda sound: (sound[0], sound[2]))
    strings: defaultdict[int, list[int]] = defaultdict(list)
    for start, _, pitch, string, fret, _ in found:
        assert tuning[string] + fret == pitch
        strings[start].append(string)
    kept = [(start, end, pitch, techniques) for start, end, pitch, _, _, techniques in found]
    return kept, {start: sorted(each) for start, each in strings.items()}


def played(song: Song) -> list[tuple[int, int, int, int]]:
    """The notes Odin III is sent for a song: keys, strings and the notes played, as each pitch,
    start, end and velocity, in order of start and pitch."""
    found = parse_midi(to_midi(song, {0: ODIN}).files[0]).notes
    return sorted(
        ((n.pitch, n.start, n.end, n.velocity) for n in found), key=lambda n: n[1:2] + n[:1]
    )


@given(songs=odin_songs())
def test_a_song_taken_to_odin_iii_and_back_keeps_its_notes_and_techniques(
    songs: tuple[Song, Song],
) -> None:
    sent, back = songs
    there = parse_midi(to_midi(sent, {0: ODIN}).files[0])
    row = Row(
        name="Guitar",
        song=there,
        played=Strings(tuning=sent.tracks[0].staves[0].tuning, guitar=ODIN),
    )
    out = from_midi([row], sent.tempos[0].bpm)
    assert out.song is not None, (out.decisions, out.refused)
    assert heard(out.song) == heard(back)
    assert played(out.song) == played(back)
    assert len(out.song.master_bars) == len(sent.master_bars)
    assert read_gp(write_gp(out.song))[0] == out.song
