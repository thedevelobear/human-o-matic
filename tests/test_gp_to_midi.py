"""A `.gp` song as MIDI files. Each technique is read from `tests/guitarpro/techniques.gp`, which
Guitar Pro itself saved, and each tick is counted at 960 to a quarter."""

import contextlib
from bisect import bisect_left
from collections.abc import Mapping
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from gp_files import (
    BASS,
    CHOKED_CRASH,
    DRUM_KIT,
    DRUM_TECHNIQUES,
    GUITAR,
    GUITAR_TECHNIQUES,
    SNARE,
    bar,
    beat,
    curve,
    drum,
    note,
    song,
    track,
)
from human_o_matic.analyze.sections import META_MARKER
from human_o_matic.guitarpro import to_midi as module
from human_o_matic.guitarpro.gpif import (
    Bar,
    Beat,
    Fermata,
    GpFileError,
    MasterBar,
    Note,
    Section,
    Song,
    Staff,
    Tempo,
    Voice,
    read_gp,
)
from human_o_matic.guitarpro.guitars import guitars
from human_o_matic.guitarpro.to_midi import Change, Choice, Drums, harmonic_pitch, to_midi
from human_o_matic.maps.loader import built_in_maps, find_kit
from human_o_matic.midi.io import MidiSong, parse_midi
from human_o_matic.midi.tempo import META_TEMPO, META_TIME_SIGNATURE, FloatArray, tempo_map
from human_o_matic.normalize.answers import AnswerError
from human_o_matic.normalize.pipeline import normalize
from midi_files import messages
from test_gp_file import songs

PRIVATE_GP = Path(__file__).resolve().parents[1] / "private" / "gp"
TECHNIQUES = read_gp((Path(__file__).parent / "guitarpro" / "techniques.gp").read_bytes())[0]
BAR = 3840

type Played = list[tuple[int, int, int, int]]
"""Each note's pitch, start and end from its bar line, and velocity."""


def in_bar(midi: MidiSong, number: int) -> Played:
    """The notes struck in a bar of 4/4."""
    line = number * BAR
    return [
        (n.pitch, n.start - line, n.end - line, n.velocity)
        for n in midi.notes
        if line <= n.start < line + BAR
    ]


def wheel(midi: MidiSong) -> list[tuple[int, float]]:
    """Each move of the pitch wheel, in semitones when its range is 2."""
    return [
        (event.tick, ((event.data[0] | event.data[1] << 7) - 8192) / 4096)
        for event in midi.events
        if event.status == 0xE0
    ]


def wheel_at(midi: MidiSong, tick: int) -> float:
    return next((value for at, value in reversed(wheel(midi)) if at <= tick), 0.0)


def meta(midi: MidiSong, kind: int) -> list[tuple[int, bytes]]:
    return [(event.tick, event.data) for event in midi.events if event.meta_type == kind]


def bpms(midi: MidiSong) -> list[tuple[int, float]]:
    """Each tempo, in quarters a minute."""
    return [
        (tick, round(60_000_000 / int.from_bytes(data, "big"), 2))
        for tick, data in meta(midi, META_TEMPO)
    ]


def guitar(*beats: Beat, then: tuple[Bar, ...] = ()) -> Song:
    return song(track("Guitar", "electricGuitar", GUITAR, (bar(*beats), *then)))


def with_bars(read: Song, *master_bars: MasterBar, **fields: Any) -> Song:
    return read.model_copy(update={"master_bars": master_bars, **fields})


def plain(read: Song) -> tuple[MidiSong, list[str]]:
    """The first track as plain MIDI, and what was listed."""
    out = to_midi(read, {0: "plain"})
    return parse_midi(out.files[0]), [change.what for change in out.changes]


# Plain MIDI, technique by technique

LOUDNESS = (25, 38, 51, 64, 76, 89, 102, 114)
"""From ppp to fff, as Guitar Pro exports them."""
BRUSHED = [(40, 0), (47, 16), (52, 32), (56, 48), (59, 64), (64, 80)]
PLAIN: dict[str, tuple[Played, str | None]] = {
    "palm mute": ([(40, at, at + 960, 89) for at in range(0, BAR, 960)], "palm mute"),
    "dead note": ([(40, at, at + 960, 89) for at in range(0, BAR, 960)], "dead note"),
    "pick stroke down, up": ([(40, 0, 1920, 89), (40, 1920, 3840, 89)], "pick stroke"),
    "hammer-on": ([(55, 0, 960, 89), (57, 960, 1920, 76)], None),
    "pull-off": ([(57, 0, 960, 89), (55, 960, 1920, 76)], None),
    "tapping": ([(57, 0, 1920, 89)], "tapped"),
    "left-hand tapping": ([(57, 0, 1920, 89)], "tapped"),
    "pick scrape down": ([(57, 0, 1920, 89)], "pick scrape"),
    "pick scrape up": ([(57, 0, 1920, 89)], "pick scrape"),
    "natural harmonic": ([(62, 0, 1920, 89)], "harmonic"),
    "artificial harmonic": ([(67, 0, 1920, 89)], "harmonic"),
    "pinch harmonic": ([(67, 0, 1920, 89)], "harmonic"),
    "tap harmonic": ([(67, 0, 1920, 89)], "harmonic"),
    "semi harmonic": ([(67, 0, 1920, 89)], "harmonic"),
    "feedback harmonic": ([(67, 0, 1920, 89)], "harmonic"),
    "tremolo picking at each speed": (
        [(57, at, at + 480, 89) for at in (0, 480)]
        + [(57, at, at + 240, 89) for at in range(960, 1920, 240)]
        + [(57, at, at + 120, 89) for at in range(1920, 2880, 120)],
        None,
    ),
    "grace note on the beat": ([(55, 0, 120, 89), (57, 120, 1920, 89)], None),
    "brush down, up": (
        [(pitch, at, 1920, 89) for pitch, at in BRUSHED]
        + [(pitch, 1920 + 80 - at, 3840, 89) for pitch, at in reversed(BRUSHED)],
        None,
    ),
    "arpeggio down, up": (
        [(pitch, 4 * at, 1920, 89) for pitch, at in BRUSHED]
        + [(pitch, 1920 + 320 - 4 * at, 3840, 89) for pitch, at in reversed(BRUSHED)],
        None,
    ),
    "rasgueado": ([(pitch, at, 1920, 89) for pitch, at in BRUSHED], "rasgueado"),
    "slap": ([(40, 0, 1920, 89)], "slapped"),
    "pop": ([(40, 0, 1920, 89)], "popped"),
    # Each rings until its string plays again, until the voice rests, or for a bar.
    "let ring": (
        [(40, 0, 3840, 89), (47, 960, 4800, 89), (52, 1920, 3840, 89), (56, 2880, 5760, 89)],
        None,
    ),
    "staccato": ([(57, 0, 960, 89)], None),
    "ghost note, accent, heavy accent": (
        [(57, 0, 960, 76), (57, 960, 1920, 102), (57, 1920, 2880, 114)],
        None,
    ),
    "ppp to fff": (
        [(57, 480 * i, 480 * i + 480, velocity) for i, velocity in enumerate(LOUDNESS)],
        None,
    ),
    "crescendo": ([(57, 960 * i, 960 * i + 960, v) for i, v in enumerate((89, 92, 95, 98))], None),
    "decrescendo": (
        [(57, 960 * i, 960 * i + 960, v) for i, v in enumerate((89, 86, 83, 79))],
        None,
    ),
    "wah open, closed": ([(57, 0, 1920, 89), (57, 1920, 3840, 89)], "wah"),
    "golpe finger, thumb": ([(57, 0, 1920, 89), (57, 1920, 3840, 89)], "golpe"),
    "fade in, fade out, volume swell": (
        [(57, 960 * i, 960 * i + 960, 89) for i in range(3)],
        "fade",
    ),
    # A dotted quarter, a triplet of eighths, and a dotted quarter tied to a half in the next bar.
    "dotted quarter, triplet, tie": (
        [(57, 0, 1440, 89)]
        + [(pitch, at, at + 320, 89) for pitch, at in ((55, 1440), (57, 1760), (59, 2080))]
        + [(59, 2400, 5760, 89)],
        None,
    ),
    "the end of the tie": ([], None),
}
WHEEL: dict[str, dict[int, float]] = {
    "slide out downwards": {1440: 0, 1680: -1, 1900: -1.92},
    "slide out upwards": {1440: 0, 1680: 1, 1900: 1.92},
    "slide in from below": {0: -2, 240: -1, 480: 0},
    "slide in from above": {0: 2, 240: 1, 480: 0},
    "bend": {0: 0, 480: 1, 960: 2, 1900: 2},
    "bend and release": {240: 1, 480: 2, 960: 2, 1200: 1, 1440: 0},
    "pre-bend": {0: 2, 1900: 2},
    "pre-bend and release": {0: 2, 960: 1, 1900: 0.02},
    "tremolo bar dip": {0: 0, 900: -1, 1900: 0},
    "tremolo bar dive": {0: 0, 680: -1, 1440: -2},
    "slight vibrato": {90: 0.25, 180: 0, 260: -0.25},
    "wide vibrato": {60: 0.5, 120: 0, 180: -0.5},
    "slight tremolo bar vibrato": {120: 0.5, 360: -0.5},
    "wide tremolo bar vibrato": {120: 1, 360: -1},
}
"""How far the wheel is bent at some ticks of each bar, in semitones."""
ELSEWHERE = {"legato slide", "shift slide", "trill", "grace note before the beat"}
"""The bars with a test of their own below."""


def test_every_technique_has_a_row() -> None:
    assert PLAIN.keys() | WHEEL.keys() | ELSEWHERE == GUITAR_TECHNIQUES.keys()


@pytest.fixture(scope="module")
def techniques() -> tuple[MidiSong, tuple[Change, ...]]:
    out = to_midi(TECHNIQUES, {0: "plain"})
    return parse_midi(out.files[0]), out.changes


@pytest.mark.parametrize("name", PLAIN)
def test_plain_midi_plays_each_technique_or_lists_it(
    name: str, techniques: tuple[MidiSong, tuple[Change, ...]]
) -> None:
    midi, changes = techniques
    number = list(GUITAR_TECHNIQUES).index(name)
    expected, listed = PLAIN[name]
    # The next bar's grace note is struck before its bar line.
    assert in_bar(midi, number) == expected
    said = [change.what for change in changes if number in change.bars]
    assert len(said) == (listed is not None)
    assert all(listed is not None and listed in what for what in said)


@pytest.mark.parametrize("name", WHEEL)
def test_plain_midi_bends_with_the_wheel(
    name: str, techniques: tuple[MidiSong, tuple[Change, ...]]
) -> None:
    midi, changes = techniques
    number = list(GUITAR_TECHNIQUES).index(name)
    assert in_bar(midi, number) == [(57, 0, 1920, 89)]
    for tick, semitones in WHEEL[name].items():
        assert wheel_at(midi, number * BAR + tick) == pytest.approx(semitones, abs=0.05), tick
    assert not any(number in change.bars for change in changes)


def test_a_trill_alternates_in_32nds(
    techniques: tuple[MidiSong, tuple[Change, ...]],
) -> None:
    midi, _ = techniques
    played = in_bar(midi, list(GUITAR_TECHNIQUES).index("trill"))
    assert played[:16] == [(57 + i % 2 * 2, 120 * i, 120 * i + 120, 89) for i in range(16)]
    # The next bar's grace note takes the end of this one.
    assert played[16:] == [(55, BAR - 120, BAR, 89)]


def test_a_trill_s_own_speed_is_listed() -> None:
    trill = note(2, 7, trill=59, x_properties=(("688062467", "Int", "120"),))
    _, said = plain(guitar(beat("Quarter", trill)))
    assert said == [module.TRILL_SPEED]


def test_a_legato_slide_within_the_wheel_s_range_holds_the_note() -> None:
    midi, said = plain(
        guitar(beat("Quarter", note(2, 5, slide=2)), beat("Quarter", note(2, 7)), beat("Half"))
    )
    assert in_bar(midi, 0) == [(55, 0, 1920, 89)]
    assert [round(wheel_at(midi, tick), 1) for tick in (0, 480, 720, 960, 1900)] == [0, 0, 1, 2, 2]
    assert said == []


def test_a_shift_slide_strikes_the_next_note() -> None:
    midi, said = plain(
        guitar(beat("Quarter", note(2, 7, slide=1)), beat("Quarter", note(2, 5)), beat("Half"))
    )
    assert in_bar(midi, 0) == [(57, 0, 960, 89), (55, 960, 1920, 89)]
    assert [round(wheel_at(midi, tick), 1) for tick in (480, 720, 940, 960)] == [0, -1, -1.9, 0]
    assert said == []


@pytest.mark.parametrize("slide", [1, 2])
def test_a_slide_past_the_wheel_s_range_strikes_the_next_note_and_is_listed(slide: int) -> None:
    midi, said = plain(
        guitar(beat("Quarter", note(2, 5, slide=slide)), beat("Quarter", note(2, 9)), beat("Half"))
    )
    assert in_bar(midi, 0) == [(55, 0, 960, 89), (59, 960, 1920, 89)]
    assert wheel_at(midi, 940) == pytest.approx(1.92, abs=0.01)
    assert wheel_at(midi, 960) == 0
    assert said == [module.WIDE_SLIDE]


def test_a_slide_to_no_note_is_listed() -> None:
    midi, said = plain(guitar(beat("Half", note(2, 5, slide=1)), beat("Half")))
    assert wheel(midi) == []
    assert said == [module.NO_TARGET]


def test_a_bend_past_the_wheel_s_range_stops_there_and_is_listed() -> None:
    wide = note(2, 5, bended=True, bend=curve(0, 0, 100, 50, 50, 200, 100))
    midi, said = plain(guitar(beat("Whole", wide)))
    assert wheel_at(midi, 1920) == pytest.approx(2, abs=0.01)
    assert max(value for _, value in wheel(midi)) == pytest.approx(2, abs=0.01)
    assert said == [module.WIDE_BEND]


def test_a_bend_goes_on_over_the_ties_after_it() -> None:
    bent = note(2, 5, bended=True, bend=curve(0, 0, 50, 50, 50, 100, 100), tie_origin=True)
    tied = beat("Half", note(2, 5, tie_destination=True))
    midi, _ = plain(guitar(beat("Half", bent), tied))
    assert in_bar(midi, 0) == [(55, 0, BAR, 89)]
    assert wheel_at(midi, 1920) == pytest.approx(1, abs=0.01)


def test_the_wheel_costs_nothing_for_ties_with_no_time_of_their_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A file of a few KB can tie one beat's notes on one string together, a million times over."""
    calls: list[int] = []
    interp = np.interp

    def counted(x: FloatArray, shares: list[float], semitones: list[float]) -> FloatArray:
        calls.append(len(x))
        return interp(x, shares, semitones)

    monkeypatch.setattr(np, "interp", counted)
    bent = {"bend": curve(0, 0, 50, 50, 50, 100, 100), "slide": 16 + 8}
    tied = beat("Quarter", *[note(2, 7, tie_destination=True, **bent)] * 100)
    plain(guitar(beat("Quarter", note(2, 7, **bent)), tied, tied, tied))
    assert len(calls) == 4 * 3
    assert all(calls)


def test_a_tie_goes_on_from_its_own_pitch_where_a_string_has_two_in_a_beat() -> None:
    both = [note(2, 5, tie_origin=True), note(2, 9)]
    tied = beat("Half", note(2, 5, tie_destination=True))
    midi, said = plain(guitar(beat("Half", *both), tied))
    assert in_bar(midi, 0) == [(55, 0, BAR, 89), (59, 0, 1920, 89)]
    assert said == []


def test_a_staccatissimo_note_keeps_a_quarter_of_its_length() -> None:
    midi, said = plain(guitar(beat("Half", note(2, 2, accent=2)), beat("Half")))
    assert in_bar(midi, 0) == [(52, 0, 480, 89)]
    assert said == []


def test_the_wheel_goes_back_once_the_bent_note_ends_and_another_sounds() -> None:
    """When nothing else sounds it waits for the next note, so that the end of one isn't heard to
    jump."""
    bent = beat("Quarter", note(5, 5, bended=True, bend=curve(100, 0, 100, 50, 50, 100, 100)))
    low = beat("Whole", note(0, 0))
    read = guitar(bent, beat("Half"), beat("Quarter", note(5, 5)))
    assert [at for at, _ in wheel(plain(read)[0])] == [0, 2880]
    staff = read.tracks[0].staves[0]
    both = (staff.bars[0].voices[0], (low,), None, None)
    staff = staff.model_copy(update={"bars": (Bar(voices=both),)})
    read = read.model_copy(
        update={"tracks": (read.tracks[0].model_copy(update={"staves": (staff,)}),)}
    )
    midi, said = plain(read)
    assert [at for at, _ in wheel(midi)] == [0, 960]
    assert said == [module.SHARED_WHEEL]


def test_a_chord_bent_as_one_is_exact_and_one_bent_string_is_listed() -> None:
    bend: dict[str, Any] = {"bended": True, "bend": curve(0, 0, 50, 50, 50, 100, 100)}
    _, said = plain(guitar(beat("Whole", note(2, 5, **bend), note(3, 5, **bend))))
    assert said == []
    _, said = plain(guitar(beat("Whole", note(2, 5, **bend), note(3, 5))))
    assert said == [module.SHARED_WHEEL]


@pytest.mark.parametrize(
    ("place", "above"),
    [(2.4, 36), (2.7, 34), (3.2, 31), (4, 28), (5, 24), (5.8, 34), (7, 19), (9, 28), (12, 12)],
)
def test_a_harmonic_sounds_where_its_string_s_overtone_is(place: float, above: int) -> None:
    """In semitones above the open string for a natural one, and above the fret for another."""
    natural = note(2, round(place), harmonic=True, harmonic_type="Natural", harmonic_fret=place)
    assert harmonic_pitch(natural) == GUITAR[2] + above
    pinched = note(2, 3, harmonic=True, harmonic_type="Pinch", harmonic_fret=place)
    assert harmonic_pitch(pinched) == GUITAR[2] + 3 + above


def test_graces_take_at_most_half_the_beat_they_come_from() -> None:
    graces = [beat("32nd", note(2, fret), grace_notes="BeforeBeat") for fret in (3, 4)]
    midi, _ = plain(
        guitar(beat("64th", note(2, 5)), *graces, beat("Quarter", note(2, 7)), beat("Half"))
    )
    assert in_bar(midi, 0) == [
        (55, 0, 30, 89),
        (53, 30, 45, 89),
        (54, 45, 60, 89),
        (57, 60, 1020, 89),
    ]


def test_a_grace_before_the_first_beat_is_played_on_it() -> None:
    midi, _ = plain(
        guitar(beat("32nd", note(2, 5), grace_notes="BeforeBeat"), beat("Whole", note(2, 7)))
    )
    assert in_bar(midi, 0) == [(55, 0, 120, 89), (57, 120, BAR, 89)]


def test_graces_after_a_bar_s_last_beat_end_at_the_bar_line() -> None:
    grace = beat("32nd", note(2, 5), grace_notes="BeforeBeat")
    midi, _ = plain(guitar(beat("Whole", note(2, 7)), grace))
    assert in_bar(midi, 0) == [(57, 0, BAR - 120, 89), (55, BAR - 120, BAR, 89)]


def test_a_brush_takes_as_long_as_the_file_says() -> None:
    chord = [note(string, 0) for string in range(3)]
    brushed = beat("Whole", *chord, brush="Down", x_properties=(("687935489", "Int", "200"),))
    midi, _ = plain(guitar(brushed))
    assert [start for _, start, _, _ in in_bar(midi, 0)] == [0, 100, 200]


def test_a_hairpin_goes_to_the_next_dynamic() -> None:
    rising = [beat("Quarter", note(2, 5), dynamic="P", hairpin="Crescendo") for _ in range(2)]
    midi, _ = plain(guitar(*rising, beat("Half", note(2, 5), dynamic="FF")))
    assert [velocity for *_, velocity in in_bar(midi, 0)] == [51, 76, 102]


def test_two_notes_on_one_pitch_are_one_and_a_held_one_ends_where_the_next_is_struck() -> None:
    midi, said = plain(guitar(beat("Whole", note(0, 5), note(1, 0))))
    assert in_bar(midi, 0) == [(45, 0, BAR, 89)]
    assert said == [module.UNISON]
    midi, said = plain(guitar(beat("Half", note(0, 5, let_ring=True)), beat("Half", note(1, 0))))
    assert in_bar(midi, 0) == [(45, 0, 1920, 89), (45, 1920, BAR, 89)]
    assert said == []


# Time


def test_every_file_has_the_song_s_name_tempos_signatures_sections_and_end() -> None:
    bars = (bar(), bar(beat("Quarter", note(0, 0))), bar())
    read = with_bars(
        song(
            track("Gitara główna", "electricGuitar", GUITAR, bars),
            track("B", "electricBass", BASS, bars),
        ),
        MasterBar(section=Section(letter="A", text="Intro")),
        MasterBar(time=(7, 8), section=Section(text="Verse")),
        MasterBar(time=(7, 8)),
        tempos=(
            Tempo(bar=0, position=0, bpm=90),
            Tempo(bar=1, position=0.5, bpm=60, unit=3),
            Tempo(bar=2, position=0, bpm=1, unit=1),
        ),
    )
    out = to_midi(read, {0: "plain", 1: "plain"})
    for index, name in enumerate(("Gitara główna", "B")):
        midi = parse_midi(out.files[index])
        assert midi.track_ends == (3840 + 2 * 3360,)
        assert meta(midi, 0x03) == [(0, name.encode())]
        signatures = [(tick, *data[:2]) for tick, data in meta(midi, META_TIME_SIGNATURE)]
        assert signatures == [(0, 4, 2), (3840, 7, 3)]
        assert meta(midi, META_MARKER) == [(0, b"A Intro"), (3840, b"Verse")]
        # A dotted quarter at 60 is a quarter at 90. Half a BPM is under the slowest MIDI holds.
        assert bpms(midi) == [(0, 90), (3840 + 1680, 90), (3840 + 3360, 3.58)]
        assert [n.start for n in midi.notes] == [3840]


def test_a_song_whose_tempo_comes_late_starts_at_it_and_one_with_none_says_none() -> None:
    read = guitar(beat("Whole", note(0, 0)))
    late = with_bars(read, MasterBar(), tempos=(Tempo(bar=0, position=0.5, bpm=99),))
    assert bpms(plain(late)[0]) == [(0, 99)]
    assert bpms(plain(with_bars(read, MasterBar(), tempos=()))[0]) == []


def test_a_tempo_that_moves_evenly_goes_in_steps_of_one_bpm() -> None:
    read = with_bars(
        guitar(then=(bar(),)),
        MasterBar(),
        MasterBar(),
        tempos=(Tempo(bar=0, position=0, bpm=100, linear=True), Tempo(bar=1, position=0, bpm=120)),
    )
    found = bpms(plain(read)[0])
    assert [bpm for _, bpm in found] == pytest.approx(list(range(100, 121)), abs=0.01)
    assert [tick for tick, _ in found] == list(range(0, 3841, 192))


def test_a_short_bar_ends_in_silence_and_a_long_one_is_cut_at_its_line() -> None:
    long = bar(beat("Half", note(0, 0)), beat("Whole", note(0, 1)), beat("Half", note(0, 2)))
    after = bar(beat("Quarter", note(0, 3)))
    out = to_midi(guitar(beat("Quarter", note(0, 5)), then=(long, after)), {0: "plain"})
    midi = parse_midi(out.files[0])
    assert in_bar(midi, 0) == [(45, 0, 960, 89)]
    assert in_bar(midi, 1) == [(40, 0, 1920, 89), (41, 1920, BAR, 89)]
    assert in_bar(midi, 2) == [(43, 0, 960, 89)]
    assert out.changes == (Change(what=module.LONG_BAR, track=0, bars=(1,)),)


@pytest.mark.parametrize("cut", [(beat("Half", note(0, 2)),), (beat("Half"),), ()])
def test_the_graces_of_a_beat_past_the_bar_line_are_cut_with_it(cut: tuple[Beat, ...]) -> None:
    """Or of none, after a bar that is too long already."""
    grace = beat("32nd", note(0, 9), grace_notes="BeforeBeat")
    long = beat("Whole", note(0, 1)) if cut else beat("Whole", note(0, 1), dots=1)
    midi, said = plain(guitar(long, grace, *cut, then=(bar(),)))
    assert in_bar(midi, 0) == [(41, 0, BAR, 89)]
    assert said == [module.LONG_BAR]


def test_only_rests_past_the_bar_line_are_nothing_to_list() -> None:
    _, said = plain(guitar(beat("Whole", note(0, 0)), beat("Half")))
    assert said == []


@pytest.mark.parametrize(
    ("feel", "value", "starts"),
    [
        ("Triplet8th", "Eighth", (0, 640, 960, 1600)),
        ("Dotted8th", "Eighth", (0, 720, 960, 1680)),
        ("Scottish8th", "Eighth", (0, 240, 960, 1200)),
        ("Triplet16th", "16th", (0, 320, 480, 800)),
        ("Dotted16th", "16th", (0, 360, 480, 840)),
        ("Scottish16th", "16th", (0, 120, 480, 600)),
        ("Triplet8th", "16th", (0, 240, 480, 720)),
        ("NoTripletFeel", "Eighth", (0, 480, 960, 1440)),
    ],
)
def test_swing_moves_the_second_of_each_pair(
    feel: Any, value: Any, starts: tuple[int, ...]
) -> None:
    read = guitar(*(beat(value, note(0, fret)) for fret in range(4)))
    midi, _ = plain(with_bars(read, MasterBar(triplet_feel=feel)))
    assert tuple(n.start for n in midi.notes) == starts
    # Each lasts until the next.
    assert [n.end for n in midi.notes][:3] == list(starts[1:])


def test_swing_leaves_a_pair_off_its_place_alone() -> None:
    read = guitar(
        beat("Quarter", note(0, 0), dots=1), *(beat("Eighth", note(0, fret)) for fret in (1, 2, 3))
    )
    midi, _ = plain(with_bars(read, MasterBar(triplet_feel="Triplet8th")))
    assert [n.start for n in midi.notes] == [0, 1440, 1920, 2560]


def test_a_pickup_bar_is_a_full_bar_with_its_notes_at_the_end() -> None:
    read = guitar(*(beat("Eighth", note(0, fret)) for fret in (0, 1, 2)), then=(bar(),))
    read = with_bars(
        read,
        MasterBar(),
        MasterBar(),
        anacrusis=True,
        tempos=(Tempo(bar=0, position=0, bpm=100), Tempo(bar=1, position=0, bpm=90)),
    )
    midi, said = plain(read)
    assert [n.start for n in midi.notes] == [2400, 2880, 3360]
    assert bpms(midi) == [(0, 100), (3840, 90)]
    assert len(meta(midi, META_TIME_SIGNATURE)) == 1
    assert said == []


def test_a_pickup_bar_is_as_long_as_its_longest_voice_in_any_track() -> None:
    one, two = bar(beat("Quarter", note(0, 0))), bar(beat("Half", note(0, 0)))
    read = song(
        track("A", "electricGuitar", GUITAR, (one,)), track("B", "electricGuitar", GUITAR, (two,))
    )
    out = to_midi(with_bars(read, MasterBar(), anacrusis=True), {0: "plain", 1: "plain"})
    assert [parse_midi(file).notes[0].start for file in out.files.values()] == [1920, 1920]


def test_a_fermata_is_listed_for_the_whole_song_and_changes_nothing() -> None:
    read = guitar(beat("Whole", note(0, 0)), then=(bar(),))
    held = with_bars(read, MasterBar(), MasterBar(fermatas=(Fermata(type="Long", offset="1/2"),)))
    out = to_midi(held, {0: "plain"})
    assert out.files == to_midi(read, {0: "plain"}).files
    assert out.changes == (Change(what=module.FERMATA, track=None, bars=(1,)),)


def test_a_track_with_two_staves_is_one_file() -> None:
    read = song(track("Keys", "acousticPiano", GUITAR, (bar(beat("Whole", note(0, 0))),)))
    staff = read.tracks[0].staves[0]
    left = staff.model_copy(update={"bars": (bar(beat("Half", note(1, 0))),)})
    keys = read.tracks[0].model_copy(update={"staves": (staff, left)})
    midi, _ = plain(read.model_copy(update={"tracks": (keys,)}))
    assert in_bar(midi, 0) == [(40, 0, BAR, 89), (45, 0, 1920, 89)]


# Drums


def drums(read: Song, kit: str = "guitar-pro", **answers: Any) -> module.Converted:
    """The song's last track, through a kit."""
    return to_midi(read, {len(read.tracks) - 1: Drums(kit=find_kit(kit), **answers)})


def drum_file(out: module.Converted) -> MidiSong:
    (file,) = out.files.values()
    return parse_midi(file)


DRUMS: dict[str, Played] = {
    "ghost, accent, heavy accent": [
        (38, 0, 960, 51),
        (38, 960, 1920, 102),
        (38, 1920, 2880, 114),
        # The flam of the next bar, 25 ms at 120 BPM.
        (38, BAR - 48, BAR, 89),
    ],
    "flam": [(38, 0, 1920, 89)],
    "rimshot, side stick": [(91, 0, 1920, 89), (37, 1920, 3840, 89)],
    "closed, half-open, open hi-hat": [(42, 0, 960, 89), (92, 960, 1920, 89), (46, 1920, 2880, 89)],
    "choked crash": [(97, 0, 1920, 89)],
    "tremolo": [(38, at, at + 240, 89) for at in range(0, 1920, 240)],
}


@pytest.mark.parametrize("name", DRUM_TECHNIQUES)
def test_drums_play_each_technique(name: str) -> None:
    out = drums(TECHNIQUES)
    midi = drum_file(out)
    assert in_bar(midi, list(DRUM_TECHNIQUES).index(name)) == DRUMS[name]
    assert {n.channel for n in midi.notes} == {9}
    assert out.changes == ()
    assert out.decisions == {}


@pytest.mark.parametrize("kit", [str(kit.ref) for kit in built_in_maps()])
def test_every_built_in_kit_plays_the_drums_or_asks(kit: str) -> None:
    out = drums(TECHNIQUES, kit)
    assert out == drums(TECHNIQUES, kit)
    report = out.drums[1]
    assert report.written + report.waiting == report.notes == 19
    if not out.decisions:
        assert len(drum_file(out).notes) == report.notes
        return
    assert out.files == {}
    picks = {str(asked.details["source"]): "drop" for asked in out.decisions[1]}
    again = drums(TECHNIQUES, kit, substitutions=picks)
    assert again == drums(TECHNIQUES, kit, substitutions=picks)
    assert again.decisions == {}
    assert len(drum_file(again).notes) == report.written


@pytest.mark.parametrize("kit", [str(kit.ref) for kit in built_in_maps()])
def test_every_built_in_kit_plays_each_of_its_notes_once_at_a_time(kit: str) -> None:
    """On every drum Guitar Pro has, all struck at once and then one by one."""
    every = [drum(number) for number in DRUM_KIT if number is not None]
    read = drum_bars(
        (beat("Half", *every), beat("Half")), *((beat("Whole", hit),) for hit in every)
    )
    asked = drums(read, kit).decisions[0]
    sources = [each.details["source"] for each in asked if each.kind == "conversion"]
    # The numbers of Guitar Pro's kit that its map has no name for.
    unnamed = {m for m in DRUM_KIT if m is not None and not find_kit("guitar-pro").read(m, 89, 9)}
    answers = {
        "unmapped": dict.fromkeys(unnamed, "drop"),
        "substitutions": dict.fromkeys(sources, "drop"),
    }
    midi = drum_file(drums(read, kit, **answers))
    well_formed(midi)
    assert {n.pitch for n in midi.notes if n.start < BAR} == {n.pitch for n in midi.notes}


@pytest.mark.parametrize("bpm", [60, 180])
@pytest.mark.parametrize("grace", ["OnBeat", "BeforeBeat"])
@pytest.mark.parametrize("count", [1, 3])
def test_re_perform_reads_a_converted_flam_as_graces_of_its_main_hit(
    bpm: float, grace: Any, count: int
) -> None:
    """25 ms apart and before it, in their order, with the main hit on its beat."""
    graces = [beat("32nd", drum(SNARE), grace_notes=grace)] * count
    hits = (beat("Quarter", drum(36)), *graces, beat("Quarter", drum(SNARE)), beat("Half"))
    midi = drum_file(drums(song(track("Drums", "drumKit", (0,) * 6, (bar(*hits),)), bpm=bpm)))
    *early, main = [n for n in midi.notes if n.pitch == SNARE]
    assert main.start == 960
    tempos = tempo_map(midi)
    gaps = [tempos.tick_to_ms(main.start) - tempos.tick_to_ms(n.start) for n in early]
    assert gaps == pytest.approx([25 * (count - place) for place in range(count)], abs=0.5)
    score = normalize(midi, find_kit("guitar-pro")).score
    (struck,) = [n for n in score.notes if n.source == main]
    assert [n.source for n in score.graces(struck)] == early


@pytest.mark.parametrize(
    ("dynamic", "ghost", "normal"),
    [
        *(("PPP", 14, 25), ("PP", 22, 38), ("P", 29, 51), ("MP", 37, 64)),
        *(("MF", 44, 76), ("F", 51, 89), ("FF", 58, 102), ("FFF", 65, 114)),
    ],
)
def test_re_perform_reads_converted_ghosts_as_soft_and_the_backbeat_as_normal(
    dynamic: str, ghost: int, normal: int
) -> None:
    """A backbeat on 2 and 4 with six ghosts around it, so the ghosts outnumber it."""
    kinds = ("Normal", "Normal", None, "Normal", "Normal", "Normal", None, "Normal")
    snares = (beat("Eighth", drum(SNARE, anti_accent=kind), dynamic=dynamic) for kind in kinds)
    read = song(track("Drums", "drumKit", (0,) * 6, (bar(*snares),) * 4))
    score = normalize(drum_file(drums(read)), find_kit("guitar-pro")).score
    found = {(n.source.velocity, n.hit_type) for n in score.notes}
    assert found == {(ghost, "soft"), (normal, "normal")}


def test_a_drum_s_grace_before_the_song_s_first_beat_is_listed() -> None:
    flam = beat("32nd", drum(SNARE), grace_notes="BeforeBeat"), beat("Whole", drum(SNARE))
    out = drums(song(track("Drums", "drumKit", (0,) * 6, (bar(*flam),))))
    assert in_bar(drum_file(out), 0) == [(SNARE, 0, BAR, 89)]
    assert [change.what for change in out.changes] == [module.NO_FLAM]


def drum_bars(*bars: Voice) -> Song:
    return song(track("Drums", "drumKit", (0,) * 6, [bar(*beats) for beats in bars]))


def listed(out: module.Converted) -> list[tuple[str, tuple[int, ...]]]:
    return [(change.what, change.bars) for change in out.changes]


SECOND_SNARE, REVERSE_CYMBAL = 40, 30
"""Guitar Pro's drums that General MIDI plays with the snare's note, and that no map names."""


def test_drums_a_kit_plays_with_one_note_are_one_when_struck_at_once() -> None:
    soft = drum(SNARE, anti_accent="Normal")
    read = drum_bars(
        (beat("Whole", drum(SECOND_SNARE)),),
        (
            beat("Half", soft, drum(SECOND_SNARE), drum(36)),
            beat("Half", drum(SECOND_SNARE, accent=8), soft),
        ),
    )
    out = drums(read, "gm")
    midi = drum_file(out)
    assert in_bar(midi, 1) == [(36, 0, 1920, 89), (38, 0, 1920, 89), (38, 1920, BAR, 102)]
    assert listed(out) == [(module.MET, (1,))]
    # Guitar Pro's own kit has a note for each.
    assert len(drum_file(drums(read)).notes) == 6


def test_a_drum_ends_where_another_on_its_note_is_struck() -> None:
    read = drum_bars((beat("Whole", drum(SNARE)),))
    first = read.tracks[0].staves[0].bars[0].voices[0]
    later = beat("Half"), beat("Quarter", drum(SECOND_SNARE)), beat("Quarter")
    both = Staff(tuning=(0,) * 6, bars=(Bar(voices=(first, later, None, None)),))
    drummer = read.tracks[0].model_copy(update={"staves": (both,)})
    out = drums(read.model_copy(update={"tracks": (drummer,)}), "gm")
    assert in_bar(drum_file(out), 0) == [(38, 0, 1920, 89), (38, 1920, 2880, 89)]
    assert out.changes == ()


def test_a_drum_played_as_another_or_left_out_is_listed_by_bar() -> None:
    cymbals = beat("Quarter", drum(CHOKED_CRASH)), beat("Quarter", drum(REVERSE_CYMBAL))
    hits = beat("Half", drum(SNARE)), *cymbals
    read = drum_bars((beat("Whole", drum(SNARE)),), hits, hits)
    asked = drums(read, "gm")
    assert asked.files == {}
    (unnamed, choke) = asked.decisions[0]
    assert (unnamed.kind, unnamed.answer_with) == ("unmapped_notes", ("unmapped",))
    assert "map" not in unnamed.message
    assert choke.details["source"] == "crash.1.choke"
    played = {"crash.1.choke": "crash.1.hit"}
    out = drums(read, "gm", unmapped={REVERSE_CYMBAL: "drop"}, substitutions=played)
    assert listed(out) == [
        ("Drum sound 30 is left out", (1, 2)),
        ("crash.1.choke is played as crash.1.hit", (1, 2)),
    ]
    dropped = {"crash.1.choke": "drop"}
    again = drums(read, "gm", unmapped={REVERSE_CYMBAL: "crash.2.hit"}, substitutions=dropped)
    assert listed(again) == [("crash.1.choke is left out", (1, 2))]
    assert len(drum_file(again).notes) == 5


def test_an_answer_the_drums_do_not_fit_is_an_error() -> None:
    with pytest.raises(AnswerError):
        drums(TECHNIQUES, substitutions={"tom.1": "drop"})


def test_a_tied_drum_is_struck_once_and_one_with_no_number_is_listed() -> None:
    tied = beat("Half", drum(38, tie_origin=True)), beat("Half", drum(38, tie_destination=True))
    read = song(track("Drums", "drumKit", (0,) * 6, (bar(*tied),)))
    assert len(drum_file(drums(read)).notes) == 1
    nothing = read.tracks[0].model_copy(update={"articulations": (None,)})
    out = drums(read.model_copy(update={"tracks": (nothing,)}))
    assert drum_file(out).notes == ()
    assert [change.what for change in out.changes] == [module.NO_DRUM]


# Odin III

ODIN = guitars()["odin-iii"]
HALF = [(0, 1920)]
"""Held for a half note."""
KEYS: dict[str, tuple[int | None, list[tuple[int, int]], str | None]] = {
    "palm mute": (28, [(0, BAR)], None),
    "dead note": (33, [(0, BAR)], None),
    "hammer-on": (13, [(840, 1920)], None),
    "pull-off": (14, [(840, 1920)], None),
    "tapping": (None, [], "no other pitch before"),
    "left-hand tapping": (None, [], "no other pitch before"),
    "legato slide": (18, [(840, 1920)], None),
    "shift slide": (7, [(960, 1920)], None),
    "slide in from below": (3, HALF, None),
    "slide in from above": (2, HALF, None),
    "pick scrape down": (19, HALF, None),
    "pick scrape up": (19, HALF, None),
    "natural harmonic": (21, HALF, None),
    "artificial harmonic": (22, HALF, None),
    "pinch harmonic": (22, HALF, None),
    "tap harmonic": (22, HALF, None),
    "semi harmonic": (22, HALF, None),
    "feedback harmonic": (23, HALF, None),
    "tremolo picking at each speed": (20, [(1920, 2880)], None),
    "slap": (11, HALF, None),
    "pop": (9, HALF, None),
    "rasgueado": (None, [], "rasgueado"),
    "wah open, closed": (None, [], "wah"),
    "golpe finger, thumb": (None, [], "golpe"),
    "fade in, fade out, volume swell": (None, [], "fade"),
}
"""The key held in each bar, from when to when, and what is listed. A bar that isn't here holds
none and lists nothing, or has a test of its own below."""
OWN_KEYS = {"pick stroke down, up", "trill"}
OWN_NOTES = {
    *("hammer-on", "pull-off", "legato slide", "trill", "natural harmonic"),
    "tremolo picking at each speed",
}
"""The bars that plain MIDI plays otherwise. Each has a test below."""


def through_odin(read: Song) -> tuple[Played, Played, list[str]]:
    """The first track's keyswitches and its notes, from the start of the song, and what was
    listed."""
    out = to_midi(read, {0: ODIN})
    notes = [(n.pitch, n.start, n.end, n.velocity) for n in parse_midi(out.files[0]).notes]
    keys = [n for n in notes if n[0] < ODIN.lowest]
    played = [n for n in notes if ODIN.lowest <= n[0] <= ODIN.highest]
    return keys, played, [change.what for change in out.changes]


@pytest.fixture(scope="module")
def odin() -> tuple[MidiSong, tuple[Change, ...]]:
    out = to_midi(TECHNIQUES, {0: ODIN})
    return parse_midi(out.files[0]), out.changes


@pytest.mark.parametrize("name", GUITAR_TECHNIQUES)
def test_odin_iii_holds_each_technique_s_key(
    name: str, odin: tuple[MidiSong, tuple[Change, ...]]
) -> None:
    midi, changes = odin
    number = list(GUITAR_TECHNIQUES).index(name)
    line = number * BAR
    held = [
        (n.pitch, n.start - line, n.end - line, n.velocity)
        for n in midi.notes
        if n.pitch < ODIN.lowest and line <= n.start < line + BAR
    ]
    key, spans, listed = KEYS.get(name, (None, [], None))
    if name not in OWN_KEYS:
        assert held == [(key, start, end, 100) for start, end in spans]
    said = [change.what for change in changes if number in change.bars]
    assert len(said) == (listed is not None)
    assert all(listed is not None and listed in what for what in said)


@pytest.mark.parametrize("name", sorted(GUITAR_TECHNIQUES.keys() - OWN_NOTES))
def test_odin_iii_plays_the_notes_of_plain_midi_an_octave_up_with_their_strings(
    name: str,
    techniques: tuple[MidiSong, tuple[Change, ...]],
    odin: tuple[MidiSong, tuple[Change, ...]],
) -> None:
    """Within its velocities, and a pinched harmonic at the fretted pitch. Each note has the key
    of its string, 108 for the highest, which is held with it."""
    number = list(GUITAR_TECHNIQUES).index(name)
    played = in_bar(odin[0], number)
    notes = [n for n in played if ODIN.lowest <= n[0] <= ODIN.highest]
    down = 12 if name.endswith("harmonic") else 0
    assert notes == [
        (pitch + 12 - down, start, end, min(max(velocity, 35), 126))
        for pitch, start, end, velocity in in_bar(techniques[0], number)
    ]
    keys = [n for n in played if n[0] > ODIN.highest]
    assert [n[1:] for n in keys] == [(*n[1:3], 100) for n in notes]
    frets = [pitch - 12 - GUITAR[n[0] - 103] for (pitch, *_), n in zip(notes, keys, strict=True)]
    assert all(0 <= fret <= 9 for fret in frets)


def test_a_pick_stroke_has_its_key(odin: tuple[MidiSong, tuple[Change, ...]]) -> None:
    played = in_bar(odin[0], list(GUITAR_TECHNIQUES).index("pick stroke down, up"))
    assert [n[:3] for n in played if n[0] < ODIN.lowest] == [(25, 0, 1920), (26, 1920, BAR)]


def test_odin_iii_picks_the_fastest_tremolo_itself() -> None:
    picked = [beat("Quarter", note(2, 7), tremolo=speed) for speed in ("1/4", "1/8")]
    keys, played, _ = through_odin(guitar(*picked, beat("Half")))
    assert keys == [(20, 960, 1920, 100)]
    assert [n[1] for n in played] == [0, 240, 480, 720, 960]


@pytest.mark.parametrize(
    ("technique", "key"), [({"palm_muted": True}, 28), ({"muted": True}, 33), ({"slide": 64}, 19)]
)
def test_the_fastest_tremolo_is_written_out_under_another_key(
    technique: dict[str, Any], key: int
) -> None:
    picked = beat("Quarter", note(2, 7, **technique), tremolo="1/8")
    keys, played, said = through_odin(guitar(picked, beat("Half")))
    assert keys == [(key, 0, 960, 100)]
    assert [n[1:3] for n in played] == [(120 * i, 120 * i + 120) for i in range(8)]
    assert said == []


def test_the_fastest_tremolo_is_written_out_where_another_note_is_struck_or_tied_on() -> None:
    """Its keyswitch would end with the first one, and go on under the second."""
    picked = beat("Half", note(4, 5), tremolo="1/8")
    other = (beat("Quarter"), beat("Quarter", note(0, 3)))
    read = song(
        track("Guitar", "electricGuitar", GUITAR, (Bar(voices=((picked,), other, None, None)),))
    )
    keys, played, said = through_odin(read)
    assert keys == []
    assert [n[1] for n in played if n[0] == 76] == [120 * i for i in range(16)]
    assert said == []
    tied = beat("Half", note(4, 5, tie_destination=True))
    keys, played, said = through_odin(guitar(picked, tied))
    assert keys == []
    assert [n[1:3] for n in played[-2:]] == [(1680, 1800), (1800, BAR)]
    assert said == []


@pytest.mark.parametrize(
    ("technique", "stroke"),
    [
        *(({"slide": 64}, None), ({"muted": True}, None), ({"palm_muted": True}, None)),
        *(({"tapped": True}, None), ({"left_hand_tapped": True}, None)),
        *(({"hopo_destination": True}, None), ({}, "Down")),
    ],
)
def test_a_technique_that_starts_on_a_tied_note_is_listed(
    technique: dict[str, Any], stroke: str | None
) -> None:
    """A keyswitch does nothing to a note that already sounds. One the note has from its start
    goes on."""
    before = beat("Quarter", note(2, 5))
    tied = beat("Half", note(2, 7, tie_destination=True, **technique), pick_stroke=stroke)
    plainly = beat("Quarter", note(2, 7, tie_origin=True))
    alike = beat("Quarter", note(2, 7, tie_origin=True, **technique), pick_stroke=stroke)
    for first, listed in ((plainly, [module.TIED_TECHNIQUE]), (alike, [])):
        _, played, said = through_odin(guitar(before, first, tied))
        assert played[-1][1:3] == (960, BAR)
        assert said == listed


def test_a_slide_into_a_tied_note_is_listed() -> None:
    for slide in (0, 16):
        tied = beat("Half", note(2, 7, tie_destination=True, slide=16))
        first = beat("Half", note(2, 7, tie_origin=True, slide=slide))
        assert through_odin(guitar(first, tied))[2] == [module.TIED_TECHNIQUE]


def test_a_note_hammered_onto_its_own_pitch_is_picked_and_listed() -> None:
    hammered = beat("Half", note(2, 5, hopo_destination=True))
    keys, played, said = through_odin(guitar(beat("Half", note(2, 5, hopo_origin=True)), hammered))
    assert keys == []
    assert [n[1:3] for n in played] == [(0, 1920), (1920, BAR)]
    assert said == [module.NO_ORIGIN]


@pytest.mark.parametrize(
    ("first", "second", "key"),
    [
        ({"hopo_origin": True}, {"hopo_destination": True}, 13),
        ({}, {"tapped": True}, 13),
        ({"slide": 2}, {}, 18),
    ],
)
def test_a_slurred_note_is_struck_while_the_one_before_still_sounds(
    first: dict[str, Any], second: dict[str, Any], key: int
) -> None:
    """Odin III picks the second note when the two only touch. A note a 64th long has half of it
    to sound on into."""
    for value, overlap in (("Quarter", 240), ("64th", 30)):
        read = guitar(
            beat("Quarter", note(2, 5, **first)), beat(value, note(2, 7, **second)), beat("Half")
        )
        keys, played, said = through_odin(read)
        assert played[0][:3] == (67, 0, 960 + overlap)
        assert played[1][1] == 960
        assert [(n[0], n[1]) for n in keys] == [(key, 840)]
        assert said == []


def test_a_slur_s_key_is_never_held_under_the_note_before_it_from_its_start() -> None:
    """It would change that one too."""
    run = [note(2, 5), note(2, 7, hopo_destination=True), note(2, 5, hopo_destination=True)]
    keys, played, _ = through_odin(guitar(*(beat("64th", n) for n in run), beat("Half")))
    assert [n[:3] for n in keys] == [(13, 30, 90), (14, 90, 180)]
    assert [n[1:3] for n in played] == [(0, 90), (60, 150), (120, 180)]


def test_a_trill_is_hammered_on_and_pulled_off() -> None:
    keys, played, said = through_odin(guitar(beat("Eighth", note(2, 7, trill=59)), beat("Half")))
    assert [n[:3] for n in played] == [(69, 0, 180), (71, 120, 300), (69, 240, 420), (71, 360, 480)]
    assert [n[:3] for n in keys] == [(13, 60, 180), (14, 180, 300), (13, 300, 480)]
    assert said == []


def test_a_slide_in_comes_before_the_legato_slide_out_of_the_same_note() -> None:
    read = guitar(beat("Quarter", note(2, 5, slide=16 + 2)), beat("Quarter", note(2, 7)))
    keys, _, said = through_odin(read)
    assert [n[:3] for n in keys] == [(3, 0, 840), (18, 840, 1920)]
    assert said == []


@pytest.mark.parametrize(("place", "sounds"), [(2.4, 36), (3.2, 31), (5, 24), (12, 12)])
def test_a_natural_harmonic_is_sent_an_octave_under_where_it_sounds(
    place: float, sounds: int
) -> None:
    natural = note(2, round(place), harmonic=True, harmonic_type="Natural", harmonic_fret=place)
    keys, played, _ = through_odin(guitar(beat("Whole", natural)))
    assert [n[0] for n in keys] == [21]
    assert [n[0] for n in played] == [GUITAR[2] + sounds + 12 - 12]


def test_only_a_pinch_harmonic_is_as_loud_as_the_velocity_that_plays_one() -> None:
    pinched = {"harmonic": True, "harmonic_type": "Pinch", "harmonic_fret": 12}
    for technique, velocity in (({}, 126), (pinched, 127)):
        read = guitar(beat("Whole", note(2, 5, accent=8, **technique), dynamic="FFF"))
        assert [n[3] for n in through_odin(read)[1]] == [velocity]


@pytest.mark.parametrize("name", WHEEL)
def test_odin_iii_s_wheel_is_plain_midi_s_but_for_the_slides_with_a_key(
    name: str,
    techniques: tuple[MidiSong, tuple[Change, ...]],
    odin: tuple[MidiSong, tuple[Change, ...]],
) -> None:
    line = list(GUITAR_TECHNIQUES).index(name) * BAR
    for tick in range(line, line + 1920, 20):
        expected = 0 if name.startswith("slide in") else wheel_at(techniques[0], tick)
        assert wheel_at(odin[0], tick) == expected
    assert all(event.status & 0xF0 != 0xB0 for event in odin[0].events)


@pytest.mark.parametrize(
    ("technique", "key"),
    [
        ({"palm_muted": True}, {"Down": 28, "Up": 29}),
        ({"muted": True}, {"Down": 34, "Up": 35}),
    ],
)
def test_a_mute_s_key_has_its_stroke(technique: dict[str, Any], key: dict[str, int]) -> None:
    for stroke, held in key.items():
        keys, _, said = through_odin(
            guitar(beat("Whole", note(2, 7, **technique), pick_stroke=stroke))
        )
        assert [n[0] for n in keys] == [held]
        assert said == []


@pytest.mark.parametrize(("slide", "slow", "fast"), [(4, 1, 5), (8, 0, 4), (16, 3, 7), (32, 2, 6)])
def test_a_slide_in_or_out_has_its_key_from_the_note_s_start(
    slide: int, slow: int, fast: int
) -> None:
    """The slow one from a quarter note up."""
    for value, end, key in (("Quarter", 960, slow), ("Eighth", 480, fast)):
        read = guitar(beat(value, note(2, 7, slide=slide)), beat("Half"))
        keys, _, said = through_odin(read)
        assert keys == [(key, 0, end, 100)]
        assert said == []


@pytest.mark.parametrize(("slide", "key", "way"), [(4, 1, -1), (8, 0, 1)])
def test_a_note_longer_than_a_quarter_slides_out_on_the_wheel(
    slide: int, key: int, way: int
) -> None:
    """Its ties count. A key would slide from its start, and does nothing to a note that sounds."""
    tied = note(2, 7, tie_destination=True, slide=slide)
    for value, half in (("Eighth", 480), ("Quarter", 960)):
        read = guitar(beat(value, note(2, 7, tie_origin=True)), beat(value, tied), beat("Half"))
        keys, played, said = through_odin(read)
        assert [n[:3] for n in played] == [(69, 0, 2 * half)]
        midi = parse_midi(to_midi(read, {0: ODIN}).files[0])
        wheel = [wheel_at(midi, tick) for tick in (0, half + half * 3 // 4, 2 * half - 1, BAR)]
        if value == "Eighth":
            assert [n[:3] for n in keys] == [(key, 0, 960)]
            assert wheel == [0] * 4
        else:
            assert keys == []
            assert wheel == [0, 0, pytest.approx(2 * way, abs=0.2), 0]
        assert said == []


def test_a_long_slide_out_past_the_wheel_s_range_or_beside_another_note_is_listed() -> None:
    bent = note(2, 7, slide=8, bend=curve(0, 0, 50, 25, 25, 100, 50))
    for notes, listed in (
        ((bent,), module.WIDE_BEND),
        ((note(2, 7, slide=4), note(3, 5)), module.SHARED_WHEEL),
    ):
        assert through_odin(guitar(beat("Whole", *notes)))[2] == [listed]


@pytest.mark.parametrize(("fret", "key"), [(9, 7), (3, 6)])
def test_a_shift_slide_is_the_next_note_slid_into_from_the_first_one_s_side(
    fret: int, key: int
) -> None:
    first = beat("Quarter", note(2, 5, slide=1))
    keys, played, said = through_odin(guitar(first, beat("Quarter", note(2, fret)), beat("Half")))
    assert keys == [(key, 960, 1920, 100)]
    assert [n[1:3] for n in played] == [(0, 960), (960, 1920)]
    assert said == []
    muted = beat("Quarter", note(2, fret, palm_muted=True))
    keys, _, said = through_odin(guitar(first, muted, beat("Half")))
    assert [n[0] for n in keys] == [28]
    assert said == [module.SHIFT_SLIDE]


def test_keys_come_before_their_notes_and_are_let_go_before_the_next_without_them() -> None:
    """At one tick: what ends, the keyswitch, then each string's key and its note, from the lowest
    string up."""
    muted = beat("Quarter", note(0, 0, palm_muted=True), note(1, 2, palm_muted=True))
    read = guitar(
        beat("Quarter"), muted, beat("Quarter", note(1, 0)), beat("Quarter", note(0, 0, muted=True))
    )
    (timed,) = messages(to_midi(read, {0: ODIN}).files[0])
    sounds = [(tick, raw[0] & 0xF0, raw[1]) for tick, raw in timed if raw[0] < 0xF0]
    struck = [(tick, pitch) for tick, kind, pitch in sounds if kind == 0x90]
    assert struck == [
        *((960, 28), (960, 103), (960, 52), (960, 104), (960, 59)),
        *((1920, 104), (1920, 57)),
        *((2880, 33), (2880, 103), (2880, 52)),
    ]
    # 0x80, a note's end, is before 0x90 at each tick, and nothing is left to sound on.
    assert [n[:2] for n in sounds] == sorted(n[:2] for n in sounds)
    ended = [
        (tick, {p for at, kind, p in sounds if (at, kind) == (tick, 0x80)})
        for tick in (1920, 2880, BAR)
    ]
    assert ended == [(1920, {28, 52, 59, 103, 104}), (2880, {57, 104}), (BAR, {33, 52, 103})]


def test_a_key_changes_no_strike_of_a_tremolo_beside_its_note() -> None:
    """The tremolo's second beat is struck with the muted note, then once more without it."""
    picked = (beat("Half", note(4, 5), tremolo="1/2"), beat("Half"))
    muted = (beat("Quarter"), beat("Quarter", *[note(s, 3, palm_muted=True) for s in (0, 1)]))
    read = song(
        track("Guitar", "electricGuitar", GUITAR, (Bar(voices=(picked, muted, None, None)),))
    )
    keys, played, said = through_odin(read)
    assert [n[1] for n in played if n[0] == 76] == [0, 480, 960, 1440]
    assert keys == [(28, 960, 1440, 100)]
    assert said == [module.ONE_KEY]


def test_only_the_first_strike_of_a_tremolo_slides_in_and_only_the_last_slides_out() -> None:
    picked = beat("Quarter", note(2, 5, slide=16 + 4), tremolo="1/4")
    keys, played, said = through_odin(guitar(picked, beat("Half")))
    assert [n[1] for n in played] == [0, 240, 480, 720]
    assert [n[:3] for n in keys] == [(3, 0, 240), (1, 720, 960)]
    assert said == []


def test_notes_that_ask_for_two_techniques_play_one_and_are_listed() -> None:
    _, _, said = through_odin(guitar(beat("Quarter", note(2, 7, slide=16 + 4))))
    assert said == [module.ONE_TECHNIQUE]
    dead = [note(string, 0, muted=True) for string in (0, 1)]
    keys, _, said = through_odin(guitar(beat("Whole", *dead, note(2, 2))))
    assert [n[0] for n in keys] == [33]
    assert said == [module.ONE_KEY]


@pytest.mark.parametrize(("pitch", "plays"), [(23, False), (24, True), (88, True), (89, False)])
def test_a_note_odin_iii_would_take_for_a_key_is_refused_by_bar(pitch: int, plays: bool) -> None:
    """Its keyswitches are up to 35 and its string keys from 101, an octave above the pitch."""
    read = guitar(then=(bar(beat("Whole", note(0, 0, (pitch,)))),))
    if plays:
        assert through_odin(read)[1] == [(pitch + 12, BAR, 2 * BAR, 89)]
        return
    out = to_midi(read.model_copy(update={"tracks": read.tracks * 2}), {0: "plain", 1: ODIN})
    assert out.refused.keys() == {1}
    assert "Odin III can't play a note in bar 2 of Guitar" in out.refused[1]
    assert out.files.keys() == {0}


@pytest.mark.parametrize(
    ("strings", "pitch", "said"),
    [
        (6, 34, None),
        (6, 33, "Odin III plays nothing under note 46 with 6 strings: set it to 7 or 8 strings"),
        (7, 29, None),
        (7, 28, "Odin III plays nothing under note 41 with 7 strings: set it to 8 strings"),
        (8, 24, None),
        (4, 33, "Odin III plays nothing under note 46 with 6 strings: set it to 7 or 8 strings"),
    ],
)
def test_a_note_under_the_lowest_of_its_string_count_stays_and_is_listed(
    strings: int, pitch: int, said: str | None
) -> None:
    """Odin III's lowest note is 46 with six strings, 41 with seven and 36 with eight, whatever
    the tuning, so a lower note sounds only with more strings. A track of fewer than six is played
    on six."""
    tuning = tuple(range(pitch, pitch + 5 * strings, 5))
    read = song(track("Guitar", "electricGuitar", tuning, [bar(beat("Whole", note(0, 0, tuning)))]))
    out = to_midi(read, {0: ODIN})
    played = parse_midi(out.files[0]).notes
    assert [n.pitch for n in played if ODIN.lowest <= n.pitch <= ODIN.highest] == [pitch + 12]
    expected = [] if said is None else [(f"{said} for this track", 0, (0,))]
    assert [(c.what, c.track, c.bars) for c in out.changes] == expected


def _moved(note: Note) -> Note:
    """With its pitches moved to ones that Odin III plays."""
    # A natural harmonic is sent up to two octaves above its open string.
    natural = note.harmonic and note.harmonic_type in (None, "Natural")
    moved = {"midi": 24 + note.midi % (41 if natural else 65)}
    if natural:
        moved["fret"] = 0
    if note.trill is not None:
        moved["trill"] = 24 + note.trill % 65
    return note.model_copy(update=moved)


def _in_reach(read: Song) -> Song:
    def voice(beats: Voice | None) -> Voice | None:
        return beats and tuple(
            b.model_copy(update={"notes": tuple(map(_moved, b.notes))}) for b in beats
        )

    def staff(each: Staff) -> Staff:
        bars = (b.model_copy(update={"voices": tuple(map(voice, b.voices))}) for b in each.bars)
        return each.model_copy(update={"bars": tuple(bars)})

    tracks = (t.model_copy(update={"staves": tuple(map(staff, t.staves))}) for t in read.tracks)
    return read.model_copy(update={"tracks": tuple(tracks)})


@given(read=songs(), reach=st.sampled_from((True, True, True, False)))
def test_no_note_odin_iii_plays_is_a_key_or_changes_its_technique(read: Song, reach: bool) -> None:
    """Most songs are in its reach, and then none is refused."""
    read = _in_reach(read) if reach else read
    for index in range(len(read.tracks)):
        with contextlib.nullcontext() if reach else contextlib.suppress(GpFileError):
            out = to_midi(read, {index: ODIN})
            assert out == to_midi(read, {index: ODIN})
            assert out.files.keys() ^ out.refused.keys() == {index}
            assert not (reach and out.refused)
            if out.refused:
                continue
            midi = parse_midi(out.files[index])
            well_formed(midi)
            keys = {*(key for _, key in _keys()), *ODIN.strings}
            pinched = any(
                n.harmonic_type not in (None, "Natural")
                for s in read.tracks[index].staves
                for v in _voices(s.bars)
                for b in v
                for n in b.notes
            )
            for n in midi.notes:
                assert (n.pitch in keys and n.velocity == 100) or (
                    36 <= n.pitch <= 100 and 35 <= n.velocity <= 126 + pinched
                )
            # One keyswitch at a time, each pressed as a note is struck. Only a slur's comes
            # before, in a time when nothing is.
            struck = sorted({n.start for n in midi.notes if n.pitch >= ODIN.lowest})
            held = [n for n in midi.notes if n.pitch < ODIN.lowest]
            assert all(a.end <= b.start for a, b in pairwise(held))
            slurs = (ODIN.keys.hammer_on, ODIN.keys.pull_off, ODIN.keys.legato_slide)
            for n in held:
                first = struck[bisect_left(struck, n.start)]
                assert first < n.end
                assert first == n.start or (n.pitch in slurs and first - n.start <= 120)


def _keys() -> list[tuple[str, int]]:
    """Every key in the guitar's data."""
    return [
        (name, key)
        for name, value in ODIN.keys.model_dump().items()
        for key in (value if isinstance(value, tuple) else (value,))
    ]


def test_no_two_techniques_share_a_key() -> None:
    keys = _keys()
    assert len({key for _, key in keys}) == len(keys)
    assert all(key < ODIN.lowest for _, key in keys)
    assert all(key > ODIN.highest for key in ODIN.strings)


# The choices, and what MIDI can't hold


def test_a_track_with_no_choice_is_skipped() -> None:
    assert to_midi(TECHNIQUES, {}).files == {}
    assert to_midi(TECHNIQUES, {0: "plain"}).files.keys() == {0}


@pytest.mark.parametrize(
    "choices",
    [{2: "plain"}, {-1: "plain"}, {1: "plain"}, {1: ODIN}, {0: Drums(kit=find_kit("guitar-pro"))}],
)
def test_a_choice_that_fits_no_track_is_an_error(choices: Mapping[int, Choice]) -> None:
    with pytest.raises(ValueError, match="track"):
        to_midi(TECHNIQUES, choices)


@pytest.mark.parametrize("time", [(4, 3), (4, 128)])
def test_a_time_signature_midi_cannot_hold_is_refused(time: tuple[int, int]) -> None:
    read = with_bars(guitar(beat("Whole", note(0, 0))), MasterBar(time=time))
    with pytest.raises(GpFileError, match="bar 1 is in"):
        to_midi(read, {0: "plain"})


def test_a_song_too_long_for_midi_is_refused() -> None:
    bars = 600
    read = with_bars(guitar(then=(bar(),) * (bars - 1)), *(MasterBar(time=(128, 1)),) * bars)
    with pytest.raises(GpFileError, match="too long"):
        to_midi(read, {0: "plain"})


def well_formed(midi: MidiSong) -> None:
    """No pitch sounds twice at once, every note ends by the song's end, and the wheel is back."""
    sounding: dict[tuple[int, int], int] = {}
    for n in midi.notes:
        assert sounding.get((n.channel, n.pitch), 0) <= n.start < n.end
        sounding[n.channel, n.pitch] = n.end
    assert all(n.end <= midi.track_ends[0] + 1 for n in midi.notes)
    assert wheel_at(midi, midi.track_ends[0]) == 0


@given(read=songs())
def test_any_song_gives_the_same_whole_files_each_time(read: Song) -> None:
    choices: dict[int, Literal["plain"]] = dict.fromkeys(range(len(read.tracks)), "plain")
    out = to_midi(read, choices)
    assert out == to_midi(read, choices)
    for index, file in out.files.items():
        midi = parse_midi(file)
        well_formed(midi)
        struck = any(b.notes for s in read.tracks[index].staves for v in _voices(s.bars) for b in v)
        assert struck or midi.notes == ()


def _voices(bars: tuple[Bar, ...]) -> list[tuple[Beat, ...]]:
    return [voice for each in bars for voice in each.voices if voice is not None]


@pytest.mark.private
def test_real_files_become_midi() -> None:
    """Every track, the electric guitars through Odin III, and every file ends together."""
    files = sorted(PRIVATE_GP.glob("*.gp"))
    if not files:
        pytest.skip("no .gp files in private/gp/")
    players: dict[str, Choice] = {
        "drumKit": Drums(kit=find_kit("guitar-pro")),
        "electricGuitar": ODIN,
    }
    for place, path in enumerate(files):
        read, _ = read_gp(path.read_bytes())
        choices: dict[int, Choice] = {
            index: players.get(each.instrument, "plain") for index, each in enumerate(read.tracks)
        }
        out = to_midi(read, choices)
        assert out == to_midi(read, choices), f"file {place}"
        assert out.files.keys() | out.decisions.keys() == choices.keys(), f"file {place}"
        songs_made = [parse_midi(file) for file in out.files.values()]
        assert len({midi.track_ends for midi in songs_made}) == 1, f"file {place}"
        for midi in songs_made:
            well_formed(midi)
