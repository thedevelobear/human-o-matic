"""MIDI files as one Guitar Pro song: the inputs of section 3 of
`docs/plans/2026-12-17-guitar-pro.md`, the rules of its section 5, the technique file taken to
Odin III's MIDI and back, and songs of Odin III, bass and other tracks taken to MIDI and back.
Times are in quarter notes, and ticks are counted at 960 to a quarter."""

import math
import time
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import replace
from fractions import Fraction
from itertools import permutations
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
    LATE_TEMPO,
    LATE_TIME,
    MAX_BAR,
    MAX_ROWS,
    NO_OVERTONE,
    NO_SLIDE,
    ON_32NDS,
    ONE_DRUM,
    OTHER_TUNING,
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
from human_o_matic.midi.tempo import tempo_map, time_signature_map
from human_o_matic.normalize.answers import AnswerError
from human_o_matic.normalize.grid import Grid
from midi_files import MidoMessage, build, off, on, signature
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
    items: list[tuple[int, int, MidoMessage]] = []
    if time is not None:
        items.append((0, 0, signature(*time)))
    for pitch, start, end, *velocity in notes:
        items.append((round(start * ppq), 2, on(pitch, velocity[0] if velocity else 89, channel)))
        items.append((round(end * ppq), 1, off(pitch, channel)))
    items.sort(key=lambda item: item[:2])
    messages = midi_track(*((tick, message) for tick, _, message in items))
    return parse_midi(build(messages, midi_format=0, ppq=ppq))


def drums(
    *notes: Played, name: str = "Drums", time: tuple[int, int] | None = (4, 4), ppq: int = 960
) -> Row:
    return Row(name=name, song=midi(*notes, time=time, ppq=ppq, channel=9), played=GP_KIT)


def odin(*notes: Played, tuning: tuple[int, ...] = E_STANDARD) -> Row:
    return Row(name="Guitar", song=midi(*notes), played=Strings(tuning=tuning, guitar=ODIN))


def made(
    *rows: Row,
    bpm: float = 120,
    times: dict[int, tuple[int, int]] | None = None,
    bpms: dict[int, float] | None = None,
) -> Song:
    out = from_midi(rows, bpm, times, bpms)
    assert out.song is not None, (out.decisions, out.refused)
    return out.song


def through(sent: Song, choice: Choice, played: Drums | Strings | Literal["other"]) -> Made:
    """A song's first track sent to MIDI and brought back as a row of its own."""
    there = parse_midi(to_midi(sent, {0: choice}).files[0])
    row = Row(name=sent.tracks[0].name, song=there, played=played)
    return from_midi([row], sent.tempos[0].bpm)


def asked(out: Made) -> dict[tuple[int, int], list[Grid]]:
    """The beats the first row asks the grid of, each with the grids the page offers for it."""
    found: dict[tuple[int, int], list[Grid]] = {}
    for request in out.decisions.get(0, ()):
        if request.kind == "ambiguous_bars":
            bars: Any = request.details["bars"]
            for bar in bars:
                for beat in bar["beats"]:
                    found[bar["bar"], beat["beat"]] = [beat["grid"], *beat["alternatives"]]
    return found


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


def test_a_time_signature_from_a_bar_moves_the_bar_lines_from_there() -> None:
    # In 4/4 the kick at 10 would last a half note to its bar line at 12, and the note at 12
    # would start a bar.
    rows = (
        drums((KICK, 0, 0.1), (KICK, 10, 10.1), (SNARE, 15, 15.1)),
        Row(name="Keys", song=midi((60, 12, 14)), played="other"),
    )
    out = from_midi(rows, 120, times={2: (5, 4)})
    assert out.song is not None
    assert [bar.time for bar in out.song.master_bars] == [(4, 4), (4, 4), (5, 4), (5, 4)]
    assert written(out.song) == [
        (0, 0, Fraction(4), (KICK,)),
        (2, 0, Fraction(2), ()),
        (2, 2, Fraction(3), (KICK,)),
        (3, 0, Fraction(2), ()),
        (3, 2, Fraction(3), (SNARE,)),
    ]
    # Split and tied at the new bar line, 13.
    assert written(out.song, 1)[1:3] == [(2, 4, Fraction(1), (60,)), (3, 0, Fraction(1), (60,))]
    assert [(n.tie_origin, n.tie_destination) for n in notes(out.song, 1)] == [
        (True, False),
        (False, True),
    ]
    assert listed(out) == []


def test_time_signatures_given_win_from_the_first_s_bar_each_counted_through_those_before() -> None:
    three = drums((KICK, 0, 1), (KICK, 15, 16), time=(3, 4))
    # The files' 3/4 for bar 1, then 4/4 from 3 and, two bars of it later, 5/4 from 11 to 16.
    song = made(three, times={3: (5, 4), 1: (4, 4)})
    assert [bar.time for bar in song.master_bars] == [(3, 4), (4, 4), (4, 4), (5, 4)]
    assert written(song)[-2:] == [(3, 0, Fraction(4), ()), (3, 4, Fraction(1), (KICK,))]
    # One from bar 1 is the files' no longer, and one repeating the signature in force changes
    # nothing.
    assert [bar.time for bar in made(three, times={0: (6, 8)}).master_bars] == [(6, 8)] * 6
    assert [bar.time for bar in made(three, times={2: (3, 4)}).master_bars] == [(3, 4)] * 6


def test_a_time_signature_given_leaves_out_the_files_from_its_bar_on() -> None:
    # The file's 4/4 for bars 1 and 2, 3/4 for 3 and 4, then 5/4, with a kick on quarters 0 and 19.
    times = [(0, signature(4, 4)), (8 * 960, signature(3, 4)), (14 * 960, signature(5, 4))]
    kicks = [(at * 960, on(KICK, 89, 9)) for at in (0, 19)] + [
        (at * 960 + 480, off(KICK, 9)) for at in (0, 19)
    ]
    messages = midi_track(*sorted(times + kicks, key=lambda item: item[0]))
    row = Row(name="Drums", song=parse_midi(build(messages, midi_format=0, ppq=960)), played=GP_KIT)
    assert [bar.time for bar in made(row).master_bars] == [(4, 4)] * 2 + [(3, 4)] * 2 + [(5, 4)] * 2
    # 2/4 from bar 3 holds to the end, where the file's 5/4 would start a bar in its fourth.
    expected = [(4, 4)] * 2 + [(2, 4)] * 6
    assert [bar.time for bar in made(row, times={2: (2, 4)}).master_bars] == expected


def test_tempos_given_change_at_their_bars_and_each_beat_s_grid_is_measured_at_its_own() -> None:
    song = made(drums((SNARE, 0, 1), (SNARE, 12, 13)), bpm=97.5, bpms={2: 60, 1: 150.25})
    assert song.tempos == (
        Tempo(bar=0, position=0, bpm=97.5),
        Tempo(bar=1, position=0, bpm=150.25),
        Tempo(bar=2, position=0, bpm=60),
    )
    # Three hundredths of a quarter late is 15 ms at 120 BPM, and 45 at 40, which is asked.
    loose = drums((SNARE, 1.03, 1.1), (SNARE, 5.03, 5.1))
    assert from_midi([loose], 120).decisions == {}
    (asked,) = from_midi([loose], 120, bpms={1: 40}).decisions[0]
    assert "(bar 2, beat 2: 16th, with a note 45 ms off it)" in asked.message


def test_a_change_after_the_song_s_last_bar_is_left_out_and_listed() -> None:
    out = from_midi([drums((SNARE, 0, 1), (SNARE, 7, 8))], 120, {1: (3, 4), 3: (5, 4)}, {3: 90})
    assert out.song is not None
    assert [bar.time for bar in out.song.master_bars] == [(4, 4), (3, 4), (3, 4)]
    assert [tempo.bar for tempo in out.song.tempos] == [0]
    assert [(change.what, change.track, change.bars) for change in out.changes] == [
        (LATE_TEMPO, None, (3,)),
        (LATE_TIME, None, (3,)),
    ]


@pytest.mark.parametrize(
    ("times", "bpms", "match"),
    [
        ({}, {0: 90}, "bar 1's tempo is the song's BPM"),
        ({}, {1: 3.5}, "bar 2's tempo is 3.5 BPM"),
        ({}, {1: 1001}, "bar 2's tempo is 1001 BPM"),
        ({}, {1: math.nan}, "bar 2's tempo is nan BPM"),
        ({1: (33, 4)}, {}, "33/4, isn't one Guitar Pro takes"),
        ({1: (0, 4)}, {}, "0/4, isn't one Guitar Pro takes"),
        ({1: (4, 3)}, {}, "4/3, isn't one Guitar Pro takes"),
        ({1: (4, 64)}, {}, "4/64, isn't one Guitar Pro takes"),
        ({-1: (4, 4)}, {}, "bar 0 is outside bars 1 to 10,000"),
        ({}, {MAX_BAR: 90}, "bar 10,001 is outside"),
        (dict.fromkeys(range(40), (4, 4)), dict.fromkeys(range(1, 26), 90), "up to 64"),
    ],
)
def test_a_change_guitar_pro_does_not_take_is_refused(
    times: dict[int, tuple[int, int]], bpms: dict[int, float], match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        from_midi([drums((SNARE, 0, 1))], 120, times, bpms)


def test_a_song_s_time_signatures_and_tempos_come_back_from_its_midi() -> None:
    song = made(
        drums((KICK, 0, 1), (SNARE, 30, 31)), bpm=100, times={2: (7, 8), 4: (5, 4)}, bpms={3: 140}
    )
    again, _ = read_gp(write_gp(song))
    assert (again.master_bars, again.tempos) == (song.master_bars, song.tempos)
    there = parse_midi(to_midi(song, {0: GP_KIT}).files[0])
    # 4/4 twice, 7/8 twice, then 5/4.
    lines = [0, 3840, 7680, 7680 + 3360, 7680 + 2 * 3360]
    assert [(tick, str(sig)) for tick, _, sig in time_signature_map(there).changes] == [
        (lines[0], "4/4"),
        (lines[2], "7/8"),
        (lines[4], "5/4"),
    ]
    tempos = tempo_map(there)
    assert tempos.starts.tolist() == [0, lines[3]]
    # As near as a whole microsecond a quarter holds it.
    assert [tempos.bpm(tick) for tick in tempos.starts] == pytest.approx([100, 140], abs=0.001)
    back = from_midi([Row(name="Drums", song=there, played=GP_KIT)], 100, bpms={3: 140}).song
    assert back is not None
    assert (back.master_bars, back.tempos) == (song.master_bars, song.tempos)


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
    # One for a beat with no notes is left out, and one for a beat the song doesn't have refused.
    assert from_midi([replace(row, grids={(0, 3): "16th"})], 120) == from_midi([row], 120)
    with pytest.raises(AnswerError, match="bar 1, beat 5 isn't in the song: bar 1 has 4 beats"):
        from_midi([replace(row, grids={(0, 4): "16th"})], 120)


@pytest.mark.parametrize(
    "row",
    [
        # A chord strummed over beat 2, its first note in beat 1.
        odin((52, 0, 0.5), (52, 0.94, 2), (59, 0.99, 2), (64, 1.04, 2)),
        # A kick 30 ms early for beat 2, and a flam on beat 3 whose grace note is in beat 2.
        drums((KICK, 0.94, 1), (SNARE, 1.94, 1.97), (SNARE, 2, 2.1)),
    ],
)
def test_a_beat_a_note_is_played_early_into_is_asked_once(row: Row) -> None:
    assert list(asked(from_midi([row], 120))) == [(0, 1)]
    assert made(replace(row, grids={(0, 1): "16th"}))


@pytest.mark.parametrize(
    ("row", "bpm", "then"),
    [
        # The first snare is 53 ms early at 90 BPM, and at 160 30 ms, a grace note.
        (drums((SNARE, 0.92, 1), (SNARE, 1, 1.1)), 90, 160),
        # The snare is put on beat 2 at 120 BPM, and at 60, 70 ms early, on beat 1's 32nds.
        (drums((KICK, 0, 0.1), (SNARE, 0.93, 1)), 120, 60),
    ],
)
def test_an_answer_to_a_beat_left_with_no_notes_at_another_tempo_is_left_out(
    row: Row, bpm: int, then: int
) -> None:
    ((beat, offered),) = asked(from_midi([row], bpm)).items()
    answered = replace(row, grids={beat: offered[0]})
    assert made(answered, bpm=bpm)
    assert from_midi([answered], then) == from_midi([row], then)


@st.composite
def loose(draw: st.DrawFn) -> Row:
    """Up to 12 notes in two bars, each on a 96th of a quarter, drums or a guitar's: some anywhere,
    and some in flams and strums, up to four notes under an 8th of a quarter apart around a beat
    line."""
    anywhere = st.lists(st.integers(0, 8 * 96), min_size=1, max_size=4)
    lines = st.integers(1, 7).map(lambda beat: beat * 96)
    around = st.tuples(lines, st.lists(st.integers(-11, 11), min_size=1, max_size=4)).map(
        lambda drawn: [drawn[0] + off for off in drawn[1]]
    )
    groups = draw(st.lists(anywhere | around, min_size=1, max_size=3))
    starts = [at for group in groups for at in group]
    if draw(st.booleans()):
        pieces = st.sampled_from((KICK, SNARE, HAT))
        return drums(*((draw(pieces), at / 96, at / 96 + 0.1) for at in starts))
    return odin(*((draw(st.integers(52, 72)), at / 96, at / 96 + 0.25) for at in starts))


def settled(row: Row, grids: dict[tuple[int, int], Grid], bpm: int, data: st.DataObject) -> None:
    """Converts `row` at `bpm`, answering what is asked with a grid the page offers, each answer
    added to `grids`, until there is a song, and checks that no beat answered is asked again."""
    for _ in range(64):
        out = from_midi([replace(row, grids=grids)], bpm)
        assume(not out.refused)
        if out.song is not None:
            return
        questions = asked(out)
        assert questions, out
        assert not questions.keys() & grids.keys(), (questions, grids)
        grids |= {beat: data.draw(st.sampled_from(offered)) for beat, offered in questions.items()}
    raise AssertionError(f"still asking, with {grids}")


@given(row=loose(), bpm=st.integers(40, 240), then=st.integers(40, 240), data=st.data())
def test_what_is_asked_answered_ends_in_a_song_and_its_answers_hold_at_any_tempo(
    row: Row, bpm: int, then: int, data: st.DataObject
) -> None:
    """Loose playing, its beats' grids answered as the page offers them, gives a song with no
    beat asked twice, and the answers kept at another tempo give one there, with new questions
    and never an error."""
    grids: dict[tuple[int, int], Grid] = {}
    settled(row, grids, bpm, data)
    settled(row, grids, then, data)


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
    # In a chord, the note no key's string reaches takes a string of its own, not one keyed.
    out = from_midi([odin((52, 0, 1), (57, 0, 1), (103, 0, 1), (108, 0, 1))], 120)
    assert out.song is not None
    assert [(n.midi, n.string, n.fret) for n in notes(out.song)] == [(40, 0, 0), (45, 1, 0)]
    assert out.changes == ()


def test_the_hand_moves_least() -> None:
    # After the 12th fret, D is played there, not on the open string.
    song = made(odin((88, 0, 1), (74, 1, 2)))
    assert [(n.string, n.fret) for n in notes(song)] == [(5, 12), (2, 12)]


@pytest.mark.parametrize("before", [(), ((52, 0, 1),)])
def test_the_hand_is_where_the_notes_around_it_are(before: tuple[Played, ...]) -> None:
    """A note is placed nearest the hand in the notes before and after it, so the first, or the
    first after open strings, is where the next is, not by the nut."""
    start = len(before)
    song = made(odin(*before, (69, start, start + 1), (88, start + 1, start + 2)))
    assert [(n.string, n.fret) for n in notes(song)][start:] == [(1, 12), (5, 12)]


@pytest.mark.parametrize(
    ("after", "placed"),
    [((), [(45, 0, 5), (50, 1, 5)]), (((88, 1, 2),), [(45, 1, 0), (50, 0, 10), (76, 5, 12)])],
)
def test_a_keyed_chord_is_placed_by_the_note_after_it(
    after: tuple[Played, ...], placed: list[tuple[int, int, int]]
) -> None:
    """D and A keyed to the two lowest strings fit them either way: crossed at the 5th fret
    alone, and with D at the 10th before a note at the 12th."""
    chord = ((62, 0, 1), (57, 0, 1), (103, 0, 1), (104, 0, 1))
    song = made(odin(*chord, *after))
    assert [(n.midi, n.string, n.fret) for n in notes(song)] == placed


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


GHOST = {"anti_accent": "Normal"}


@pytest.mark.parametrize(
    ("dynamic", "grace", "main"),
    [("FF", GHOST, {}), ("FFF", GHOST, {}), ("MF", GHOST, GHOST), ("PPP", None, GHOST)],
)
def test_a_drum_track_of_guitar_pro_s_velocities_comes_back_with_every_one(
    dynamic: str, grace: dict[str, object] | None, main: dict[str, object]
) -> None:
    """A ghost after a grace, two ghosts, and a lone ghost at the softest dynamic, each at its
    own velocity again: a track of velocities only Guitar Pro's dynamics and marks play is read
    exactly."""
    beats = [gp_beat("Half")]
    if grace is not None:
        flam = gp_drum(SNARE).model_copy(update=grace)
        beats.append(gp_beat("Eighth", flam, grace_notes="BeforeBeat", dynamic=dynamic))
    beats.append(gp_beat("Half", gp_drum(SNARE).model_copy(update=main), dynamic=dynamic))
    sent = drum_song(*beats)
    out = through(sent, GP_KIT, GP_KIT)
    assert out.song is not None

    def velocities(song: Song) -> list[int]:
        return [n.velocity for n in parse_midi(to_midi(song, {0: GP_KIT}).files[0]).notes]

    assert velocities(out.song) == velocities(sent)
    assert [n.anti_accent for n in notes(out.song)] == [
        n.anti_accent for n in notes(sent) if n.midi == SNARE
    ]


def test_a_drum_struck_at_51_beside_a_ghost_is_struck_at_p() -> None:
    """51 is struck at *p* and a ghost at *f*: after a heavy accent at *f*, a kick at *p* beside
    a ghost there comes back at 51 and the ghost at 29, not both ghosts at *f*."""
    sent = drum_song(
        gp_beat("Half", gp_drum(KICK, accent=4), dynamic="F"),
        gp_beat("Half", gp_drum(KICK), gp_drum(SNARE, **GHOST), dynamic="P"),
    )
    out = through(sent, GP_KIT, GP_KIT)
    assert out.song is not None
    back = parse_midi(to_midi(out.song, {0: GP_KIT}).files[0]).notes
    assert [(n.pitch, n.velocity) for n in back] == [(KICK, 114), (KICK, 51), (SNARE, 29)]


def test_grace_notes_before_a_bar_of_another_tempo_are_grace_notes() -> None:
    # Two 64ths apart at 90 BPM are a 16th triplet's step at 133, give or take.
    graces = [gp_beat("32nd", gp_note(0, 0), grace_notes="BeforeBeat")] * 2
    bars = [
        gp_bar(gp_beat("Half", gp_note(0, 0))),
        gp_bar(*graces, gp_beat("Whole", gp_note(1, 0))),
    ]
    sent = gp_song(gp_track("Guitar", "electricGuitar", GUITAR, bars, octave=-1), bpm=90)
    sent = sent.model_copy(
        update={
            "master_bars": (MasterBar(time=(2, 4)), MasterBar()),
            "tempos": (*sent.tempos, Tempo(bar=1, position=0, bpm=133)),
        }
    )
    there = parse_midi(to_midi(sent, {0: ODIN}).files[0])
    out = from_midi([Row(name="Guitar", song=there, played=ON_ODIN)], 90, bpms={1: 133})
    assert out.song is not None, out.decisions
    assert [beat.grace_notes for beat in voice(out.song)] == [
        None,
        "BeforeBeat",
        "BeforeBeat",
        None,
    ]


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


def test_a_slur_goes_through_notes_on_other_strings_and_one_with_no_origin_is_listed() -> None:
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
    slid = gp_beat("Half", gp_note(1, 5, slide=2))
    for first, last in ((origin, destination), (slid, gp_beat("Half", gp_note(1, 7)))):
        out = through(guitar_song(first, graces[0], last), ODIN, ON_ODIN)
        assert out.song is not None
        held = [n for n in notes(out.song) if not n.tie_origin]
        assert [(n.slide, n.hopo_origin, n.hopo_destination) for n in held] == [
            (first.notes[0].slide, first.notes[0].hopo_origin, False),
            (0, False, False),
            (0, False, first is origin),
        ]
        assert out.changes == ()
    # After a rest, a hammered note is picked and a legato slide is left out.
    for key, what in ((ODIN.keys.hammer_on, NO_ORIGIN), (ODIN.keys.legato_slide, NO_SLIDE)):
        out = from_midi([odin((key, 1, 2), (64, 1, 2))], 120)
        assert out.song is not None
        assert [(n.slide, n.hopo_destination) for n in notes(out.song)] == [(0, False)]
        assert listed(out) == [(what, (0,))]


@pytest.mark.parametrize("bpm", [90, 120, 150, 187, 200])
def test_notes_on_a_64th_grid_snap_to_32nds_and_are_listed(bpm: int) -> None:
    """Sixteen 64ths, which a 64th grid fits better than any other, are eight 32nds, with no
    question at any tempo: on one drum, one hit each, and on a guitar, chords."""
    snare = [(SNARE, step / 16, (step + 1) / 16) for step in range(16)]
    out = from_midi([drums(*snare)], bpm)
    assert out.song is not None
    assert [beat[1:] for beat in written(out.song) if beat[3]][:8] == [
        (Fraction(step, 8), Fraction(1, 8), (SNARE,)) for step in range(7)
    ] + [(Fraction(7, 8), Fraction(3), (SNARE,))]
    assert sorted(listed(out)) == [(ONE_DRUM, (0,)), (ON_32NDS, (0,))]
    run = [(64 + step % 3, step / 16, (step + 1) / 16) for step in range(16)]
    out = from_midi([odin(*run)], bpm)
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
    assert listed(out) == [(ON_32NDS, (0,))]


LOOSE = 1 / 500
"""A millisecond at 120 BPM, in quarters."""


@pytest.mark.parametrize(
    "row",
    [
        drums(
            (KICK, 30 * LOOSE, 0.2),
            *((HAT, at, at + 0.2) for at in (0, 0.25 + 35 * LOOSE, 0.5, 0.75)),
        ),
        drums((KICK, 30 * LOOSE, 0.2), *((HAT, at, at + 0.2) for at in (0, 1 / 3, 2 / 3))),
        odin(*((64 + step, at, at + 0.2) for step, at in enumerate((0, 0.32, 0.43, 0.75)))),
    ],
    ids=["a kick 30 ms after a hat", "triplets with a loose kick", "16ths 35 ms loose"],
)
def test_a_beat_of_notes_closer_than_a_32nd_that_no_64th_grid_fits_better_is_asked_about(
    row: Row,
) -> None:
    out = from_midi([row], 120)
    assert out.song is None
    assert out.decisions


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


def test_a_chord_of_32_notes_takes_its_strings_in_order_and_quickly() -> None:
    """Past eight notes, not every way to play a chord is weighed: in the order of their pitches,
    each note on the lowest string of its own it can have, and as few share as must."""
    chord = [(40 + step, 0, 1) for step in range(32)]
    started = time.perf_counter()
    out = from_midi([Row(name="Keys", song=midi(*chord), played="other")], 120)
    assert time.perf_counter() - started < 1
    assert out.song is not None
    placed = notes(out.song)
    assert [n.midi for n in placed] == [pitch for pitch, _, _ in chord]
    assert [(n.string, n.fret) for n in placed if n.midi in OTHER_TUNING] == [
        (string, 0) for string in range(6)
    ]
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


def joined(song: Song) -> list[tuple[str | None, str | None, list[tuple[object, ...]]]]:
    """Each beat with notes: its brush, whether it is a grace, and each note's string, fret, slide
    and slur."""
    return [
        (
            b.brush,
            b.grace_notes,
            [(n.string, n.fret, n.slide, n.hopo_origin, n.hopo_destination) for n in b.notes],
        )
        for b in voice(song)
        if b.notes
    ]


@pytest.mark.parametrize("hammered", [False, True])
def test_a_brushed_chord_slid_or_hammered_into_is_a_brush(hammered: bool) -> None:
    """A slurred note is strummed with the notes before it while none of them is its origin, and
    the notes it is slurred from are held into it as a slur's are."""
    frets = ((0, 5), (1, 7), (2, 7))
    if hammered:
        before = gp_beat("Half", *(gp_note(s, f - 2, hopo_origin=True) for s, f in frets))
        into = [gp_note(s, f, hopo_destination=True) for s, f in frets]
    else:
        before, into = gp_beat("Half"), [gp_note(s, f, slide=16) for s, f in frets]
    sent = guitar_song(before, gp_beat("Half", *into, brush="Down"), bpm=120)
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    assert joined(out.song) == joined(sent)
    # Held into the brush's later notes, the notes hammered from don't ring.
    assert not any(n.let_ring for n in notes(out.song))
    assert played(out.song) == played(sent)
    assert out.changes == ()


@pytest.mark.parametrize(
    ("first", "second"),
    [({}, {"slide": 16}), ({"slide": 2}, {}), ({"hopo_origin": True}, {"hopo_destination": True})],
)
def test_a_grace_chord_slid_or_hammered_into_is_one_grace_beat(
    first: dict[str, object], second: dict[str, object]
) -> None:
    """Slid in after a note on its string, a grace chord comes back slid into from it."""
    graces = [
        gp_beat(
            "Eighth",
            *(gp_note(string, fret).model_copy(update=techniques) for string, fret in frets),
            grace_notes="BeforeBeat",
        )
        for techniques, frets in ((first, ((0, 3), (1, 5))), (second, ((0, 5), (1, 7))))
    ]
    struck = gp_beat("Half", gp_note(0, 3), gp_note(1, 5))
    sent = guitar_song(struck, *graces, gp_beat("Half", gp_note(0, 7), gp_note(1, 9)), bpm=120)
    out = through(sent, ODIN, ON_ODIN)
    assert out.song is not None
    assert [
        (b.grace_notes, [(n.string, n.fret) for n in b.notes]) for b in voice(out.song) if b.notes
    ] == [
        (None, [(0, 3), (1, 5)]),
        ("BeforeBeat", [(0, 3), (1, 5)]),
        ("BeforeBeat", [(0, 5), (1, 7)]),
        (None, [(0, 7), (1, 9)]),
    ]
    assert played(out.song) == played(sent)
    assert out.changes == ()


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


def test_a_drum_row_s_question_counts_bars_through_the_time_signatures_given() -> None:
    row = Row(name="Drums", song=midi((SNARE, 0, 1), (20, 12, 13), channel=9), played=GP_KIT)
    # At 12, bar 4 in 4/4, and bar 3 in 5/4 from bar 3.
    for times, bar in (({}, 4), ({2: (5, 4)}, 3)):
        (asked,) = from_midi([row], 120, times).decisions[0]
        assert f"(note 20: 1 note from bar {bar})" in asked.message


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


# A song taken from `.gp` to MIDI and back


SIXTEENTHS: dict[int, Rhythm] = {
    16: Rhythm(note_value="Whole"),
    12: Rhythm(note_value="Half", augmentation_dot=1),
    8: Rhythm(note_value="Half"),
    6: Rhythm(note_value="Quarter", augmentation_dot=1),
    4: Rhythm(note_value="Quarter"),
    3: Rhythm(note_value="Eighth", augmentation_dot=1),
    2: Rhythm(note_value="Eighth"),
    1: Rhythm(note_value="16th"),
}
"""Each value drawn, by its 16ths. A beat of three triplet eighths is drawn as well, as 0."""
TRIPLET = Rhythm(note_value="Eighth", primary_tuplet=(3, 2))
GRACE = Rhythm(note_value="32nd")
METERS = ((4, 4), (3, 4), (2, 4))
DYNAMIC_NAMES = ("PPP", "PP", "P", "MP", "MF", "F", "FF", "FFF")

# The techniques are `Any` because they are whichever fields of `Note` and `Beat` a beat needs,
# and pydantic checks each one.

MARKS: list[dict[str, Any]] = [{}, {"anti_accent": "Normal"}, {"accent": 8}, {"accent": 4}]

type Technique = tuple[dict[str, Any], dict[str, Any]]
"""What a note and its beat are written with."""
NONE: Technique = ({}, {})
PINCH = {"harmonic": True, "harmonic_type": "Pinch", "harmonic_fret": 12.0}
ANY: list[tuple[Technique, Technique]] = [
    (sent, sent)
    for sent in (
        NONE,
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
"""What any beat on Odin III can be written with, and what comes back: itself, or its nearest in
section 4."""
SLURS: list[tuple[dict[str, Any], dict[str, Any]]] = [
    ({"hopo_origin": True}, {"hopo_destination": True}),
    ({"slide": 2}, {}),
    ({"slide": 1}, {}),
]
BEND = Curve(origin_value=0, origin_offset=0, destination_value=100, destination_offset=50)
PLACES = {2: 2.4, 3: 3.2, 4: 4.0, 5: 5.0, 6: 5.8, 7: 7.0, 12: 12.0}
"""The places of natural harmonics in Guitar Pro's files, by their frets."""

type Kind = Literal["guitar", "bass", "other"]
INSTRUMENTS: dict[Kind, str] = {
    "guitar": "electricGuitar",
    "bass": "electricBass",
    "other": "acousticPiano",
}
TUNINGS: dict[Kind, list[tuple[int, ...]]] = {
    "guitar": sorted(ODIN.tunings.values()),
    "bass": sorted(bass().tunings.values()),
    "other": [OTHER_TUNING],
}


def _alone(
    size: int, fret: int, after_rest: bool, keyed: bool
) -> list[tuple[Technique, Technique]]:
    """What a note on its own can be written with, by how long it is: a slide out has its key up
    to a quarter note, and the wheel needs time for a bend or a vibrato. Plain MIDI has only the
    wheel."""
    shapes: list[Technique] = [
        ({"vibrato": "Slight"}, {}),
        ({"vibrato": "Wide"}, {}),
        ({"bended": True, "bend": BEND}, {}),
    ]
    wheel = [(each, each) for each in shapes]
    if not keyed:
        return [(NONE, NONE), *(wheel if size >= 4 else [])]
    found = list(ANY)
    if 0 < size <= 4:
        found += [(({"slide": out}, {}), ({"slide": out}, {})) for out in (4, 8)]
    if size >= 4:
        found += [(({}, {"tremolo": "1/8"}), ({}, {"tremolo": "1/8"})), *wheel]
    if after_rest:
        found += [(({"slide": into}, {}), ({"slide": into}, {})) for into in (16, 32)]
    return found


@st.composite
def parts(
    draw: st.DrawFn,
    kind: Kind,
    tuning: tuple[int, ...],
    lengths: Sequence[int],
    bpm: int,
) -> tuple[list[list[Beat]], list[list[Beat]]]:
    """A track's bars, each of its `lengths` in 16ths, as sent and as they come back, at `bpm` or
    faster: rests, chords on strings
    in any order, some brushed, notes alone with what they can be written with, slurs between
    notes or chords, ties, and from 90 BPM two or three grace notes or chords before a chord."""
    keyed = kind == "guitar"
    # Two grace notes are 64ths, under 45 ms apart from 84 BPM.
    graces = bpm >= 90
    reach = [
        (s, f)
        for s in range(len(tuning))
        for f in range(25)
        if not keyed or 24 <= tuning[s] + f <= 88
    ]
    sent: list[list[Beat]] = []
    back: list[list[Beat]] = []
    slur: tuple[list[tuple[int, int]], dict[str, Any]] | None = None
    """The strings and frets of notes slurred or slid into the next beat's, and what those take."""
    tied: tuple[int, int] | None = None
    """The bar and place of a beat with no technique that the next may be tied to."""
    rest = True
    room = False
    """Whether grace notes fit before the next beat as they do when it comes back: after a note
    of one plain value with no technique. After a tie, a triplet or a rest the beat before may come
    back in values whose last is too short for them."""

    def made(rhythm: Rhythm, chord: Sequence[tuple[int, int]], technique: Technique) -> Beat:
        on, fields = technique
        played = tuple(
            Note(midi=tuning[s] + f, string=s, fret=f).model_copy(update=on) for s, f in chord
        )
        return Beat(rhythm=rhythm, notes=played).model_copy(update=fields)

    def struck(count: int) -> list[tuple[int, int]]:
        """A chord of `count` notes, each on a string of its own and a pitch of its own."""
        strings = draw(
            st.lists(
                st.sampled_from(range(len(tuning))), min_size=count, max_size=count, unique=True
            )
        )
        chord = [(s, draw(st.sampled_from([f for t, f in reach if t == s]))) for s in strings]
        # Two strings on one pitch are one note (UNISON).
        assume(len({tuning[s] + f for s, f in chord}) == len(chord))
        return chord

    def one_way(chord: Sequence[tuple[int, int]]) -> bool:
        """Whether a chord's notes fit its strings in one way only, so its keys pair with them."""
        pitches = [tuning[s] + f for s, f in chord]
        fits = [
            order
            for order in permutations(s for s, _ in chord)
            if all(0 <= p - tuning[s] <= 24 for p, s in zip(pitches, order, strict=True))
        ]
        return len(fits) == 1

    def brushes(chord: Sequence[tuple[int, int]], size: int) -> list[dict[str, Any]]:
        """How a chord can be brushed and come back so: where its notes rise with its strings,
        `to_midi.py` spreads them over a quarter of the beat, more than half a 32nd, and each
        comes under 45 ms after the one before."""
        count = len(chord)
        pitches = [tuning[s] + f for s, f in sorted(chord)]
        if count < 2 or size == 0 or pitches != sorted(pitches):
            return [{}]
        spread = 240 * size / (4 * count)
        if spread < 64 or spread / (count - 1) * 62.5 / bpm >= 44:
            return [{}]
        return [{}, {"brush": "Down"}, {"brush": "Up"}]

    def add(beat: tuple[Beat, Beat]) -> None:
        for beats, each in zip((sent, back), beat, strict=True):
            beats[-1].append(each)

    def marked(
        rhythm: Rhythm, chord: Sequence[tuple[int, int]], techniques: tuple[Technique, Technique]
    ) -> tuple[Beat, Beat]:
        """The beat sent and the one back, with one dynamic and each note's mark."""
        dynamic = {"dynamic": draw(st.sampled_from(DYNAMIC_NAMES))}
        marks = [draw(st.sampled_from(MARKS)) for _ in chord]
        found: list[Beat] = []
        for note_on, fields in techniques:
            beat = made(rhythm, chord, (note_on, fields | dynamic))
            notes = tuple(n.model_copy(update=m) for n, m in zip(beat.notes, marks, strict=True))
            found.append(beat.model_copy(update={"notes": notes}))
        return found[0], found[1]

    for length in lengths:
        sent.append([])
        back.append([])
        left = length
        while left:
            if left % 4 == 0 and draw(st.integers(0, 4)) == 0:
                sizes = [0, 0, 0]
                left -= 4
            else:
                sizes = [draw(st.sampled_from([s for s in SIXTEENTHS if s <= left]))]
                left -= sizes[0]
            for size in sizes:
                rhythm = TRIPLET if size == 0 else SIXTEENTHS[size]
                kinds = ["rest", "chord", "chord", "alone"]
                kinds += ["slur"] if keyed else []
                kinds += ["tie"] if tied is not None else []
                kind_of = draw(st.sampled_from(kinds))
                was = tied
                tied = None
                brush: dict[str, Any] = {}
                techniques: tuple[Technique, Technique]
                if slur is not None:
                    before, then = slur
                    chord = [
                        (s, draw(st.sampled_from([f for t, f in reach if t == s and f != fret])))
                        for s, fret in before
                    ]
                    pitches = {tuning[s] + f for s, f in chord}
                    origins = {tuning[s] + f for s, f in before}
                    # A slur's origin is held into it, so a pitch of each would sound twice.
                    assume(len(pitches) == len(chord) and not pitches & origins and one_way(chord))
                    # A chord hammered up on one string and pulled down on another asks for two
                    # keys.
                    ways = {f > fret for (_, f), (_, fret) in zip(chord, before, strict=True)}
                    assume("hopo_destination" not in then or len(ways) == 1)
                    # Brushed where it can be, as few lengths and tempos let it.
                    brush = draw(st.sampled_from(brushes(chord, size)[-2:]))
                    techniques, slur = ((then, brush), (then, brush)), None
                elif kind_of == "tie" and was is not None:
                    at, place = was
                    for beats in (sent, back):
                        origin = beats[at][place]
                        ties = tuple(
                            n.model_copy(update={"tie_origin": True}) for n in origin.notes
                        )
                        beats[at][place] = origin.model_copy(update={"notes": ties})
                    origin = sent[at][place]
                    ties = tuple(
                        Note(midi=n.midi, string=n.string, fret=n.fret, tie_destination=True)
                        for n in origin.notes
                    )
                    beat = Beat(rhythm=rhythm, notes=ties, dynamic=origin.dynamic)
                    add((beat, beat))
                    tied, rest, room = (len(sent) - 1, len(sent[-1]) - 1), False, False
                    continue
                elif kind_of in ("rest", "tie"):
                    chord, techniques = [], (NONE, NONE)
                elif kind_of == "slur":
                    chord = struck(draw(st.integers(1, 3)))
                    assume(one_way(chord))
                    # A chord shifted into is keyed by the way each note goes, so only one note.
                    first, then = draw(st.sampled_from(SLURS if len(chord) == 1 else SLURS[:2]))
                    techniques, slur = ((first, {}), (first, {})), (chord, then)
                elif kind_of == "alone":
                    chord = [draw(st.sampled_from(reach))]
                    techniques = draw(st.sampled_from(_alone(size, chord[0][1], rest, keyed)))
                    if keyed and chord[0][1] in PLACES and draw(st.booleans()):
                        natural: Technique = (
                            {"harmonic": True, "harmonic_type": "Natural"}
                            | {"harmonic_fret": PLACES[chord[0][1]]},
                            {},
                        )
                        techniques = natural, natural
                else:
                    chord = struck(draw(st.integers(1, 3)))
                    techniques = draw(st.sampled_from(ANY)) if keyed else (NONE, NONE)
                    brush = draw(st.sampled_from(brushes(chord, size)))
                    if brush:
                        into = [{}, *({"slide": way} for way in (16, 32) if keyed and rest)]
                        slid = draw(st.sampled_from(into))
                        techniques = (slid, brush), (slid, brush)
                    elif graces and room and draw(st.booleans()):
                        for _ in range(draw(st.integers(2, 3))):
                            grace, _ = marked(GRACE, struck(draw(st.integers(1, 2))), (NONE, NONE))
                            grace = grace.model_copy(update={"grace_notes": "BeforeBeat"})
                            add((grace, grace))
                add(marked(rhythm, chord, techniques))
                rest = not chord
                plain = techniques[0] == NONE and not brush
                room = bool(chord) and plain and size > 0
                if chord and plain and slur is None:
                    tied = (len(sent) - 1, len(sent[-1]) - 1)
    assume(slur is None)
    return sent, back


@st.composite
def songs(draw: st.DrawFn) -> tuple[Song, Song]:
    """A song of one to three tracks, each Odin III's in any of its tunings, a bass's in any of
    its four, or another instrument's, in 4/4, 3/4 or 2/4, maybe changing to another of them and
    another tempo from a bar after the first, and the song it comes back as."""
    first, later = draw(st.sampled_from(METERS)), draw(st.sampled_from(METERS))
    bars = draw(st.integers(1, 3))
    at = draw(st.integers(1, bars))
    """The bar the meter and the tempo change from, or with `bars`, none."""
    meters = [first if bar < at else later for bar in range(bars)]
    bpm, then = draw(st.integers(60, 200)), draw(st.integers(60, 200))
    tempos = (Tempo(bar=0, position=0, bpm=bpm),)
    if at < bars:
        tempos += (Tempo(bar=at, position=0, bpm=then),)
    sent: list[Track] = []
    back: list[Track] = []
    for number, kind in enumerate(
        draw(st.lists(st.sampled_from(list(INSTRUMENTS)), min_size=1, max_size=3))
    ):
        tuning = draw(st.sampled_from(TUNINGS[kind]))
        lengths = [4 * meter[0] for meter in meters]
        there, again = draw(parts(kind, tuning, lengths, round(min(t.bpm for t in tempos))))
        for tracks, voices in ((sent, there), (back, again)):
            staff = Staff(
                tuning=tuning, bars=tuple(Bar(voices=(tuple(v), None, None, None)) for v in voices)
            )
            tracks.append(
                Track(name=f"{kind} {number}", instrument=INSTRUMENTS[kind], staves=(staff,))
            )

    def song(tracks: list[Track]) -> Song:
        return Song(
            tracks=tuple(tracks),
            master_bars=tuple(MasterBar(time=meter) for meter in meters),
            tempos=tempos,
        )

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
BEAT_TECHNIQUES = ("pick_stroke", "slapped", "popped", "tremolo", "grace_notes")

type Sound = tuple[int, int, int, int, int, dict[str, Any]]
"""A note as it sounds, over its ties: start and end in ticks, pitch, string, fret, and
techniques, a bend by where it starts and ends in semitones. A grace note's end is its start."""


def sounds(song: Song, number: int = 0) -> list[Sound]:
    found: list[Sound] = []
    held: dict[int, int] = {}
    at = 0
    for master, each in zip(song.master_bars, song.tracks[number].staves[0].bars, strict=True):
        start = at
        for beat in each.voices[0] or ():
            ticks = round(length(beat) * 960)
            for n in beat.notes:
                if n.tie_destination:
                    struck = found[held[n.string or 0]]
                    found[held[n.string or 0]] = (struck[0], at + ticks, *struck[2:])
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
                found.append((at, at + ticks, n.midi, n.string or 0, n.fret or 0, techniques))
            at += ticks
        at = start + 3840 * master.time[0] // master.time[1]
    return found


type Heard = tuple[list[tuple[int, int, int, dict[str, Any]]], dict[int, list[int]]]


def heard(song: Song, number: int, keyed: bool) -> Heard:
    """Each sound's start, end, pitch and techniques, and where keys choose them, the strings
    struck at each tick. Where a chord's keys fit its notes in more than one order, the order
    nearest the hand is taken, so only the strings are kept, not which note is on each (ADR
    0198). Plain MIDI has no strings: the hand chooses them."""
    tuning = song.tracks[number].staves[0].tuning
    found = sorted(sounds(song, number), key=lambda sound: (sound[0], sound[2]))
    strings: defaultdict[int, list[int]] = defaultdict(list)
    for start, _, pitch, string, fret, _ in found:
        assert tuning[string] + fret == pitch
        strings[start].append(string)
    kept = [(start, end, pitch, techniques) for start, end, pitch, _, _, techniques in found]
    return kept, {start: sorted(each) for start, each in strings.items()} if keyed else {}


def choices(song: Song) -> dict[int, Choice]:
    return {
        number: ODIN if track.instrument == "electricGuitar" else "plain"
        for number, track in enumerate(song.tracks)
    }


def played(song: Song) -> list[list[tuple[int, int, int, int]]]:
    """The notes each track sends: for Odin III its keys, strings and the notes played, as each
    pitch, start, end and velocity, in order of start and pitch."""
    files = to_midi(song, choices(song)).files
    return [
        sorted(
            ((n.pitch, n.start, n.end, n.velocity) for n in parse_midi(files[number]).notes),
            key=lambda n: (n[1], n[0]),
        )
        for number in range(len(song.tracks))
    ]


@given(songs=songs())
def test_a_song_taken_to_midi_and_back_keeps_its_notes_and_techniques(
    songs: tuple[Song, Song],
) -> None:
    """Not drawn, and why:
    - drums, whose lengths and kits have tests of their own;
    - a lone grace note, a 32nd note once played. Grace notes are two or three notes, or chords
      of two, from 90 BPM, with no technique or slur, before a chord with any. The note before
      them is of one plain value with none, as after a tie, a triplet or a rest it may come back
      too short for them;
    - tapping, which comes back picked where no note comes before it;
    - a technique on a tied note or just before grace notes, which moves with the note's end, and
      a bend or vibrato but on a note alone of a quarter or more, as the wheel needs the time;
    - a slurred chord whose keys fit its notes more than one way, which comes back paired as the
      hand chooses, one hammered up on a string and pulled down on another, or shifted into, which
      ask for keys by the way each note goes, and one onto a pitch its origin holds, which MIDI
      can't sound twice;
    - a brush that comes back as notes, where its notes don't rise with its strings, spread over
      less than half a 32nd or come 45 ms apart or more, and a brushed chord with a technique but
      a slide in or a slur into it;
    - let ring, trills, staccato and hairpins, which come back as what is played;
    - slurs, slides and the keys' techniques on plain rows, which have no keys."""
    sent, back = songs
    files = to_midi(sent, choices(sent)).files
    rows: list[Row] = []
    for number, track in enumerate(sent.tracks):
        tuning = track.staves[0].tuning
        played_as: Drums | Strings | Literal["other"] = {
            "electricGuitar": Strings(tuning=tuning, guitar=ODIN),
            "electricBass": Strings(tuning=tuning),
        }.get(track.instrument, "other")
        rows.append(Row(name=track.name, song=parse_midi(files[number]), played=played_as))
    # Every bar's time signature given, as the files' too, and the tempos after the first.
    times = {bar: master.time for bar, master in enumerate(sent.master_bars)}
    bpms = {tempo.bar: tempo.bpm for tempo in sent.tempos[1:]}
    out = from_midi(rows, sent.tempos[0].bpm, times, bpms)
    assert out.song is not None, (out.decisions, out.refused)
    for number, track in enumerate(sent.tracks):
        keyed = track.instrument == "electricGuitar"
        assert heard(out.song, number, keyed) == heard(back, number, keyed)
    assert played(out.song) == played(back)
    assert out.song.master_bars == tuple(
        master.model_copy(update={"transpose_as": "Sharps"}) for master in sent.master_bars
    )
    assert out.song.tempos == sent.tempos
    assert read_gp(write_gp(out.song))[0] == out.song
