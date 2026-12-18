"""A Guitar Pro song as MIDI files, one for each track (section 4 of
`docs/plans/2026-12-17-guitar-pro.md`).

Every file starts at bar 1 and has the song's tempo map, time signatures and sections. A bar lasts
its time signature whatever its beats add up to, which keeps the tracks together. A technique the
instrument has no equal for is listed by its track and bars, never dropped in silence.

Nothing is drawn at random, so the same song and the same choices give the same bytes.
"""

import math
import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from fractions import Fraction
from itertools import accumulate, pairwise, zip_longest
from typing import Literal

import numpy as np

from human_o_matic.analyze.sections import META_MARKER
from human_o_matic.decisions import DecisionRequest
from human_o_matic.guitarpro.gpif import (
    MAX_STRINGS,
    Beat,
    Curve,
    GpFileError,
    MasterBar,
    Note,
    Rhythm,
    Song,
    Staff,
)
from human_o_matic.guitarpro.guitars import Guitar
from human_o_matic.instruments.additions import FLAM_MS
from human_o_matic.maps.convert import DROP
from human_o_matic.maps.kit import DrumKit
from human_o_matic.maps.loader import find_kit
from human_o_matic.midi import io as midi
from human_o_matic.midi.tempo import (
    MAX_DENOMINATOR_EXPONENT,
    META_TEMPO,
    META_TIME_SIGNATURE,
    MICROSECONDS_PER_MINUTE,
    FloatArray,
    IntArray,
    TempoMap,
)
from human_o_matic.midi.tracks import META_TRACK_NAME
from human_o_matic.remap import RemapReport, remap

PPQ = midi.MIN_PPQ
MAX_TICK = 0x0FFFFFFF
"""The longest wait between two events a MIDI file can hold."""
MAX_NAME = 100
"""A track's or a section's name is cut here: each is written again in every file."""
DRUMS_KIT = "guitar-pro"
"""The map of the numbers a `.gp` file gives its drum sounds."""

PITCH_WHEEL = 0xE0

# How long, how loud and how far, where the file doesn't say. The dynamics, the trill, the grace
# notes and the staccato are Guitar Pro's own, measured in the MIDI file it exports. The rest are
# those alphaTab plays with, in its source as read on 2026-12-17, but where a line says not.
# Section 4 of the plan has a source for each.

DYNAMICS = {"PPP": 2, "PP": 3, "P": 4, "MP": 5, "MF": 6, "F": 7, "FF": 8, "FFF": 9}
"""In tenths of MIDI's loudest velocity. A ghost note is one softer, an accent one louder and a
heavy accent two. In plain MIDI a hammered or pulled note is one softer. Not alphaTab's: a hairpin
with no new dynamic after it ends one louder or softer."""
DRUM_GHOST = Fraction(51, 89)
"""A drum's ghost note keeps this much of its beat's velocity instead, at any dynamic under the
60% that Re-perform reads as a ghost (ADR 0187)."""
DEFAULT_TEMPO = 500_000
"""The microseconds of a quarter in a MIDI file that gives no tempo, which is 120 BPM."""
GRACE_TICKS = {1: PPQ // 8, 2: PPQ // 16}
"""How long each grace note is, by how many there are together: a 32nd, then a 64th. A drum's are
`FLAM_MS` apart."""
SHORTEST_GRACE = PPQ // 32
"""Each of three or more."""
TRILL_TICKS = PPQ // 8
"""Each note of a trill."""
BRUSH_LENGTH = "687935489"
"""The extended property with the ticks a brush or an arpeggio takes over all its strings."""
BRUSH_SHARE, ARPEGGIO_SHARE = Fraction(1, 4), Fraction(1)
"""Without one, it takes this share of its beat, divided by its number of notes."""
STACCATO, STACCATISSIMO = Fraction(1, 2), Fraction(1, 4)
"""How much of its length such a note keeps. The second is this app's: alphaTab keeps a third."""
SLIDE_SEMITONES = 3
"""How far a slide in or out with no note at its other end goes."""
SLIDE_SHARE = 0.25
"""How much of the note such a slide takes."""
GLIDE_SHARE = 0.5
"""Where in a note its slide to the next one starts."""
VIBRATO = {"Slight": (0.25, 360), "Wide": (0.5, 240)}
"""How far it goes each way in semitones, and the ticks of a wave."""
BAR_VIBRATO = {"Slight": (0.5, 480), "Wide": (1.0, 480)}
"""The same with the tremolo bar. The slight one's depth is halved here: alphaTab gives both 1."""

SLOW_SLIDE = PPQ
"""A guitar's slide in or out is its slow one from this length up. A longer note slides out on the
pitch wheel, as in plain MIDI: a keyswitch slides from the note's start, and does nothing to a note
that already sounds. The plan's."""
KEY_VELOCITY = 100
"""Of a keyswitch, which its velocity doesn't change."""
SLUR_EARLY = PPQ // 8
"""How long before its note the keyswitch of a slur is pressed, in the note it is slurred from, and
at most half of that one. Any other is pressed at its note's own tick."""
SLUR_OVERLAP = PPQ // 4
"""How far a note sounds on into the one that is hammered on, pulled off or slid to from it, and
at most half of that one. A guitar picks the second when the two only touch."""

WHEEL_RANGE = 2.0
"""The semitones the pitch wheel bends a guitar, and an instrument that is told no other range."""
WHEEL_TICKS = 20
"""How often a moving pitch wheel is written."""

SWING: Mapping[str | None, tuple[Fraction, Fraction]] = {
    "Triplet8th": (Fraction(1, 2), Fraction(2, 3)),
    "Dotted8th": (Fraction(1, 2), Fraction(3, 4)),
    "Scottish8th": (Fraction(1, 2), Fraction(1, 4)),
    "Triplet16th": (Fraction(1, 4), Fraction(2, 3)),
    "Dotted16th": (Fraction(1, 4), Fraction(3, 4)),
    "Scottish16th": (Fraction(1, 4), Fraction(1, 4)),
}
"""For each feel, the note it swings in quarters, and the share of a pair its first one takes."""
NOTE_VALUES = {
    "Long": Fraction(16),
    "DoubleWhole": Fraction(8),
    "Whole": Fraction(4),
    "Half": Fraction(2),
    "Quarter": Fraction(1),
    "Eighth": Fraction(1, 2),
    "16th": Fraction(1, 4),
    "32nd": Fraction(1, 8),
    "64th": Fraction(1, 16),
    "128th": Fraction(1, 32),
    "256th": Fraction(1, 64),
}
TEMPO_UNITS = {1: 0.5, 2: 1.0, 3: 1.5, 4: 2.0, 5: 3.0}
"""A tempo's beat, in quarters."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Drums:
    """A drum track played by a built-in kit, with the answers to what the kit couldn't place."""

    kit: DrumKit
    unmapped: Mapping[int, str] = field(default_factory=dict[int, str])
    substitutions: Mapping[str, str] = field(default_factory=dict[str, str])


type Choice = Drums | Guitar | Literal["plain"]
"""What plays a track. `plain` is MIDI for any instrument that isn't a drum kit."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Change:
    """Something in the song that a file plays otherwise, or not at all."""

    what: str
    """In plain words."""
    track: int | None
    """The track's index in the song, or None for every track."""
    bars: tuple[int, ...]
    """Counted from 0."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Converted:
    """The song's MIDI files, by the index of their track."""

    files: dict[int, bytes]
    """A drum track with open questions has none."""
    changes: tuple[Change, ...]
    drums: dict[int, RemapReport]
    """How each drum track's notes were placed in its kit, before those that met were made one."""
    decisions: dict[int, tuple[DecisionRequest, ...]]
    """What each drum track's kit can't play, asked as a remap asks it."""
    refused: dict[int, str]
    """Why each guitar track with a note its guitar can't play has no file."""


def to_midi(song: Song, choices: Mapping[int, Choice]) -> Converted:
    """The files of the tracks in `choices`, by their index in the song. Any other is skipped.

    Raises `GpFileError` for a song no MIDI file can hold, `AnswerError` or `ValueError` for an
    answer its drums don't fit, and `ValueError` for a track that isn't in the song or a drum track
    without a kit, or a kit without a drum track.
    """
    converter = _Converter(song)
    files: dict[int, bytes] = {}
    reports: dict[int, RemapReport] = {}
    decisions: dict[int, tuple[DecisionRequest, ...]] = {}
    refused: dict[int, str] = {}
    for index, choice in sorted(choices.items()):
        if not 0 <= index < len(song.tracks):
            raise ValueError(f"the song has no track {index + 1}")
        if (song.tracks[index].instrument == "drumKit") != isinstance(choice, Drums):
            raise ValueError(f"track {index + 1} and what plays it aren't both drums")
        try:
            found = converter.file(index, choice)
        except _OutOfReachError as error:
            refused[index] = str(error)
            continue
        if isinstance(choice, Drums) and found.notes:
            remapped = remap(
                found,
                find_kit(DRUMS_KIT),
                choice.kit,
                track=0,
                unmapped=choice.unmapped,
                substitutions=choice.substitutions,
            )
            reports[index] = remapped.report
            if remapped.decisions:
                decisions[index] = tuple(_asked(request) for request in remapped.decisions)
                continue
            source = find_kit(DRUMS_KIT)
            for what, notes in swapped(found.notes, source, choice.unmapped, remapped.report):
                for note in notes:
                    converter.log.add(what, index, converter.bar(note))
            found = replace(remapped.song, notes=converter.met(index, remapped.song.notes))
        files[index] = midi.midi_bytes(found)
    return Converted(
        files=files,
        changes=converter.log.changes(),
        drums=reports,
        decisions=decisions,
        refused=refused,
    )


def swapped(
    notes: Iterable[midi.Note],
    source: DrumKit,
    unmapped: Mapping[int, str],
    report: RemapReport,
    done: str = "played",
) -> Iterator[tuple[str, list[midi.Note]]]:
    """What a remap from `source` did to the drums it didn't keep, as "<drum> is <done> as
    <drum>" or "<drum> is left out", each with its notes."""
    played = {row.source: row.target for row in report.conversion.changed}
    found: defaultdict[tuple[int, int, int], list[midi.Note]] = defaultdict(list)
    for note in notes:
        found[note.pitch, note.velocity, note.channel].append(note)
    for (pitch, velocity, channel), held in found.items():
        names = [m.articulation.name for m in source.read(pitch, velocity, channel)]
        name = "|".join(names) or unmapped[pitch]
        target = played.get(name)
        if name == DROP:
            name, target = f"Drum sound {pitch}", DROP
        if target is not None:
            what = "left out" if target == DROP else f"{done} as {target}"
            yield f"{name} is {what}", held


class _OutOfReachError(GpFileError):
    """A note of a track is outside its guitar's range."""


def _asked(request: DecisionRequest) -> DecisionRequest:
    """A drum track's request, without the other kit to read the file with that a remap offers:
    Guitar Pro has one."""
    if request.kind != "unmapped_notes":
        return request
    return request.model_copy(update={"message": UNNAMED_DRUMS, "answer_with": ("unmapped",)})


class Log:
    """What is changed or left out, once for each thing and track."""

    def __init__(self) -> None:
        self.bars: defaultdict[tuple[int | None, str], set[int]] = defaultdict(set)

    def add(self, what: str, track: int | None, bar: int) -> None:
        self.bars[track, what].add(bar)

    def changes(self) -> tuple[Change, ...]:
        found = (
            Change(what=what, track=track, bars=tuple(sorted(bars)))
            for (track, what), bars in self.bars.items()
        )
        return tuple(
            sorted(found, key=lambda c: (-1 if c.track is None else c.track, c.bars, c.what))
        )


# When each beat is played


@dataclass(slots=True)
class _Slot:
    """A beat of a voice as it is played, in ticks. One with no notes is a rest."""

    beat: Beat
    bar: int
    start: int
    end: int
    level: float = 0
    """How loud its dynamic and its hairpin make it, as `DYNAMICS` counts it."""


def _tuplet(rhythm: Rhythm) -> Fraction:
    """What a tuplet makes of a length: two thirds of it for a triplet."""
    played, time = rhythm.primary_tuplet or (1, 1)
    return Fraction(time, played)


def _length(rhythm: Rhythm) -> Fraction:
    """In quarters."""
    dots = 2 - Fraction(1, 2**rhythm.augmentation_dot)
    return NOTE_VALUES[rhythm.note_value] * dots * _tuplet(rhythm)


def _bar_length(bar: MasterBar) -> Fraction:
    return Fraction(4 * bar.time[0], bar.time[1])


def _pickup(song: Song) -> Fraction:
    """The silence before a pickup bar's beats, which end where the bar does."""
    if not song.anacrusis:
        return Fraction(0)
    played = (
        sum((_length(beat.rhythm) for beat in voice if not beat.grace_notes), Fraction(0))
        for track in song.tracks
        for staff in track.staves
        for voice in staff.bars[0].voices
        if voice is not None and any(beat.notes for beat in voice)
    )
    return max(_bar_length(song.master_bars[0]) - max(played, default=Fraction(0)), Fraction(0))


def _swing(places: list[Fraction], lengths: list[Fraction], feel: str | None) -> None:
    """Move the second beat of each pair the feel swings. Only two plain notes or rests of its
    length that start on a pair's place are one."""
    if feel not in SWING:
        return
    size, share = SWING[feel]
    for place, (first, second) in enumerate(pairwise(lengths)):
        if first == second == size and places[place] % (2 * size) == 0:
            places[place + 1] = places[place] + 2 * size * share


def _place_graces(
    slots: list[_Slot], graces: list[Beat], bar: int, main: _Slot | int, flam: float | None
) -> None:
    """Add the grace notes before the beat `main`, or before the tick where a bar ends. They take
    their time from the beat before, or from `main` when they are played on the beat, and from
    neither more than half. A drum's are `flam` ticks apart and never move their main hit."""
    at = main if isinstance(main, int) else main.start
    size = flam or float(GRACE_TICKS.get(len(graces), SHORTEST_GRACE))
    before = at > 0 and (isinstance(main, int) or flam or graces[0].grace_notes == "BeforeBeat")
    if before:
        free = (slots[-1].start + slots[-1].end) / 2 if slots else 0
        size = min(size, (at - free) / len(graces))
        first = at - size * len(graces)
        if slots:
            slots[-1].end = min(slots[-1].end, round(first))
    else:
        first = float(at)
        if isinstance(main, _Slot):
            size = min(size, (main.end - main.start) / 2 / len(graces))
    for place, beat in enumerate(graces):
        start, end = round(first + place * size), round(first + (place + 1) * size)
        slots.append(_Slot(beat, bar, start, end))
    if not before and isinstance(main, _Slot):
        main.start = slots[-1].end


def _set_levels(slots: list[_Slot]) -> None:
    """Each beat's velocity. One under a hairpin is on the way from the hairpin's dynamic to the
    next one, or a step away when that isn't louder, or softer, as the hairpin says."""
    played = [slot for slot in slots if slot.beat.notes]
    for slot in played:
        slot.level = DYNAMICS[slot.beat.dynamic or "F"]
    first = 0
    while first < len(played):
        beat, after = played[first].beat, first + 1
        if beat.hairpin is None:
            first = after
            continue
        while after < len(played) and (
            (played[after].beat.hairpin, played[after].beat.dynamic) == (beat.hairpin, beat.dynamic)
        ):
            after += 1
        way = 1 if beat.hairpin == "Crescendo" else -1
        level, start = played[first].level, played[first].start
        rise: float = way
        if after < len(played) and way * (played[after].level - level) > 0:
            rise = played[after].level - level
        span = max(played[after - 1].end - start, 1)
        for slot in played[first:after]:
            slot.level += rise * (slot.start - start) / span
        first = after


# What is struck, and how long it sounds


@dataclass(slots=True)
class _Stretch:
    """The part of a sound within one beat: where it is struck, or a tie or a slide holds it on."""

    note: Note
    slot: _Slot
    glide: int | None = None
    """The semitones to the note it slides to, when the wheel goes there."""


@dataclass(slots=True)
class _Sound:
    """A note as it is played: struck once, then held over its ties."""

    string: int
    """Below 0 for a drum, or a note with none: a number for each pitch."""
    pitch: int
    velocity: int
    start: int
    end: int
    stretches: list[_Stretch]
    cuts: tuple[int, ...] = ()
    """Where tremolo picking or a trill strikes it again."""
    trill: int | None = None
    """The pitch of every second strike of a trill."""
    number: int = 0
    """Its string as a guitarist counts them, 1 the highest. 0 for none."""
    after: "_Sound | None" = None
    """The sound that ends on its string as it starts."""
    slurred: bool = False
    """It is hammered on, pulled off or tapped."""
    picked: bool = False
    """The guitar picks its tremolo itself, as the tremolo's keyswitch asks."""

    @property
    def bar(self) -> int:
        return self.stretches[0].slot.bar

    @property
    def length(self) -> int:
        """As it is written, with its ties."""
        return self.stretches[-1].slot.end - self.stretches[0].slot.start


LONG_BAR = "The bar's beats are longer than its time signature: what is past the bar line is cut"
FERMATA = "A fermata isn't played: the tempo goes on"
UNISON = "Two notes on one pitch at once are one note"
RASGUEADO = "A rasgueado is played as one brush"
TRILL_SPEED = "A trill's own speed isn't read: it is played in 32nds"
NO_DRUM = "A drum sound with no number is left out"
NO_FLAM = "A drum's grace hit has no room before the song's first beat"
MET = "Drums struck at once that the kit plays with one note are one note, the louder"
UNNAMED_DRUMS = (
    "This app has no name for some of the track's drum sounds, given here by their numbers in "
    "Guitar Pro. What does each play?"
)
NO_TARGET = "A slide with no note to slide to isn't played"
WIDE_SLIDE = "A slide is wider than the pitch wheel's range: the next note is struck anew"
WIDE_BEND = "A bend stops at the end of the pitch wheel's range"
ONE_TECHNIQUE = "A note has two techniques and plays one"
ONE_KEY = "A chord's notes have different techniques and play one"
SHIFT_SLIDE = "A shift slide isn't played: the next note has a technique of its own"
NO_ORIGIN = "A hammered or tapped note with no other pitch before it on its string is picked"
TIED_TECHNIQUE = "A technique that starts on a tied note isn't played: the note already sounds"
SHARED_WHEEL = "The pitch wheel bends every note at once: notes that sound together aren't exact"
SILENT = (
    "{guitar} plays nothing under note {lowest} with {strings} strings: set it to {more} strings "
    "for this track"
)

type _Test = Callable[[Beat, Note], object]

UNPLAYED: tuple[tuple[str, _Test], ...] = (
    ("A fade or a volume swell isn't played", lambda beat, _: beat.fadding),
    ("A wah isn't played", lambda beat, _: beat.wah),
    ("A golpe isn't played", lambda beat, _: beat.golpe),
    (RASGUEADO, lambda beat, _: beat.rasgueado),
)
"""What no instrument plays as it is written. A guitar's keyswitches play the rest."""
PLAIN_UNPLAYED: tuple[tuple[str, _Test], ...] = (
    *UNPLAYED,
    ("A palm mute is a plain note", lambda _, note: note.palm_muted),
    ("A dead note is a plain note", lambda _, note: note.muted),
    ("A harmonic is a plain note, where the harmonic sounds", lambda _, note: note.harmonic),
    ("A pick stroke isn't played", lambda beat, _: beat.pick_stroke),
    ("A slapped or popped note is a plain note", lambda beat, _: beat.slapped or beat.popped),
    ("A tapped note is a plain note", lambda _, note: note.tapped or note.left_hand_tapped),
    ("A pick scrape is a plain note", lambda _, note: note.slide & 192),
)
"""What plain MIDI doesn't, beside."""


NATURAL = (None, "Natural")
"""The kinds of harmonic that are on the open string."""


def _struck_as(note: Note, beat: Beat) -> tuple[object, ...]:
    """The techniques whose keyswitches win over a tremolo's, and which a note has from its start:
    the one that changes it most comes first."""
    slide, palm = note.slide & 192, note.palm_muted
    return slide, note.muted, palm, note.harmonic, beat.slapped, beat.popped


def _slurred(note: Note) -> bool:
    return note.hopo_destination or note.tapped or note.left_hand_tapped


def harmonic_pitch(note: Note) -> int:
    """Where a note's harmonic sounds: the lowest one with a node nearest to its place, which is on
    the string when it is natural, and above the fretted note when it isn't."""
    place = 12.0 if note.harmonic_fret is None else note.harmonic_fret
    _, partial = min(
        (round(abs(12 * math.log2(partial / (partial - node)) - place), 6), partial)
        for partial in range(2, 9)
        for node in range(1, partial)
    )
    natural = note.harmonic_type in NATURAL
    return note.midi - (note.fret or 0 if natural else 0) + round(12 * math.log2(partial))


def _velocity(slot: _Slot, note: Note, *, drums: bool, softer: bool) -> int:
    ghost = note.anti_accent is not None
    steps = 2 * bool(note.accent & 4) + bool(note.accent & 8)
    steps -= softer + (ghost and not drums)
    velocity = min(max(round(127 * (slot.level + steps) / 10), 1), 127)
    return max(round(velocity * DRUM_GHOST), 1) if ghost and drums else velocity


def _silences(slots: list[_Slot]) -> list[int]:
    """For each beat, the tick where its voice next falls silent."""
    silences: list[int] = []
    after: _Slot | None = None
    for slot in reversed(slots):
        on = after is not None and after.beat.notes and after.start <= slot.end
        silences.append(silences[-1] if on else slot.end)
        after = slot
    return silences[::-1]


def _spread(slot: _Slot, struck: list[_Sound]) -> None:
    """Strike a brushed chord's notes one after the other: from the lowest string on a down
    stroke, and from the highest on an up stroke."""
    beat = slot.beat
    way = beat.brush or beat.arpeggio or ("Down" if beat.rasgueado else None)
    if way is None or len(struck) < 2:
        return
    length = slot.end - slot.start
    share = ARPEGGIO_SHARE if beat.arpeggio else BRUSH_SHARE
    ticks = float(length * share / len(struck))
    for key, _, value in beat.x_properties:
        if key == BRUSH_LENGTH and re.fullmatch("[0-9]{1,6}", value):
            ticks = int(value)
    step = min(ticks, length / 2) / (len(struck) - 1)
    in_order = sorted(struck, key=lambda sound: (sound.stretches[0].note.string or 0, sound.pitch))
    for place, sound in enumerate(in_order if way == "Down" else reversed(in_order)):
        sound.start += round(place * step)


def _ring(sounds: list[_Sound], ringing: list[tuple[_Sound, int]]) -> None:
    """Hold each ringing sound until its string is struck again, or until its limit."""
    struck: defaultdict[int, list[int]] = defaultdict(list)
    for sound in sorted(sounds, key=lambda sound: sound.start):
        struck[sound.string].append(sound.start)
    for sound, limit in ringing:
        again = struck[sound.string]
        place = bisect_right(again, sound.start)
        sound.end = max(sound.end, min([limit, *again[place : place + 1]]))


def _clip(sound: _Sound) -> None:
    """Shorten a staccato note, from its last tie on."""
    last = sound.stretches[-1]
    if last.note.accent & 3 and not sound.cuts and not last.note.let_ring:
        share = STACCATISSIMO if last.note.accent & 2 else STACCATO
        begin = max(last.slot.start, sound.start)
        sound.end = begin + round((sound.end - begin) * share)


def _starts_late(held: _Sound, note: Note, beat: Beat) -> bool:
    """Whether a tied note asks for a technique that only a strike of its own would play."""
    first = held.stretches[0]
    had, has = (
        (*_struck_as(n, b), _slurred(n), b.pick_stroke)
        for n, b in ((first.note, first.slot.beat), (note, beat))
    )
    return bool(note.slide & 48) or any(
        now and now != then for now, then in zip(has, had, strict=True)
    )


def _one_by_one(sounds: list[_Sound]) -> Iterator[_Sound]:
    """The sounds with each strike of a trill or of tremolo picking one of its own, since a
    keyswitch changes every note struck while it is held. The first has the slide in, and the last
    the slide out or on. A trill's are hammered on and pulled off. The last is the sound itself,
    which the next one on its string may follow."""
    for sound in sounds:
        if sound.cuts:
            trill, ticks = sound.trill, (sound.start, *sound.cuts)
            pitches = sound.pitch, sound.pitch if trill is None else trill
            first = sound.stretches[0]
            into, between, out = (_sliding(first, flags) for flags in (0xF0, 0xC0, 0xCF))
            sound.cuts, sound.trill = (), None
            for place, (start, end) in enumerate(pairwise(ticks)):
                strike = replace(
                    sound,
                    pitch=pitches[place % 2],
                    start=start,
                    end=end,
                    stretches=[between if place else into],
                )
                yield strike
                sound.after, sound.slurred = (None, False) if trill is None else (strike, True)
            sound.pitch, sound.start = pitches[(len(ticks) - 1) % 2], ticks[-1]
            sound.stretches[0] = out
        yield sound


def _sliding(stretch: _Stretch, flags: int) -> _Stretch:
    """The same with only these of its note's slides."""
    note = stretch.note
    return _Stretch(note.model_copy(update={"slide": note.slide & flags}), stretch.slot)


# The converter


class _Converter:
    """What every track of a song shares, and each track's file."""

    def __init__(self, song: Song) -> None:
        self.song = song
        self.log = Log()
        self.starts = [0]
        """The tick of every bar line, the song's end included."""
        for bar, master in enumerate(song.master_bars):
            beats, unit = master.time
            if unit.bit_count() != 1 or unit > 2**MAX_DENOMINATOR_EXPONENT:
                raise GpFileError(f"bar {bar + 1} is in {beats}/{unit}, which MIDI can't hold")
            self.starts.append(self.starts[-1] + beats * 4 * PPQ // unit)
            if master.fermatas:
                self.log.add(FERMATA, None, bar)
        if self.starts[-1] > MAX_TICK:
            raise GpFileError("the song is too long for a MIDI file")
        self.pickup = _pickup(song)
        tempos = [*self._tempos()]
        self.tempos = TempoMap(
            PPQ,
            [event.tick for event in tempos] or [0],
            [int.from_bytes(event.data, "big") for event in tempos] or [DEFAULT_TEMPO],
        )
        self.shared = (*self._signatures(), *tempos, *self._sections())

    def file(self, index: int, choice: Choice) -> midi.MidiSong:
        name = self.song.tracks[index].name[:MAX_NAME].encode()
        sounds = self._sounds(index, choice)
        events = [_meta(0, META_TRACK_NAME, name), *self.shared]
        if not isinstance(choice, Drums):
            events += self._wheel(index, sounds, plain=choice == "plain")
        notes: list[midi.Note] = []
        guitar = choice if isinstance(choice, Guitar) else None
        if guitar is not None:
            sounds = [*_one_by_one(sounds)]
            notes += self._fit(index, sounds, guitar)
        notes += self._notes(index, sounds, 9 if isinstance(choice, Drums) else 0, guitar)
        return midi.MidiSong(
            format=0,
            ppq=PPQ,
            source_ppq=PPQ,
            notes=_in_order(notes),
            events=tuple(sorted(events, key=lambda event: event.tick)),
            track_ends=(self.starts[-1],),
        )

    # Drums, once a kit plays them

    def met(self, index: int, notes: Iterable[midi.Note]) -> tuple[midi.Note, ...]:
        """The notes as their kit plays them, where those of several drums can be on one pitch."""
        return _in_order(self._once(index, [(note, self.bar(note)) for note in notes], MET))

    def bar(self, note: midi.Note) -> int:
        return bisect_right(self.starts, note.start) - 1

    # What every file says

    def _signatures(self) -> Iterator[midi.Event]:
        before = None
        for start, bar in zip(self.starts, self.song.master_bars, strict=False):
            if bar.time != before:
                beats, unit = before = bar.time
                clocks = bytes((beats, unit.bit_length() - 1, 24, 8))
                yield _meta(start, META_TIME_SIGNATURE, clocks)

    def _sections(self) -> Iterator[midi.Event]:
        """As markers, which is where a re-performance finds a song's sections."""
        for start, bar in zip(self.starts, self.song.master_bars, strict=False):
            if bar.section is not None:
                name = f"{bar.section.letter} {bar.section.text}".strip() or "Section"
                yield _meta(start, META_MARKER, name[:MAX_NAME].encode())

    def _tempos(self) -> Iterator[midi.Event]:
        """The tempo map. The first tempo holds from the start, and one that moves evenly to the
        next goes there in steps of at most 1 BPM."""
        tempos: dict[int, tuple[float, bool]] = {}
        for tempo in sorted(self.song.tempos, key=lambda tempo: (tempo.bar, tempo.position)):
            start, end = self.starts[tempo.bar : tempo.bar + 2]
            if tempo.bar == 0:
                start += round(self.pickup * PPQ)
            tick = start + round(tempo.position * (end - start)) if tempos else 0
            tempos[tick] = (tempo.bpm * TEMPO_UNITS[tempo.unit], tempo.linear)
        changes = [*tempos.items()]
        for (tick, (bpm, linear)), after in zip_longest(changes, changes[1:]):
            yield _tempo(tick, bpm)
            if linear and after is not None:
                end, (target, _) = after
                steps = min(math.ceil(abs(target - bpm)), end - tick)
                for step in range(1, steps):
                    share = step / steps
                    yield _tempo(tick + int((end - tick) * share), bpm + (target - bpm) * share)

    # A track's notes

    def _slots(self, index: int, staff: Staff, place: int) -> list[_Slot]:
        """The beats of one of a staff's voices. Where a bar has none, it is silent."""
        slots: list[_Slot] = []
        drums = self.song.tracks[index].instrument == "drumKit"

        def add_graces(graces: list[Beat], bar: int, main: _Slot | int) -> None:
            at = main if isinstance(main, int) else main.start
            if drums and at == 0:
                self.log.add(NO_FLAM, index, bar)
                return
            flam = at - self.tempos.ms_to_tick(self.tempos.tick_to_ms(at) - FLAM_MS)
            _place_graces(slots, graces, bar, main, flam if drums else None)

        for bar, master in enumerate(self.song.master_bars):
            voice = staff.bars[bar].voices[place]
            if voice is None:
                continue
            full = _bar_length(master)
            lengths = [_length(beat.rhythm) for beat in voice if not beat.grace_notes]
            places = list(accumulate(lengths, initial=Fraction(0) if bar else self.pickup))
            _swing(places, lengths, master.triplet_feel)
            ticks = [self.starts[bar] + round(min(at, full) * PPQ) for at in places]
            graces: list[Beat] = []
            at = 0
            for beat in voice:
                if beat.grace_notes:
                    if beat.notes:
                        graces.append(beat)
                    continue
                if beat.notes and places[at + 1] > full:
                    self.log.add(LONG_BAR, index, bar)
                if ticks[at] < self.starts[bar + 1]:
                    slot = _Slot(beat, bar, ticks[at], ticks[at + 1])
                    if graces:
                        add_graces(graces, bar, slot)
                        graces = []
                    slots.append(slot)
                elif graces:
                    self.log.add(LONG_BAR, index, bar)
                    graces = []
                at += 1
            if graces and places[-1] > full:
                self.log.add(LONG_BAR, index, bar)
            elif graces:
                add_graces(graces, bar, ticks[-1])
        _set_levels(slots)
        return slots

    def _sounds(self, index: int, choice: Choice) -> list[_Sound]:
        """What the track strikes."""
        sounds: list[_Sound] = []
        for staff in self.song.tracks[index].staves:
            found: list[_Sound] = []
            ringing: list[tuple[_Sound, int]] = []
            for place in range(len(staff.bars[0].voices)):
                self._voice(index, staff, place, choice, found, ringing)
            _ring(found, ringing)
            sounds += found
        if isinstance(choice, Guitar):
            self._write_out(index, sounds)
        for sound in sounds:
            _clip(sound)
        return sounds

    def _voice(
        self,
        index: int,
        staff: Staff,
        voice: int,
        choice: Choice,
        sounds: list[_Sound],
        ringing: list[tuple[_Sound, int]],
    ) -> None:
        """Add a voice's sounds, and those that ring, each with the tick it can ring until."""
        drums, plain = isinstance(choice, Drums), choice == "plain"
        guitar = choice if isinstance(choice, Guitar) else None
        numbers = self.song.tracks[index].articulations
        unplayed = PLAIN_UNPLAYED if plain else UNPLAYED
        slots = self._slots(index, staff, voice)
        # By string, and by string and pitch.
        before: dict[int | tuple[int, int], _Sound] = {}
        end = 0
        for slot, silent in zip(slots, _silences(slots), strict=True):
            beat, bar = slot.beat, slot.bar
            if slot.start > end:
                before = {}
            end = slot.end
            current: dict[int | tuple[int, int], _Sound] = {}
            struck: list[_Sound] = []
            for note in beat.notes:
                for what, test in unplayed:
                    if test(beat, note):
                        self.log.add(what, index, bar)
                pitch = note.midi
                if drums:
                    place = note.instrument_articulation
                    number = numbers[place] if place < len(numbers) else None
                    if number is None:
                        self.log.add(NO_DRUM, index, bar)
                        continue
                    pitch = number
                elif note.harmonic and plain:
                    pitch = min(max(harmonic_pitch(note), 0), 127)
                elif note.harmonic and note.harmonic_type in NATURAL and guitar is not None:
                    pitch = harmonic_pitch(note) - guitar.natural_harmonic_above
                string = -1 - pitch if drums or note.string is None else note.string
                again = beat.tremolo is not None or note.trill is not None
                # A tie goes on from its own pitch, where its string has two.
                held = before.get((string, note.midi)) if note.tie_destination else None
                held = held or before.get(string)
                joined = held is not None and self._joined(index, held, note, plain=plain)
                if held is not None and joined and not again:
                    if guitar is not None and _starts_late(held, note, beat):
                        self.log.add(TIED_TECHNIQUE, index, bar)
                    held.stretches.append(_Stretch(note, slot))
                    held.end = slot.end
                    current[string] = current[string, note.midi] = held
                    continue
                sound = _Sound(
                    string=string,
                    pitch=pitch,
                    velocity=_velocity(
                        slot, note, drums=drums, softer=plain and note.hopo_destination
                    ),
                    start=slot.start,
                    end=slot.end,
                    stretches=[_Stretch(note, slot)],
                    number=0 if note.string is None else len(staff.tuning) - note.string,
                    after=held,
                    slurred=_slurred(note),
                    picked=guitar is not None
                    and (beat.tremolo, note.trill) == ("1/8", None)
                    and not any(_struck_as(note, beat)),
                )
                current[string] = current[string, note.midi] = sound
                sounds.append(sound)
                if again and not sound.picked:
                    self._strike_again(index, sound)
                else:
                    struck.append(sound)
                if note.let_ring and not drums:
                    bar_length = self.starts[bar + 1] - self.starts[bar]
                    ringing.append((sound, min(silent, slot.start + bar_length)))
            _spread(slot, struck)
            if beat.grace_notes:
                before.update(current)
            else:
                before = current

    def _joined(self, index: int, held: _Sound, note: Note, *, plain: bool) -> bool:
        """Whether the note goes on from the one before it on its string, tied or slid to, with
        no strike of its own."""
        last = held.stretches[-1]
        steps = note.midi - last.note.midi
        if last.note.slide & 3:
            last.glide = steps
            if not plain:
                return False
            if abs(note.midi - held.stretches[0].note.midi) > WHEEL_RANGE:
                self.log.add(WIDE_SLIDE, index, last.slot.bar)
            elif last.note.slide & 2:
                return True
        return note.tie_destination and steps == 0

    def _write_out(self, index: int, sounds: list[_Sound]) -> None:
        """Write out the tremolos a guitar would pick itself, where its keyswitch would end too
        soon, as another note is struck meanwhile, or too late, as the note sounds on without it."""
        others = sorted(at for s in sounds if not s.picked for at in (s.start, *s.cuts))
        group: list[_Sound] = []
        end = 0
        for sound in [*sorted((s for s in sounds if s.picked), key=lambda s: s.start), None]:
            if group and (sound is None or sound.start >= end):
                struck = bisect_left(others, end) > bisect_left(others, group[0].start)
                if struck or any(each.end > each.stretches[0].slot.end for each in group):
                    for each in group:
                        each.picked = False
                        self._strike_again(index, each)
                group = []
            if sound is not None:
                group.append(sound)
                end = max(end, sound.end)

    def _strike_again(self, index: int, sound: _Sound) -> None:
        """Write out a trill, or tremolo picking, whose strokes halve a quarter's length or the
        note's own, whichever is shorter, once for each."""
        note, slot = sound.stretches[0].note, sound.stretches[0].slot
        size = float(TRILL_TICKS)
        if note.trill is not None:
            sound.trill = note.trill
            if note.x_properties:
                self.log.add(TRILL_SPEED, index, slot.bar)
        elif slot.beat.tremolo is not None:
            rhythm = slot.beat.rhythm
            value = min(NOTE_VALUES[rhythm.note_value], Fraction(1)) * _tuplet(rhythm)
            size = float(value * Fraction(slot.beat.tremolo) * PPQ)
        strikes = max(round((slot.end - sound.start) / size), 1)
        sound.cuts = tuple(sound.start + round(place * size) for place in range(1, strikes))

    def _notes(
        self, index: int, sounds: list[_Sound], channel: int, guitar: Guitar | None
    ) -> list[midi.Note]:
        """The notes as MIDI has them, where a pitch sounds once at a time, and the key of each
        one's string. At one tick they go from the lowest string up, each key just before its
        note."""
        # A string's key has no bar, since two at once are nothing to list.
        found: list[tuple[midi.Note, int | None]] = []

        def made(pitch: int, start: int, end: int, velocity: int, order: int) -> midi.Note:
            return midi.Note(
                track=0,
                channel=channel,
                pitch=pitch,
                start=start,
                end=max(end, start + 1),
                velocity=velocity,
                order=order,
            )

        for sound in sounds:
            order = 2 - 2 * min(sound.number, MAX_STRINGS) + 2 * MAX_STRINGS
            ends = pairwise((sound.start, *sound.cuts, sound.end))
            for place, (start, end) in enumerate(ends):
                other = place % 2 and sound.trill is not None
                pitch = sound.trill if other and sound.trill is not None else sound.pitch
                found.append((made(pitch, start, end, sound.velocity, order), sound.bar))
            if guitar is not None and 1 <= sound.number <= len(guitar.strings):
                key = guitar.strings[sound.number - 1]
                found.append((made(key, sound.start, sound.end, KEY_VELOCITY, order - 1), None))
        return self._once(index, found, UNISON)

    def _once(
        self, index: int, found: list[tuple[midi.Note, int | None]], what: str
    ) -> list[midi.Note]:
        """The notes with each pitch sounding once at a time. Of those struck at once on one, the
        loudest stays, as long as the longest, which is listed as `what` in the bar it came with. A
        note ends where its pitch is struck again."""
        found.sort(key=lambda item: _by_pitch(item[0]))
        notes: list[midi.Note] = []
        for note, bar in found:
            last = notes[-1] if notes else None
            if last is not None and (last.channel, last.pitch) == (note.channel, note.pitch):
                if last.start == note.start:
                    if bar is not None:
                        self.log.add(what, index, bar)
                    note = replace(note, velocity=max(note.velocity, last.velocity))
                    notes.pop()
                elif last.end > note.start:
                    notes[-1] = replace(last, end=note.start)
            notes.append(note)
        return notes

    # A guitar's keyswitches

    def _fit(self, index: int, sounds: list[_Sound], guitar: Guitar) -> list[midi.Note]:
        """Move the sounds to the notes and velocities the guitar plays, and give the keyswitches:
        one at a time, held for as long as its notes or until one without it is struck. Two held
        together don't combine."""
        chords: defaultdict[int, list[_Sound]] = defaultdict(list)
        # The guitar set to the string count nearest the track's.
        counts = sorted(guitar.lowest_played)
        strings = min(max(len(self.song.tracks[index].staves[0].tuning), counts[0]), counts[-1])
        lowest = guitar.lowest_played[strings]
        more = " or ".join(str(n) for n in counts if guitar.lowest_played[n] < lowest)
        silent = SILENT.format(guitar=guitar.name, lowest=lowest, strings=strings, more=more)
        for sound in sounds:
            chords[sound.start].append(sound)
            sound.pitch += guitar.transpose
            if not guitar.lowest <= sound.pitch <= guitar.highest:
                name = self.song.tracks[index].name[:MAX_NAME]
                raise _OutOfReachError(
                    f"{guitar.name} can't play a note in bar {sound.bar + 1} of {name}: it would "
                    f"be note {sound.pitch}, outside {guitar.lowest} to {guitar.highest}"
                )
            if sound.pitch < lowest:
                # It stays in the file, for Odin III set to more strings.
                self.log.add(silent, index, sound.bar)
            # Only a pinch harmonic may be as loud as the velocity that plays one.
            note = sound.stretches[0].note
            pinched = note.harmonic and note.harmonic_type not in NATURAL
            sound.velocity = max(sound.velocity, guitar.softest)
            if not pinched:
                sound.velocity = min(sound.velocity, guitar.loudest)
        slurs = (guitar.keys.hammer_on, guitar.keys.pull_off, guitar.keys.legato_slide)
        held: list[midi.Note] = []
        before = -1
        for start, chord in sorted(chords.items()):
            wanted = [self._key(index, sound, guitar) for sound in chord]
            if len({*wanted}) > 1:
                self.log.add(ONE_KEY, index, chord[0].bar)
            key = Counter(wanted).most_common(1)[0][0]
            end = max(max(sound.end for sound in chord), start + 1)
            press = start
            if key in slurs:
                press = max(start - SLUR_EARLY, (before + start + 1) // 2)
                for sound, own in zip(chord, wanted, strict=True):
                    if own == key and sound.after is not None:
                        sound.after.end = start + min(SLUR_OVERLAP, (sound.end - start) // 2)
            before = start
            last = held[-1] if held and held[-1].end >= press else None
            if last is not None and last.pitch == key:
                held[-1] = replace(last, end=max(last.end, end))
                continue
            if last is not None:
                held[-1] = replace(last, end=press)
            if key is not None:
                held.append(
                    midi.Note(
                        track=0,
                        channel=0,
                        pitch=key,
                        start=press,
                        end=end,
                        velocity=KEY_VELOCITY,
                    )
                )
        return held

    def _key(self, index: int, sound: _Sound, guitar: Guitar) -> int | None:
        """The keyswitch of a sound's technique. Of two, it is the one that changes it more."""
        first, last = sound.stretches[0], sound.stretches[-1]
        note, beat, keys, after = first.note, first.slot.beat, guitar.keys, sound.after
        origin = after.stretches[-1].note.slide if after is not None else 0
        fast = sound.length < SLOW_SLIDE
        slide_out = last.note.slide & ~_wheel_slides(sound, plain=False)
        dead = {"Down": keys.dead_note_down, "Up": keys.dead_note_up}
        strokes = {"Down": keys.stroke_down, "Up": keys.stroke_up}
        harmonics = {"Natural": keys.natural_harmonic, "Feedback": keys.feedback_harmonic}
        falls = after is not None and sound.pitch < after.pitch
        slurred = sound.slurred and after is not None and sound.pitch != after.pitch
        struck_as = (
            keys.pick_scrape,
            dead.get(beat.pick_stroke or "", keys.dead_note),
            keys.palm_mute_up if beat.pick_stroke == "Up" else keys.palm_mute,
            harmonics.get(note.harmonic_type or "Natural", keys.pinch_harmonic),
            keys.slap,
            keys.pop,
        )
        wanted = [
            key
            for asked, key in (
                *zip(_struck_as(note, beat), struck_as, strict=True),
                (sound.picked, keys.tremolo),
                (origin & 2, keys.legato_slide),
                (slurred, keys.pull_off if falls else keys.hammer_on),
                (note.slide & 16, keys.slide_in_from_below[fast]),
                (note.slide & 32, keys.slide_in_from_above[fast]),
                (slide_out & 4, keys.slide_out_down[fast]),
                (slide_out & 8, keys.slide_out_up[fast]),
            )
            if asked
        ]
        if beat.pick_stroke is not None and not (note.muted or note.palm_muted):
            wanted.append(strokes[beat.pick_stroke])
        if len(wanted) > 1:
            self.log.add(ONE_TECHNIQUE, index, sound.bar)
        if sound.slurred and not slurred:
            self.log.add(NO_ORIGIN, index, sound.bar)
        if origin & 1 and not origin & 2:
            # It is heard as the next note slid into, from the side it comes from.
            if not wanted:
                return (keys.slide_in_from_above if falls else keys.slide_in_from_below)[1]
            self.log.add(SHIFT_SLIDE, index, sound.bar)
        return wanted[0] if wanted else None

    # The pitch wheel

    def _wheel(self, index: int, sounds: list[_Sound], *, plain: bool) -> Iterator[midi.Event]:
        """The wheel's moves, with the slides where no keyswitch plays them. It bends the whole
        channel, so it follows the last struck of the sounds that bend, and goes back once that
        one ends: at once when another still sounds, or else as the next is struck, so that the
        end of a slide isn't heard to jump."""
        moving: list[tuple[_Sound, IntArray]] = []
        for sound in sounds:
            slides = _wheel_slides(sound, plain=plain)
            for stretch in sound.stretches:
                if stretch.note.slide & 3 and stretch.glide is None:
                    self.log.add(NO_TARGET, index, stretch.slot.bar)
            if any(_moves(stretch, slides) for stretch in sound.stretches):
                bent, wave = _bent(sound, slides)
                if np.abs(bent).max(initial=0) > WHEEL_RANGE:
                    self.log.add(WIDE_BEND, index, sound.bar)
                steps = np.rint((bent + wave) * (8192 / WHEEL_RANGE)).astype(np.int64)
                moving.append((sound, np.clip(steps, -8192, 8191)))
        alike = Counter((sound.start, sound.end, steps.tobytes()) for sound, steps in moving)
        in_order = sorted(sounds, key=lambda sound: sound.start)
        starts = [*(sound.start for sound in in_order), self.starts[-1]]
        ends = sorted(sound.end for sound in sounds)
        latest = list(accumulate((sound.end for sound in in_order), max))
        for sound, steps in moving:
            together = bisect_left(starts, sound.end) - bisect_right(ends, sound.start)
            if together > alike[sound.start, sound.end, steps.tobytes()]:
                self.log.add(SHARED_WHEEL, index, sound.bar)

        # Of sounds struck at once, the longest, and then the lowest, moves it.
        moving.sort(key=lambda item: (item[0].end, -item[0].string))
        leads = sorted({sound.start: (sound, steps) for sound, steps in moving}.items())
        now = 0
        for (start, (sound, steps)), after in zip_longest(leads, leads[1:]):
            following = after[0] if after is not None else self.starts[-1]
            until = min(sound.end, following)
            for tick, step in zip(range(start, until, WHEEL_TICKS), steps.tolist(), strict=False):
                if step != now:
                    now = step
                    yield _bend(tick, now)
            place = bisect_left(starts, until)
            back = until if latest[place - 1] > until else starts[place]
            if now and (after is None or back < following):
                now = 0
                yield _bend(back, now)


def _by_pitch(note: midi.Note) -> tuple[int, ...]:
    return note.channel, note.pitch, note.start, note.end, note.velocity, note.order


def _in_order(notes: Iterable[midi.Note]) -> tuple[midi.Note, ...]:
    return tuple(sorted(notes, key=lambda note: (note.start, note.order)))


def _meta(tick: int, kind: int, data: bytes) -> midi.Event:
    return midi.Event(track=0, tick=tick, status=midi.META, meta_type=kind, data=data)


def _tempo(tick: int, bpm: float) -> midi.Event:
    """Anything slower than the slowest tempo MIDI can hold, about 3.6 BPM, is played at that."""
    micros = min(round(MICROSECONDS_PER_MINUTE / bpm), 0xFFFFFF)
    return _meta(tick, META_TEMPO, micros.to_bytes(3, "big"))


def _bend(tick: int, step: int) -> midi.Event:
    value = step + 8192
    return midi.Event(track=0, tick=tick, status=PITCH_WHEEL, data=bytes((value & 127, value >> 7)))


def _wheel_slides(sound: _Sound, *, plain: bool) -> int:
    """The flags of the slides that the wheel plays and no keyswitch does."""
    if plain:
        return 0x3F
    return 0x0C if sound.length > SLOW_SLIDE else 0


def _moves(stretch: _Stretch, slides: int) -> object:
    note, beat = stretch.note, stretch.slot.beat
    bent = note.bend or beat.whammy or note.vibrato or beat.vibrato_w_trem_bar
    return bent or note.slide & slides


def _curve(curve: Curve) -> tuple[list[float], list[float]]:
    """A bend's or the tremolo bar's points, as shares of its length and semitones. In the file
    100 is a whole tone, and an offset is a percentage."""
    points = [(curve.origin_offset or 0, curve.origin_value or 0)]
    if curve.middle_value is not None:
        middle = (curve.middle_offset1, curve.middle_offset2)
        points += [(50 if at is None else at, curve.middle_value) for at in middle]
    end = 100 if curve.destination_offset is None else curve.destination_offset
    points.append((end, curve.destination_value or 0))
    return [*accumulate((at / 100 for at, _ in points), max)], [value / 50 for _, value in points]


def _bent(sound: _Sound, slides: int) -> tuple[FloatArray, FloatArray]:
    """How far a sound is bent, in semitones, at each move of the wheel: by its bends, its slides
    and the tremolo bar, and then by its vibrato."""
    ticks = np.arange(sound.start, sound.end, WHEEL_TICKS, dtype=np.float64)
    bent, wave = np.zeros(len(ticks)), np.zeros(len(ticks))

    def moves(start: int, end: int) -> slice:
        """Those from one tick up to another."""
        first, after = (-((sound.start - tick) // WHEEL_TICKS) for tick in (start, end))
        return slice(max(first, 0), max(after, 0))

    def share(here: slice, start: int, end: int) -> FloatArray:
        return (ticks[here] - start) / max(end - start, 1)

    # A bend goes on over the ties after it, until `over`, where another bend or a slide starts.
    before = over = sound.end
    free = min(SLIDE_SEMITONES, WHEEL_RANGE)
    for place, stretch in reversed([*enumerate(sound.stretches)]):
        note, beat, start = stretch.note, stretch.slot.beat, stretch.slot.start
        end, before, until = before, start, over
        if note.bend is not None or (place and sound.stretches[place - 1].note.midi != note.midi):
            over = start
        # A small file can hold a million of these with no time of their own.
        here, bend = moves(start, end), moves(start, until)
        if here.start >= here.stop and bend.start >= bend.stop:
            continue
        if note.bend is not None:
            bent[bend] += np.interp(share(bend, start, until), *_curve(note.bend))
        slid = note.midi - sound.stretches[0].note.midi
        lines: list[tuple[list[float], list[float]]] = []
        if beat.whammy is not None:
            lines.append(_curve(beat.whammy))
        if note.slide & slides & 48:
            lines.append(([0, SLIDE_SHARE], [-free if note.slide & 16 else free, 0]))
        if note.slide & slides & 12:
            lines.append(([1 - SLIDE_SHARE, 1], [0, -free if note.slide & 4 else free]))
        if slides & 3 and stretch.glide is not None:
            far = min(max(slid + stretch.glide, -WHEEL_RANGE), WHEEL_RANGE) - slid
            lines.append(([1 - GLIDE_SHARE, 1], [0, far]))
        bent[here] += slid
        along = share(here, start, end)
        for line in lines:
            bent[here] += np.interp(along, *line)
        for strength, waves in (
            (note.vibrato, VIBRATO),
            (beat.vibrato_w_trem_bar, BAR_VIBRATO),
        ):
            if strength is not None:
                depth, period = waves[strength]
                wave[here] += depth * np.sin((ticks[here] - sound.start) * (2 * np.pi / period))
    return bent, wave
