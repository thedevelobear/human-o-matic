"""MIDI files as one Guitar Pro song (sections 3 to 5 of `docs/plans/2026-12-17-guitar-pro.md`).

Each row is a MIDI file, the track it goes in and what played it: a drum kit, a guitar of
`data/guitars/` or a bass, each in a tuning, or anything else. Rows with one name are one track, in
one voice. Each track's onsets snap to the grid `normalize/grid.py` picks for each beat at the BPM
given, and its unclear beats are asked about as a re-performance asks them. Drums are read through
their kit into Guitar Pro's numbers by `remap.py`, so what the kit's map can't place is asked as the
Remap tab asks it. A guitar's keyswitches, and the pitch wheel, give the techniques they play, or
the nearest Guitar Pro has.

The song's time signatures are the files', or the user's from the bar of the first they give, and
its tempo is the BPM given, then the user's changes, each from the start of its bar.

Requests, refusals and changes are given by the row's index, and what belongs to a track of several
rows by its first row's. Nothing is drawn at random, so the same files and choices give the same
song.
"""

import math
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from itertools import combinations, pairwise
from typing import Literal

import numpy as np

from human_o_matic.decisions import DecisionRequest
from human_o_matic.guitarpro.gpif import (
    Bar,
    Beat,
    Curve,
    MasterBar,
    Note,
    Rhythm,
    Song,
    Staff,
    Strength,
    Tempo,
    Track,
    blank,
)
from human_o_matic.guitarpro.guitars import Guitar, ReadAs, Tuning
from human_o_matic.guitarpro.to_midi import (
    DRUM_GHOST,
    DRUMS_KIT,
    DYNAMICS,
    NO_ORIGIN,
    NOTE_VALUES,
    PPQ,
    SLUR_EARLY,
    SLUR_OVERLAP,
    UNISON,
    VIBRATO,
    WHEEL_RANGE,
    Change,
    Drums,
    Log,
    swapped,
)
from human_o_matic.maps.loader import find_kit
from human_o_matic.midi import io as midi
from human_o_matic.midi.tempo import (
    META_TIME_SIGNATURE,
    MICROSECONDS_PER_MINUTE,
    MIN_BPM,
    FloatArray,
    TempoMap,
    TimeSignature,
    TimeSignatureMap,
    time_signature_map,
)
from human_o_matic.normalize.grid import (
    GRIDS,
    PENALTY_MS,
    Beats,
    Grid,
    Snapped,
    ambiguous_request,
    applies,
    beat_windows,
    snap,
    steps,
)
from human_o_matic.normalize.quantize import GRACE_MS, LIMB_MS, UNISON_MS, grid_like
from human_o_matic.remap import remap

MAX_ROWS = 32
"""Section 7's limit."""
MAX_BPM = 1000.0
"""The fastest tempo Guitar Pro keeps."""
MAX_CHANGES = 64
"""The time signatures and tempos a song takes from the user, all told."""
MAX_BAR = 10_000
"""The bars they are counted to, from 1, which keeps every tick in range."""
MAX_BEATS = 32
GP_UNITS = (1, 2, 4, 8, 16, 32)
"""The beats of a time signature Guitar Pro takes, and the notes a beat can be."""
MAX_FRET = 24
"""The frets of a string in the blank project."""
OTHER_TUNING = (40, 45, 50, 55, 59, 64)
"""The strings an instrument with none is written on, as Guitar Pro writes a keyboard's, an octave
lower at a time until the lowest reaches its lowest note. Its frets have no end."""
THIRTY_SECOND = PPQ // 8
"""A note that ends this close to the next onset is closed up to it."""
SIXTY_FOURTH = PPQ // 16
SIXTY_FOURTHS_MS = 100.0
"""What a 64th grid's error must save on the best of `normalize/grid.py`'s, summed over a beat, as
its penalties are: more than a beat of 16ths played some 30 ms loose saves on a 64th's."""
GRACE_SPAN = PPQ // 4
"""The longest a run of grace notes takes before its main: a longer run, such as 64ths, is notes."""
LET_RING = SLUR_OVERLAP
"""A note that sounds on past the next onset by more than this is let ring. A slurred one sounds on
this far into the next at most."""
GHOST_SHARE = 0.6
"""A drum under this share of its beat's loudest is a ghost note, as Re-perform reads soft hits."""
GRACE = Rhythm(note_value="32nd")
"""How a grace note is written, as in the technique file."""
PITCH_WHEEL = 0xE0

type Kind = Literal["drums", "guitar", "bass", "other"]
INSTRUMENTS: Mapping[Kind, str] = {
    "drums": "drumKit",
    "guitar": "electricGuitar",
    "bass": "electricBass",
    "other": "acousticPiano",
}
"""Guitar Pro's type of instrument for each kind of row, and so its family in the blank project."""
CLEFS: Mapping[Kind, str] = {"drums": "Neutral", "guitar": "G2", "bass": "F4", "other": "G2"}
OCTAVES: Mapping[Kind, int] = {"drums": 0, "guitar": -1, "bass": -1, "other": 0}
"""How far from its sound the score is written, as in real files."""

POWER_CHORD = "An auto power chord is written as its note and the fifth above it"
NO_OVERTONE = (
    "A natural harmonic that no string has as an overtone is written as the note it sounds"
)
ONE_DRUM = "Drums struck at once that Guitar Pro writes as one are one note, the louder"
ONE_STEP = "Notes struck apart that snap to one step of the grid are struck at once"
ON_32NDS = "Notes on a 64th grid are written on the 32nds nearest them"
SHARED_STRING = "Notes struck at once that no string of their own reaches share a string"
NO_SLIDE = "A legato slide into a note with no other note before it on its string is left out"
LATE_TIME = "A time signature after the song's last bar is left out"
LATE_TEMPO = "A tempo after the song's last bar is left out"
DRUM_KIT = tuple(drum.midi for drum in blank().drums)


@dataclass(frozen=True, slots=True, kw_only=True)
class Strings:
    """A row played on strings, in a tuning: by a guitar of `data/guitars/`, whose keyswitches are
    read, or else by a bass, in plain MIDI."""

    tuning: Tuning
    guitar: Guitar | None = None


type Played = Drums | Strings | Literal["other"]
"""What played a row. `other` is plain MIDI for anything with no strings."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Row:
    """A MIDI file, the track it goes in, and what played it."""

    name: str
    song: midi.MidiSong
    played: Played
    grids: Mapping[tuple[int, int], Grid] = field(default_factory=dict[tuple[int, int], Grid])
    """Answers to the `ambiguous_bars` request of a track, given on its first row."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Made:
    """The song, and what was changed, asked or refused, by the row's index."""

    song: Song | None
    """None while a row is asked about or refused."""
    changes: tuple[Change, ...]
    decisions: dict[int, tuple[DecisionRequest, ...]]
    refused: dict[int, str]
    """Why a row with a note that no string of its tuning reaches has no place in the song."""


def from_midi(
    rows: Sequence[Row],
    bpm: float,
    times: Mapping[int, tuple[int, int]] | None = None,
    bpms: Mapping[int, float] | None = None,
) -> Made:
    """The rows as one song at `bpm`, a track for each name, with the time signatures of `times`
    and the tempos of `bpms`, each from the start of its bar, counted from 0 through the time
    signatures before it. One after the song's last bar is left out, and listed.

    Raises `ValueError` for no rows or too many, a tempo out of range, a time signature Guitar Pro
    doesn't take, too many changes, one outside `MAX_BAR` or a tempo for bar 0, which is `bpm`'s, a
    row with no name, rows of one track played differently, or files whose time signatures
    disagree, and `AnswerError` for an answer that doesn't fit.
    """
    if not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError(f"a song takes 1 to {MAX_ROWS} rows, not {len(rows)}")
    times, bpms = dict(times or {}), dict(bpms or {})
    _check_changes(bpm, times, bpms)
    tracks: dict[str, list[int]] = {}
    for index, row in enumerate(rows):
        if not row.name.strip():
            raise ValueError(f"row {index + 1} has no track name")
        tracks.setdefault(row.name, []).append(index)
    signatures = _signatures(rows, times)
    tempos = TempoMap(
        PPQ,
        [0, *(signatures.bar_start(bar) for bar in bpms)],
        [MICROSECONDS_PER_MINUTE / each for each in (bpm, *bpms.values())],
    )
    log = Log()
    decisions: dict[int, tuple[DecisionRequest, ...]] = {}
    refused: dict[int, str] = {}
    made: list[tuple[str, Kind, Tuning, list[_Beat]]] = []
    for name, members in tracks.items():
        kind, tuning = _kind(rows, members)
        hits: list[_Hit] = []
        for index in members:
            row = rows[index]
            if isinstance(row.played, Drums):
                found, asked = _drums(index, row, row.played, log, signatures)
                if asked:
                    decisions[index] = asked
                hits += found
            else:
                hits += _pitched(index, row, log, signatures)
        if any(index in decisions for index in members):
            continue
        grids: dict[tuple[int, int], Grid] = {}
        for index in reversed(members):
            grids.update(rows[index].grids)
        beats, unclear = _beats(hits, kind, signatures, tempos, grids, log)
        if unclear is not None:
            decisions[members[0]] = (unclear,)
        for beat in beats:
            bar = signatures.bar_at(beat.start)
            what = ONE_DRUM if kind == "drums" else UNISON
            for chord in [*beat.graces, beat]:
                chord.hits = _once(chord.hits, what, bar, log)
        if kind == "other":
            lowest = min((hit.note.midi for hit in hits), default=OTHER_TUNING[0])
            octaves = min(max(math.ceil((OTHER_TUNING[0] - lowest) / 12), 0), OTHER_TUNING[0] // 12)
            tuning = tuple(pitch - 12 * octaves for pitch in OTHER_TUNING)
        if kind == "drums":
            for beat in beats:
                for chord in [*beat.graces, beat]:
                    chord.notes = [hit.note for hit in chord.hits]
        else:
            try:
                _place(beats, tuning, MAX_FRET if kind != "other" else 127, log, signatures)
            except _UnreachableError as error:
                refused[error.row] = f"{error} is out of reach of every string of {name[:100]}"
                continue
            _join(beats, log, signatures)
        made.append((name, kind, tuning, beats))
    song = None
    if not decisions and not refused:
        ends = (round(max(row.song.track_ends, default=0) * PPQ / row.song.ppq) for row in rows)
        song = _song(made, signatures, {0: bpm, **bpms}, max(ends))
        for what, changes in ((LATE_TIME, times), (LATE_TEMPO, bpms)):
            for bar in changes:
                if bar >= len(song.master_bars):
                    log.add(what, None, bar)
    return Made(song=song, changes=log.changes(), decisions=decisions, refused=refused)


def _check_changes(
    bpm: float, times: Mapping[int, tuple[int, int]], bpms: Mapping[int, float]
) -> None:
    """Raises `ValueError` for a tempo or a time signature `from_midi` doesn't take, or too many."""
    if not MIN_BPM <= bpm <= MAX_BPM:
        raise ValueError(f"the tempo is {bpm:g} BPM, outside {MIN_BPM} to {MAX_BPM:g}")
    if len(times) + len(bpms) > MAX_CHANGES:
        raise ValueError(f"a song takes up to {MAX_CHANGES} time signature and tempo changes")
    for bar in (*times, *bpms):
        if not 0 <= bar < MAX_BAR:
            raise ValueError(f"a change from bar {bar + 1:,} is outside bars 1 to {MAX_BAR:,}")
    if 0 in bpms:
        raise ValueError("bar 1's tempo is the song's BPM: change it there")
    for bar, (beats, unit) in times.items():
        if not 1 <= beats <= MAX_BEATS or unit not in GP_UNITS:
            raise ValueError(
                f"bar {bar + 1}'s time signature, {beats}/{unit}, isn't one Guitar Pro takes: it "
                f"takes 1 to {MAX_BEATS} beats of 1, 2, 4, 8, 16 or 32"
            )
    for bar, each in bpms.items():
        if not MIN_BPM <= each <= MAX_BPM:
            raise ValueError(
                f"bar {bar + 1}'s tempo is {each:g} BPM, outside {MIN_BPM} to {MAX_BPM:g}"
            )


def _kind(rows: Sequence[Row], members: list[int]) -> tuple[Kind, Tuning]:
    """What plays a track, which every row of it must agree on but for a drum kit."""
    found: set[tuple[Kind, Tuning, str | None]] = set()
    for index in members:
        match rows[index].played:
            case Drums():
                found.add(("drums", (0,) * 6, None))
            case Strings(tuning=tuning, guitar=Guitar(id=guitar)):
                found.add(("guitar", tuning, guitar))
            case Strings(tuning=tuning):
                found.add(("bass", tuning, None))
            case _:
                found.add(("other", OTHER_TUNING, None))
    if len(found) > 1:
        name = rows[members[0]].name[:100]
        raise ValueError(f"the rows of {name} are played by different instruments or tunings")
    kind, tuning, _ = found.pop()
    return kind, tuning


def _signatures(rows: Sequence[Row], times: Mapping[int, tuple[int, int]]) -> TimeSignatureMap:
    """The time signatures the files set, which must agree, until the bar of the first of `times`,
    and from there those of `times`. A file that sets none takes the others', and with none at all
    the song is in 4/4."""
    found: dict[tuple[tuple[Fraction, TimeSignature], ...], int] = {}
    for index, row in enumerate(rows):
        if any(event.meta_type == META_TIME_SIGNATURE for event in row.song.events):
            changes = time_signature_map(row.song).changes
            ppq = row.song.ppq
            found.setdefault(tuple((Fraction(at, ppq), sig) for at, _, sig in changes), index)
    if len(found) > 1:
        first, second = list(found.values())[:2]
        raise ValueError(
            f"rows {first + 1} and {second + 1} are in different time signatures: export them "
            "from one song"
        )
    changes = next(iter(found), ())
    signatures = TimeSignatureMap(PPQ, [(round(at * PPQ), sig) for at, sig in changes])
    # Each from its bar as those before it count them.
    for bar, (beats, unit) in sorted(times.items()):
        line = signatures.bar_start(bar)
        before = [(tick, held) for tick, _, held in signatures.changes if tick < line]
        signatures = TimeSignatureMap(PPQ, [*before, (line, TimeSignature(beats, unit))])
    return signatures


# Reading the rows


type Joins = Literal["hopo", "legato", "shift"]


@dataclass(slots=True)
class _Hit:
    """A note as its row plays it, before it has a place in the score."""

    row: int
    start: float
    """In ticks at `PPQ`."""
    end: float
    note: Note
    """Its pitch as Guitar Pro holds it, the one it sounds for a natural harmonic, and its
    techniques."""
    velocity: int
    level: float | None
    """How loud, as `DYNAMICS` counts it, or None where its velocity plays a technique."""
    beat: dict[str, object] = field(default_factory=dict[str, object])
    """The techniques of its beat."""
    strings: frozenset[int] = frozenset()
    """The strings its chord's keys choose, from 0, the lowest, one of them its own."""
    joins: Joins | None = None
    """What it asks of the note before it on its string: a hammer-on or pull-off, a legato slide
    or a shift slide into it."""


def _level(velocity: int) -> float:
    return 10 * velocity / 127


def _flat(song: midi.MidiSong) -> midi.MidiSong:
    """The song with every track's notes and events in one."""
    return replace(
        song,
        format=0,
        notes=tuple(replace(note, track=0) for note in song.notes),
        events=tuple(replace(event, track=0) for event in song.events),
        track_ends=(max(song.track_ends, default=0),),
    )


def _drums(
    index: int, row: Row, choice: Drums, log: Log, signatures: TimeSignatureMap
) -> tuple[list[_Hit], tuple[DecisionRequest, ...]]:
    """A drum row's hits, as Guitar Pro numbers them, or what its kit leaves to ask, which names
    bars as the song counts them."""
    song = _flat(row.song)
    if not song.notes:
        return [], ()
    timed = [event for event in song.events if event.meta_type != META_TIME_SIGNATURE]
    for tick, _, signature in signatures.changes:
        data = bytes((signature.numerator, signature.denominator.bit_length() - 1, 24, 8))
        at = round(tick * song.ppq / PPQ)
        event = midi.Event(
            track=0, tick=at, status=midi.META, data=data, meta_type=META_TIME_SIGNATURE
        )
        timed.append(event)
    remapped = remap(
        replace(song, events=tuple(timed)),
        choice.kit,
        find_kit(DRUMS_KIT),
        track=0,
        unmapped=choice.unmapped,
        substitutions=choice.substitutions,
    )
    if remapped.decisions:
        return [], remapped.decisions
    scale = PPQ / song.ppq
    for what, notes in swapped(song.notes, choice.kit, choice.unmapped, remapped.report, "written"):
        for note in notes:
            log.add(what, index, signatures.bar_at(round(note.start * scale)))
    return [
        _Hit(
            row=index,
            start=note.start * scale,
            end=note.end * scale,
            note=Note(
                midi=note.pitch,
                string=0,
                fret=note.pitch,
                instrument_articulation=DRUM_KIT.index(note.pitch),
            ),
            velocity=note.velocity,
            level=_level(note.velocity),
        )
        for note in remapped.song.notes
    ], ()


KEYED: Mapping[ReadAs, tuple[dict[str, object], dict[str, object]]] = {
    "plain": ({}, {}),
    "stroke down": ({}, {"pick_stroke": "Down"}),
    "stroke up": ({}, {"pick_stroke": "Up"}),
    "palm mute": ({"palm_muted": True}, {}),
    "palm mute up": ({"palm_muted": True}, {"pick_stroke": "Up"}),
    "dead note": ({"muted": True}, {}),
    "dead note down": ({"muted": True}, {"pick_stroke": "Down"}),
    "dead note up": ({"muted": True}, {"pick_stroke": "Up"}),
    "slap": ({}, {"slapped": True}),
    "pop": ({}, {"popped": True}),
    "tremolo": ({}, {"tremolo": "1/8"}),
    "pinch harmonic": ({"harmonic": True, "harmonic_type": "Pinch", "harmonic_fret": 12.0}, {}),
    "hammer-on": ({"hopo_destination": True}, {}),
    "bend fast": ({"bended": True}, {}),
    "bend slow": ({"bended": True}, {}),
}
"""The note's and the beat's techniques each key gives. The rest are worked out below."""
NOTHING: tuple[dict[str, object], dict[str, object]] = ({}, {})
SLIDES: Mapping[ReadAs, int] = {
    "pick scrape": 64,
    "slide in from below": 16,
    "slide in from above": 32,
    "slide out down": 4,
    "slide out up": 8,
}
BENDS: Mapping[ReadAs, float] = {"bend fast": 25.0, "bend slow": 100.0}
"""Where 16 and 17 reach a whole tone, as a share of the note: this app's, unheard."""
JOINS: Mapping[ReadAs, Joins] = {
    "hammer-on": "hopo",
    "legato slide": "legato",
    "slide in from below": "shift",
    "slide in from above": "shift",
}


def _pitched(index: int, row: Row, log: Log, signatures: TimeSignatureMap) -> list[_Hit]:
    """A row's notes, with what its guitar's keys and the pitch wheel say of each."""
    song = _flat(row.song)
    guitar = row.played.guitar if isinstance(row.played, Strings) else None
    scale = PPQ / song.ppq
    keys: list[midi.Note] = []
    strings: list[midi.Note] = []
    played: list[midi.Note] = []
    for note in song.notes:
        if guitar is not None and note.pitch < guitar.lowest:
            keys.append(note)
        elif guitar is not None and note.pitch in guitar.strings:
            strings.append(note)
        else:
            played.append(note)
    wheels = _wheels(song)
    held = _held(keys, played)
    numbers = _numbers(strings, played, guitar, round(SLUR_EARLY / scale)) if guitar else ()
    hits: list[_Hit] = []
    for place, note in enumerate(played):
        bar = signatures.bar_at(round(note.start * scale))
        hit = _Hit(
            row=index,
            start=note.start * scale,
            end=note.end * scale,
            note=Note(midi=note.pitch),
            velocity=note.velocity,
            level=_level(note.velocity),
        )
        fields: dict[str, object] = {}
        slide = 0
        techniques: list[ReadAs] = []
        if guitar is not None:
            fields["midi"] = note.pitch - guitar.transpose
            count = len(_tuning(row))
            hit.strings = frozenset(count - number for number in numbers[place] if number <= count)
            if note.velocity <= guitar.softest:
                hit.level = DYNAMICS["PPP"]
            techniques = [guitar.read[key] for key in held[place]]
            for technique in techniques:
                own, beat = KEYED.get(technique, NOTHING)
                fields |= own
                hit.beat |= beat
                slide |= SLIDES.get(technique, 0)
                hit.joins = JOINS.get(technique) or hit.joins
                if technique in BENDS:
                    fields["bend"] = Curve(
                        origin_value=0,
                        origin_offset=0,
                        destination_value=100,
                        destination_offset=BENDS[technique],
                    )
                elif technique == "natural harmonic":
                    sounds = note.pitch - guitar.transpose + guitar.natural_harmonic_above
                    fields |= {"midi": sounds, "harmonic": True, "harmonic_type": "Natural"}
            if not held[place]:
                fields |= _banded(note.velocity, guitar, hit)
        bend, vibrato = _bent(wheels.get(note.channel), note.start, note.end)
        if bend is not None:
            fields |= {"bended": True, "bend": bend}
        if slide:
            fields["slide"] = slide
        hit.note = hit.note.model_copy(update=fields | {"vibrato": vibrato})
        hits.append(hit)
        if "power chord" in techniques:
            log.add(POWER_CHORD, index, bar)
            fifth = hit.note.model_copy(update={"midi": hit.note.midi + 7})
            hits.append(replace(hit, note=fifth, strings=frozenset(), beat=dict(hit.beat)))
    return hits


def _tuning(row: Row) -> Tuning:
    return row.played.tuning if isinstance(row.played, Strings) else OTHER_TUNING


def _banded(velocity: int, guitar: Guitar, hit: _Hit) -> dict[str, object]:
    """The technique a velocity plays on the guitar, with no keyswitch held."""
    if velocity > guitar.loudest:
        return dict(KEYED["pinch harmonic"][0])
    if velocity >= guitar.softest:
        return {}
    hit.level = None
    return {"muted": True} if velocity <= guitar.dead else {"palm_muted": True}


def _held(keys: list[midi.Note], notes: list[midi.Note]) -> list[list[int]]:
    """The keys held as each note starts."""
    keys = sorted(keys, key=lambda key: key.start)
    held: list[list[int]] = [[] for _ in notes]
    active: list[midi.Note] = []
    after = 0
    for place in sorted(range(len(notes)), key=lambda place: notes[place].start):
        at = notes[place].start
        while after < len(keys) and keys[after].start <= at:
            active.append(keys[after])
            after += 1
        active = [key for key in active if key.end > at]
        held[place] = [key.pitch for key in active]
    return held


def _numbers(
    keys: list[midi.Note], notes: list[midi.Note], guitar: Guitar, early: int
) -> list[tuple[int, ...]]:
    """The strings each note's chord's keys choose, as the guitar counts them from 1, the highest.
    A key is pressed at its note's tick or just before, and goes with the first notes struck after
    it. A chord's keys are its notes' only when there is one for each, in an order `_fingered`
    chooses."""
    keys = sorted(keys, key=lambda key: key.start)
    starts = [key.start for key in keys]
    chords: defaultdict[int, list[int]] = defaultdict(list)
    for place, note in enumerate(notes):
        chords[note.start].append(place)
    numbers: list[tuple[int, ...]] = [()] * len(notes)
    used = 0
    for at, chord in sorted(chords.items()):
        first = max(bisect_right(starts, at - early), used)
        used = max(bisect_right(starts, at), used)
        pressed = keys[first:used]
        chosen = tuple(sorted({guitar.strings.index(key.pitch) + 1 for key in pressed}))
        if len(chosen) == len(chord):
            for place in chord:
                numbers[place] = chosen
    return numbers


type _Wheel = tuple[list[int], list[float]]
"""The ticks where the pitch wheel moves, and where it goes, in semitones."""


def _wheels(song: midi.MidiSong) -> dict[int, _Wheel]:
    """Each channel's pitch wheel."""
    found: dict[int, _Wheel] = {}
    for event in song.events:
        if event.status & 0xF0 == PITCH_WHEEL and len(event.data) >= 2:
            ticks, values = found.setdefault(event.status & 0x0F, ([], []))
            value = (event.data[0] | event.data[1] << 7) - 8192
            ticks.append(event.tick)
            values.append(value / 8192 * WHEEL_RANGE)
    return found


def _bent(wheel: _Wheel | None, start: int, end: int) -> tuple[Curve | None, Strength | None]:
    """What the wheel does to a note: a vibrato where it turns back and forth, else a bend along
    the points where it starts, turns and ends."""
    if wheel is None:
        return None, None
    ticks, values = wheel
    first, after = bisect_right(ticks, start), bisect_left(ticks, end)
    at = [start, *ticks[first:after]]
    went = [values[first - 1] if first else 0.0, *values[first:after]]
    if not any(went):
        return None, None
    turns = [
        place
        for place in range(1, len(went) - 1)
        if (went[place] - went[place - 1]) * (went[place + 1] - went[place]) < 0
    ]
    if len(turns) >= 3:
        depth = (max(went) - min(went)) / 2
        return None, "Slight" if depth <= sum(
            depth for depth, _ in VIBRATO.values()
        ) / 2 else "Wide"

    def offset(tick: int) -> float:
        return round(100 * (tick - start) / max(end - start, 1), 1)

    bend = Curve(
        origin_value=round(went[0] * 50, 1),
        origin_offset=0,
        destination_value=round(went[-1] * 50, 1),
        destination_offset=offset(at[-1]) if len(at) > 1 else 100,
    )
    if turns:
        peak = turns[0]
        held = peak
        while held + 1 < len(went) and went[held + 1] == went[peak]:
            held += 1
        bend = bend.model_copy(
            update={
                "middle_value": round(went[peak] * 50, 1),
                "middle_offset1": offset(at[peak]),
                "middle_offset2": offset(at[held + 1] if held + 1 < len(at) else at[held]),
            }
        )
    return bend, None


# Onsets, lengths and beats


@dataclass(slots=True)
class _Beat:
    """The notes of a track struck at one tick, and the graces before them."""

    start: int
    end: int
    hits: list[_Hit]
    graces: "list[_Beat]" = field(default_factory=list["_Beat"])
    """The grace notes before it, a beat for each set struck at once."""
    notes: list[Note] = field(default_factory=list[Note])
    """The hits as they are written, once they have their strings."""
    fields: dict[str, object] = field(default_factory=dict[str, object])


def _beats(
    hits: list[_Hit],
    kind: Kind,
    signatures: TimeSignatureMap,
    tempos: TempoMap,
    grids: Mapping[tuple[int, int], Grid],
    log: Log,
) -> tuple[list[_Beat], DecisionRequest | None]:
    """A track's beats in one voice, their onsets on the grid and how long each lasts, and the
    request for the beats whose grid is unclear. A beat that a 64th grid fits better, unless its
    grid is answered, has its onsets on the 32nd's points, the earlier where one is halfway, and
    isn't asked, but listed. Onsets that snap to one tick are one beat, and listed. An answer to a
    beat whose notes are all grace notes of a later one is left out."""
    if not hits:
        if grids:
            snap(np.zeros(0), np.zeros(0), beat_windows(signatures, 1), tempos, grids)
        return [], None
    drums = kind == "drums"
    hits.sort(key=lambda hit: (hit.start, hit.note.midi, hit.row))
    starts = np.array([hit.start for hit in hits])
    ms = tempos.ticks_to_ms(starts)
    grace_of = _graces(hits, ms, tempos, drums=drums)
    onset_of, onset_ms = _onsets(hits, ms, grace_of, tempos, drums=drums)
    last = max(max(hit.end for hit in hits), float(tempos.ms_to_tick(float(onset_ms.max()))))
    windows = beat_windows(signatures, signatures.bar_start(signatures.bar_at(int(last)) + 2) + 1)
    ticks = tempos.ms_to_ticks(onset_ms)
    played = np.maximum(np.searchsorted(windows.starts, ticks, side="right") - 1, 0)
    # A beat none of whose notes is struck on it, its notes graces at this tempo, has nothing an
    # answer given at another tempo could place.
    hit_in = np.maximum(np.searchsorted(windows.starts, starts, side="right") - 1, 0)
    struck_off = np.setdiff1d(hit_in, played)
    unused = {(int(windows.bars[at]), int(windows.numbers[at])) for at in struck_off}
    grids = {key: grid for key, grid in grids.items() if key not in unused}
    sixty_fourths = _sixty_fourths(
        snap(ticks, onset_ms, windows, tempos, grids), ticks, onset_ms, tempos
    )
    fine = np.array(
        [(int(windows.bars[at]), int(windows.numbers[at])) in sixty_fourths for at in played],
        dtype=bool,
    )
    snapped = snap(ticks[~fine], onset_ms[~fine], windows, tempos, grids)
    placed = np.zeros(len(ticks), dtype=np.int64)
    placed[~fine] = snapped.ticks
    for at in np.flatnonzero(fine):
        start, end = int(windows.starts[played[at]]), int(windows.ends[played[at]])
        count = max((end - start) // THIRTY_SECOND, 1)
        step = (end - start) / count
        point = math.ceil((ticks[at] - start) / step - 0.5)  # halfway goes to the earlier
        placed[at] = start + round(min(max(point, 0), count) * step)
    by_tick: dict[int, _Beat] = {}
    onset_at: dict[int, int] = {}
    for place, hit in enumerate(hits):
        if onset_of[place] >= 0:
            tick = int(placed[onset_of[place]])
            by_tick.setdefault(tick, _Beat(start=tick, end=tick, hits=[])).hits.append(hit)
            if fine[onset_of[place]]:
                log.add(ON_32NDS, hit.row, signatures.bar_at(tick))
            elif onset_at.setdefault(tick, onset_of[place]) != onset_of[place]:
                log.add(ONE_STEP, hit.row, signatures.bar_at(tick))
    beats = sorted(by_tick.values(), key=lambda beat: beat.start)
    onsets = [beat.start for beat in beats]
    graces: defaultdict[int, list[_Hit]] = defaultdict(list)
    for place, main in enumerate(grace_of):
        if main is not None:
            graces[int(placed[onset_of[main]])].append(hits[place])
    for tick, found in graces.items():
        by_tick[tick].graces = _grace_beats(found, tempos, drums=drums)
    struck: defaultdict[int, list[int]] = defaultdict(list)
    for tick in onsets:
        place = int(np.searchsorted(windows.starts, tick, side="right")) - 1
        struck[int(windows.starts[place])].append(tick)
    for place, beat in enumerate(beats):
        beat.hits.sort(key=lambda hit: hit.note.midi)
        for hit in beat.hits:
            beat.fields |= hit.beat
        after = onsets[place + 1] if place + 1 < len(onsets) else None
        if drums:
            line = signatures.bar_start(signatures.bar_at(beat.start) + 1)
            beat.end = min(line, after) if after is not None else line
            continue
        if after is not None:
            # A brushed beat's last note is struck later than its onset, and a slur's origin is
            # held into the note on its string.
            later = [hit.start for hit in beats[place + 1].hits]
            for hit in beat.hits:
                if hit.end - after - (max(later) - min(later)) > LET_RING:
                    hit.note = hit.note.model_copy(update={"let_ring": True})
        ends = max(hit.end for hit in beat.hits)
        end = max(_end(ends, windows, struck, tempos), beat.start + THIRTY_SECOND)
        if after is not None and max(end, ends) >= after - THIRTY_SECOND:
            end = after
        beat.end = end
    return beats, ambiguous_request(snapped.beats)


def _sixty_fourths(
    snapped: Snapped, ticks: FloatArray, ms: FloatArray, tempos: TempoMap
) -> set[tuple[int, int]]:
    """The unanswered beats, by bar and place, that a 64th grid fits better than
    `normalize/grid.py`'s, by its measure: each onset's error to its nearest point, summed, and a
    penalty, `SIXTY_FOURTHS_MS`."""
    errors = np.zeros(len(snapped.beats))
    for at, number in enumerate(snapped.beat_of):
        beat = snapped.beats[int(number)]
        count = max((beat.end - beat.start) // SIXTY_FOURTH, 1)
        step = (beat.end - beat.start) / count
        point = beat.start + min(max(round((ticks[at] - beat.start) / step), 0), count) * step
        errors[number] += abs(ms[at] - tempos.tick_to_ms(point))
    return {
        (beat.bar, beat.beat)
        for number, beat in enumerate(snapped.beats)
        if not beat.answered
        and errors[number] + SIXTY_FOURTHS_MS < min(c for c in beat.costs if c is not None)
    }


def _end(tick: float, windows: Beats, struck: Mapping[int, list[int]], tempos: TempoMap) -> int:
    """Where a note that ends at `tick` is written to end: on the grid of the beat it ends in that
    has every onset of that beat, as `normalize/grid.py` chooses, the simplest unless another is
    nearer by more than its penalty."""
    place = min(
        max(int(np.searchsorted(windows.starts, tick, side="right")) - 1, 0), len(windows) - 1
    )
    start, end = int(windows.starts[place]), int(windows.ends[place])
    denominator = int(windows.denominators[place])
    length = 4 * PPQ // denominator
    at = tempos.tick_to_ms(tick)
    best: tuple[float, int] | None = None
    for grid in GRIDS:
        count = steps(grid, denominator) or (1 if applies(grid, denominator) else 0)
        if not count or any((onset - start) * count % length for onset in struck.get(start, ())):
            continue
        point = min(start + round(round((tick - start) * count / length) * length / count), end)
        cost = abs(at - tempos.tick_to_ms(point)) + PENALTY_MS[grid]
        if best is None or cost < best[0]:
            best = cost, point
    return start if best is None else best[1]


def _graces(hits: list[_Hit], ms: FloatArray, tempos: TempoMap, *, drums: bool) -> list[int | None]:
    """For each hit that is a grace, the place of its main: a hit on its drum, or for a note the
    next one struck, from `UNISON_MS` to under `GRACE_MS` later, by a gap that isn't a step of a
    grid. A note must end by then, or be slurred into it. A run that starts more than
    `GRACE_SPAN` before its main is notes."""
    main_of: list[int | None] = [None] * len(hits)
    following: dict[int, int] = {}
    if drums:
        by_drum: defaultdict[int, list[int]] = defaultdict(list)
        for place, hit in enumerate(hits):
            by_drum[hit.note.midi].append(place)
        for places in by_drum.values():
            following.update(pairwise(places))
    else:
        for place in range(len(hits)):
            later = bisect_left(ms, ms[place] + UNISON_MS)
            overlap = LET_RING if later < len(hits) and hits[later].joins else 1
            if later < len(hits) and hits[place].end <= hits[later].start + overlap:
                following[place] = later
    for earlier, later in sorted(following.items(), reverse=True):
        gap = float(ms[later] - ms[earlier])
        # At the tempo the gap is played at, which one from the later note's bar on isn't.
        if UNISON_MS <= gap < GRACE_MS and not grid_like(gap, round(hits[earlier].start), tempos):
            main_of[earlier] = main_of[later] if main_of[later] is not None else later
    first: dict[int, float] = {}
    for place, main in enumerate(main_of):
        if main is not None:
            first[main] = min(first.get(main, hits[place].start), hits[place].start)
    return [
        None if main is None or hits[main].start - first[main] > GRACE_SPAN else main
        for main in main_of
    ]


def _sounding(hit: _Hit, chord: Iterable[_Hit]) -> bool:
    """Whether a chord's notes still sound as `hit` is struck, and for a slurred one past its
    middle: `to_midi.py` holds a slur's origin at most halfway into it, and a chord's notes to its
    end."""
    middle = (hit.start + hit.end) / 2 if hit.joins else hit.start + 1
    return all(other.end > middle for other in chord)


def _grace_beats(graces: list[_Hit], tempos: TempoMap, *, drums: bool) -> list[_Beat]:
    """The grace notes before one beat, a beat for each set struck at once: within the limb window
    of the first, each on a drum or pitch of its own, and for a note while those before it still
    sound."""
    found: list[_Beat] = []
    for hit in sorted(graces, key=lambda hit: (hit.start, hit.note.midi)):
        chord = found[-1].hits if found else []
        if not (
            chord
            and tempos.tick_to_ms(hit.start) - tempos.tick_to_ms(chord[0].start)
            < _window(chord[0], tempos)
            and all(other.note.midi != hit.note.midi for other in chord)
            and (drums or _sounding(hit, chord))
        ):
            found.append(_Beat(start=round(hit.start), end=round(hit.end), hits=[]))
        found[-1].hits.append(hit)
    return found


def _onsets(
    hits: list[_Hit],
    ms: FloatArray,
    grace_of: list[int | None],
    tempos: TempoMap,
    *,
    drums: bool,
) -> tuple[list[int], FloatArray]:
    """Each hit's onset, -1 for a grace, and each onset's time in milliseconds: the mean of hits
    on different drums or pitches within the limb window of the first. A chord strummed so that
    each note comes under `GRACE_MS` after the one before, while those before still sound, is
    one onset at its first note, brushed up or down. A slurred note is in it while none of them is
    the note it is slurred from."""
    onset_of = [-1] * len(hits)
    times: list[float] = []
    group: list[int] = []

    def close() -> None:
        if not group:
            return
        spread = float(ms[group[-1]] - ms[group[0]])
        brushed = spread > _window(hits[group[0]], tempos)
        times.append(float(ms[group[0]]) if brushed else float(np.mean(ms[group])))
        pitches = [hits[place].note.midi for place in group]
        if brushed and not drums and len(set(pitches)) > 1:
            ways = {"Down": sorted(pitches), "Up": sorted(pitches, reverse=True)}
            for way, order in ways.items():
                if pitches == order:
                    for place in group:
                        hits[place].beat["brush"] = way

    for place, hit in enumerate(hits):
        if grace_of[place] is not None:
            continue
        at = float(ms[place])
        if group:
            first, before = float(ms[group[0]]), float(ms[group[-1]])
            same = any(hits[other].note.midi == hit.note.midi for other in group)
            near = at - first < _window(hits[group[0]], tempos) and (
                drums or all(hits[o].end > hit.start + 1 for o in group)
            )
            strummed = (
                not drums and at - before < GRACE_MS and _sounding(hit, (hits[o] for o in group))
            )
            if not ((near or strummed) and not (same and at - first >= UNISON_MS)):
                close()
                group = []
        group.append(place)
        onset_of[place] = len(times)
    close()
    return onset_of, np.array(times)


def _window(hit: _Hit, tempos: TempoMap) -> float:
    """`LIMB_MS`, or half a 32nd where that is shorter. Notes under it after the first of a chord
    are in it, so notes a 64th apart are not."""
    return min(LIMB_MS, tempos.ms_per_tick(hit.start) * PPQ / 16)


def _once(hits: list[_Hit], what: str, bar: int, log: Log) -> list[_Hit]:
    """The hits with one note on each pitch or drum, the louder, and the rest listed."""
    kept: dict[int, _Hit] = {}
    for hit in hits:
        other = kept.get(hit.note.midi)
        if other is not None:
            log.add(what, hit.row, bar)
            if hit.velocity <= other.velocity:
                continue
        kept[hit.note.midi] = hit
    return list(kept.values())


# Strings and frets


class _UnreachableError(ValueError):
    """A note no string of a tuning reaches."""

    def __init__(self, hit: _Hit, bar: int) -> None:
        super().__init__(f"a note in bar {bar + 1}")
        self.row = hit.row


OVERTONES = ((12, 12.0), (19, 7.0), (24, 5.0), (28, 4.0), (31, 3.2), (34, 5.8), (36, 2.4))
"""How far above its string each overtone from the second to the eighth sounds, and the place on
the string Guitar Pro's files play it at, from section 4 of the plan, where `harmonic_pitch` hears
it."""

type _Option = tuple[int, int, float | None]
"""A string, a fret, and for a natural harmonic its place."""
EVERY_WAY = 8
"""The most notes a chord has for every way of playing it to be weighed. Each way to set some
aside is weighed, so a larger one, as merged rows may make, takes its strings in order."""


def _natural(note: Note) -> bool:
    return note.harmonic and note.harmonic_type == "Natural"


def _options(hit: _Hit, tuning: Tuning, top: int) -> list[_Option]:
    """Where a note can be played: on any string that reaches it. A natural harmonic is played at
    the place of its lowest overtone a string has, or on a string its keys choose."""
    pitch = hit.note.midi
    if _natural(hit.note):
        found: list[_Option] = [
            (string, round(place), place)
            for above, place in OVERTONES
            for string, open_ in enumerate(tuning)
            if open_ + above == pitch and round(place) <= top
        ]
        keyed = [option for option in found if option[0] in hit.strings]
        return [*keyed, *(option for option in found[:1] if option not in keyed)]
    return [(s, pitch - o, None) for s, o in enumerate(tuning) if 0 <= pitch - o <= top]


def _place(
    beats: list[_Beat], tuning: Tuning, top: int, log: Log, signatures: TimeSignatureMap
) -> None:
    """Give each note its string and fret: a string its chord's keys choose where one reaches it,
    else the choice nearest the hand in the chords before and after it, then the lowest frets,
    with a chord's notes on strings of their own, in the order of their pitches, and within a
    four-fret stretch where possible. Where the hand is after a chord, coming to it from the end,
    is found first, carried over open strings."""
    chords: list[tuple[_Beat, int, list[list[_Option]]]] = []
    for beat in beats:
        bar = signatures.bar_at(beat.start)
        for chord in [*beat.graces, beat]:
            for hit in chord.hits:
                if _natural(hit.note) and not _options(hit, tuning, top):
                    log.add(NO_OVERTONE, hit.row, bar)
                    update = {"harmonic": False, "harmonic_type": None}
                    hit.note = hit.note.model_copy(update=update)
            options = [_options(hit, tuning, top) for hit in chord.hits]
            for hit, found in zip(chord.hits, options, strict=True):
                if not found:
                    raise _UnreachableError(hit, bar)
            chords.append((chord, bar, options))
    after: list[float | None] = [None] * (len(chords) + 1)
    for place in range(len(chords) - 1, -1, -1):
        later = after[place + 1]
        _, at, _ = _fingered(
            chords[place][0].hits, chords[place][2], 0.0 if later is None else later
        )
        after[place] = later if at is None else at
    hand: float | None = None
    for index, (chord, bar, options) in enumerate(chords):
        around = [at for at in (hand, after[index + 1]) if at is not None]
        aim = sum(around) / len(around) if around else 0.0
        chosen, at, shared = _fingered(chord.hits, options, aim)
        hand = hand if at is None else at
        if shared:
            log.add(SHARED_STRING, chord.hits[0].row, bar)
        chord.notes = [
            hit.note.model_copy(
                update={"midi": tuning[string] + fret, "string": string, "fret": fret}
                | ({"harmonic_fret": place} if place is not None else {})
            )
            for hit, (string, fret, place) in zip(chord.hits, chosen, strict=True)
        ]


def _fingered(
    chord: list[_Hit], options: list[list[_Option]], hand: float
) -> tuple[list[_Option], float | None, bool]:
    """Each note's option, where the hand is after them, None on open strings, and whether some
    share a string: as few
    as can, each where the hand is nearest. The others are on strings of their own, in the order
    of their pitches unless keys choose every one, and then as many as can on strings their keys
    choose, within a four-fret stretch, moving the hand least, on the lowest frets and strings."""
    order = sorted(range(len(chord)), key=lambda place: chord[place].note.midi)
    crossed = all(hit.strings for hit in chord)
    if len(chord) > EVERY_WAY:
        return _in_order(chord, options, hand, order, crossed)
    for count in range(len(chord)):
        best: tuple[tuple[object, ...], list[_Option]] | None = None
        for aside in combinations(order, count):
            rest = [place for place in order if place not in aside]
            for own in _own(rest, options, crossed):
                for place in aside:
                    own[place] = min(options[place], key=lambda each: (abs(each[1] - hand), each))
                chosen = [own[place] for place in range(len(chord))]
                strings = tuple(sorted(string for string, _, _ in chosen))
                unkeyed = sum(
                    bool(hit.strings) and string not in hit.strings
                    for hit, (string, _, _) in zip(chord, chosen, strict=True)
                )
                reach = _reach(chosen, hand)
                score = (unkeyed, *reach, sum(fret for _, fret, _ in chosen), strings)
                if best is None or score < best[0]:
                    best = score, chosen
        if best is not None:
            fretted = [fret for _, fret, place in best[1] if fret and place is None]
            return best[1], sum(fretted) / len(fretted) if fretted else None, count > 0
    raise AssertionError("a chord of one note has a string of its own")


def _in_order(
    chord: list[_Hit], options: list[list[_Option]], hand: float, order: list[int], crossed: bool
) -> tuple[list[_Option], float | None, bool]:
    """`_fingered` for a chord of more than `EVERY_WAY` notes, in time that grows with its size:
    in the order of their pitches, each note on the lowest string of its own above the one before,
    any free one where keys choose every string, one its keys choose first. Where a note's strings
    are a range, as in every tuning here, that is as many as can be. The rest are where the hand is
    nearest."""
    chosen: dict[int, _Option] = {}
    taken: set[int] = set()
    below = -1
    for place in order:
        keys = chord[place].strings
        free = [o for o in options[place] if o[0] not in taken and (crossed or o[0] > below)]
        if free:
            chosen[place] = min(free, key=lambda each: (bool(keys) and each[0] not in keys, each))
            taken.add(chosen[place][0])
            below = chosen[place][0]
        else:
            chosen[place] = min(options[place], key=lambda each: (abs(each[1] - hand), each))
    found = [chosen[place] for place in range(len(chord))]
    fretted = [fret for _, fret, place in found if fret and place is None]
    return found, sum(fretted) / len(fretted) if fretted else None, len(taken) < len(chord)


def _own(
    places: list[int], options: list[list[_Option]], crossed: bool
) -> Iterable[dict[int, _Option]]:
    """Each way to give the notes at `places`, in the order of their pitches, strings of their
    own: each on a higher string than the one before unless `crossed`."""
    if not places:
        yield {}
        return
    *before, last = places
    for found in _own(before, options, crossed):
        below = max((found[place][0] for place in before), default=-1)
        taken = {found[place][0] for place in before}
        for option in options[last]:
            if option[0] not in taken and (crossed or option[0] > below):
                yield found | {last: option}


def _reach(chosen: Iterable[_Option], hand: float) -> tuple[bool, float, float]:
    """Whether the notes are past a four-fret stretch, how far the hand moves, and where to."""
    fretted = [fret for _, fret, place in chosen if fret and place is None]
    if not fretted:
        return False, 0.0, hand
    at = sum(fretted) / len(fretted)
    return max(fretted) - min(fretted) > 3, round(abs(at - hand), 6), at


def _join(beats: list[_Beat], log: Log, signatures: TimeSignatureMap) -> None:
    """Join each slurred or slid note to the one before it on its string, as `to_midi.py` plays
    them, while no rest comes between. A slide into a note with none there is a slide in, a
    hammered or pulled one is picked, and listed, and a legato slide is left out, and listed."""
    before: dict[int | None, tuple[list[Note], int]] = {}
    end = 0
    for beat in beats:
        if beat.start != end:
            before = {}
        end = beat.end
        for chord in [*beat.graces, beat]:
            for place, hit in enumerate(chord.hits):
                note = chord.notes[place]
                found = before.get(note.string)
                if hit.joins == "hopo" and found is None:
                    log.add(NO_ORIGIN, hit.row, signatures.bar_at(beat.start))
                    chord.notes[place] = note.model_copy(update={"hopo_destination": False})
                if hit.joins == "legato" and found is None:
                    log.add(NO_SLIDE, hit.row, signatures.bar_at(beat.start))
                if hit.joins is None or found is None:
                    continue
                notes, origin = found
                first = notes[origin]
                match hit.joins:
                    case "hopo":
                        notes[origin] = first.model_copy(update={"hopo_origin": True})
                    case "legato":
                        notes[origin] = first.model_copy(update={"slide": first.slide | 2})
                    case "shift":
                        notes[origin] = first.model_copy(update={"slide": first.slide | 1})
                        chord.notes[place] = note.model_copy(update={"slide": note.slide & ~48})
            before |= {note.string: (chord.notes, place) for place, note in enumerate(chord.notes)}


# Writing the song


NAMES = {level: name for name, level in DYNAMICS.items()}
PLAIN_VALUES = sorted(
    (
        (
            size * (2 - Fraction(1, 2**dots)),
            Rhythm.model_validate({"note_value": value, "augmentation_dot": dots}),
        )
        for value, size in NOTE_VALUES.items()
        for dots in (0, 1)
    ),
    key=lambda each: each[0],
    reverse=True,
)
TRIPLET_VALUES = [
    (size * Fraction(2, 3), Rhythm.model_validate({"note_value": value, "primary_tuplet": (3, 2)}))
    for value, size in NOTE_VALUES.items()
]
"""Every value written, longest first, plain and dotted, and in triplets."""
END = {"hopo_origin"}
"""What a note's last tie holds: also the slides out and to the next note."""
CARRIED = ("vibrato", "let_ring", "palm_muted")
"""What each tie of a note holds."""
ACCENTS = {1: 8, 2: 4}
"""The accent of a note one level louder than its dynamic, and the heavy accent of two."""


def _values(ticks: int) -> list[tuple[int, Rhythm]]:
    """The values a length is written with, longest first, each with its ticks: plain where it is a
    whole number of 256ths, and else in triplets."""
    length = Fraction(ticks, PPQ)
    table = PLAIN_VALUES if length % Fraction(1, 64) == 0 else TRIPLET_VALUES
    found: list[tuple[int, Rhythm]] = []
    while length > 0:
        fit = next(((size, rhythm) for size, rhythm in table if size <= length), None)
        if fit is None:
            break
        found.append((round(fit[0] * PPQ), fit[1]))
        length -= fit[0]
    return found


DRUM_LEVELS = {min(round(127 * level / 10), 127): level for level in range(11, 1, -1)}
"""Each velocity `to_midi.py` strikes a drum at, but a ghost, with the lowest level that plays it,
a dynamic's with an accent or a heavy accent."""
GHOST_LEVELS = {
    max(round(velocity * DRUM_GHOST), 1): level for velocity, level in DRUM_LEVELS.items()
}
"""Each velocity it plays a drum's ghost at, with the level that plays it. 51 is in both."""


def _loud(beat: _Beat, bar_level: int, drums: bool, main: int = 0, exact: bool = False) -> None:
    """The beat's dynamic: the bar's, with an accent, a heavy accent or, but on a drum, a ghost on
    each note a level or two from it, or else the loudest that writes every note so, or the
    loudest note's. A drum under `GHOST_SHARE` of the beat's loudest, of the bar's dynamic, or for
    a grace note of its main's loudest velocity, `main`, is a ghost. Where `exact`, a drum at a
    velocity only a ghost has is a ghost, one only a struck drum has isn't, 51 is either, and
    every ghost is at the beat's dynamic, or an accent or two above, where one dynamic writes the
    beat so."""
    loudest = max(hit.velocity for hit in beat.hits)
    against = max(loudest, main, bar_level * 127 / 10)
    ghosts = [drums and hit.velocity < GHOST_SHARE * against for hit in beat.hits]
    marks = range(0, 3) if drums else range(-1, 3)
    levels = [
        None if ghost or hit.level is None else round(hit.level)
        for hit, ghost in zip(beat.hits, ghosts, strict=True)
    ]
    own = _dynamic(levels, ghosts, bar_level, marks)
    # 51, in both tables, is read as the share has it, then struck, then a ghost.
    for reading in (None, False, True) if exact else ():
        held = [
            hit.velocity in GHOST_LEVELS
            and (hit.velocity not in DRUM_LEVELS or (ghost if reading is None else reading))
            for hit, ghost in zip(beat.hits, ghosts, strict=True)
        ]
        wanted: list[int | None] = [
            (GHOST_LEVELS if ghost else DRUM_LEVELS)[hit.velocity]
            for hit, ghost in zip(beat.hits, held, strict=True)
        ]
        fits = _dynamic(wanted, held, bar_level, marks)
        if fits is not None:
            ghosts, levels, own = held, wanted, fits
            break
    if own is None:
        known = [level for level in levels if level is not None]
        own = min(max([*known, DYNAMICS["PPP"]]), DYNAMICS["FFF"])
    beat.fields["dynamic"] = NAMES[own]
    for place, (level, ghost) in enumerate(zip(levels, ghosts, strict=True)):
        louder = 0 if level is None else level - own
        update: dict[str, object] = {}
        if ghost or (louder == -1 and not drums):
            update["anti_accent"] = "Normal"
        if louder in ACCENTS:
            update["accent"] = beat.notes[place].accent | ACCENTS[louder]
        beat.notes[place] = beat.notes[place].model_copy(update=update)


def _dynamic(
    levels: Sequence[int | None], ghosts: Sequence[bool], bar_level: int, marks: range
) -> int | None:
    """The first of the bar's dynamic and those from the loudest level down that writes each
    level with a mark a note can have, a ghost at the dynamic itself where one can, or None."""
    known = [
        (level, ghost) for level, ghost in zip(levels, ghosts, strict=True) if level is not None
    ]
    top = min(max([level for level, _ in known] + [DYNAMICS["PPP"]]), DYNAMICS["FFF"])
    for ghostly in (range(0, 1), marks):
        for at in (bar_level, *range(top, DYNAMICS["PPP"] - 1, -1)):
            if all(level - at in (ghostly if ghost else marks) for level, ghost in known):
                return at
    return None


def _dynamics(beats: list[_Beat], signatures: TimeSignatureMap, drums: bool) -> dict[int, int]:
    """Each bar's dynamic, and each beat's. A bar's is the level that writes the most of its beats
    with no dynamic of their own, then the bar before's, then the most common. A drum track whose
    every velocity is one `to_midi.py` plays from Guitar Pro's dynamics and marks is read
    exactly."""
    exact = drums and all(
        hit.velocity in DRUM_LEVELS or hit.velocity in GHOST_LEVELS
        for beat in beats
        for chord in (*beat.graces, beat)
        for hit in chord.hits
    )

    def heard(hit: _Hit) -> float | None:
        only_ghost = hit.velocity in GHOST_LEVELS and hit.velocity not in DRUM_LEVELS
        return GHOST_LEVELS[hit.velocity] if exact and only_ghost else hit.level

    by_bar: defaultdict[int, list[_Beat]] = defaultdict(list)
    for beat in beats:
        by_bar[signatures.bar_at(beat.start)].append(beat)
    found: dict[int, int] = {}
    level = DYNAMICS["F"]
    for bar, held in sorted(by_bar.items()):
        levels = [
            round(max(each for each in map(heard, beat.hits) if each is not None))
            for beat in held
            if any(hit.level is not None for hit in beat.hits)
        ]
        if levels:
            common = Counter(levels).most_common(1)[0][0]
            marks = range(0, 3) if drums else range(-1, 3)
            fits = {
                at: (sum(each - at in marks for each in levels), at == level, at == common)
                for at in range(DYNAMICS["PPP"], DYNAMICS["FFF"] + 1)
            }
            level = max(fits, key=fits.__getitem__)
        found[bar] = level
        for beat in held:
            _loud(beat, level, drums, exact=exact)
            for grace in beat.graces:
                _loud(grace, level, drums, max(hit.velocity for hit in beat.hits), exact)
    return found


def _pieces(note: Note, count: int) -> list[Note]:
    """A note written with `count` values, tied: the first with what it is struck with, every one
    with what it holds, and the last with how it ends."""
    if count == 1:
        return [note]
    ends = {name: getattr(note, name) for name in END} | {"slide": note.slide & 15}
    bare = Note(midi=note.midi, string=note.string, fret=note.fret).model_copy(
        update={name: getattr(note, name) for name in CARRIED}
    )
    first = note.model_copy(
        update={"hopo_origin": False, "slide": note.slide & ~15, "tie_origin": True}
    )
    middle = bare.model_copy(update={"tie_origin": True, "tie_destination": True})
    last = bare.model_copy(update=ends | {"tie_destination": True})
    return [first, *[middle] * (count - 2), last]


def _bars(
    beats: list[_Beat], lines: list[int], dynamics: Mapping[int, int], kind: Kind
) -> list[Bar]:
    """The track's bars, in one voice: each beat with its values, tied over bar lines, but a drum,
    which lasts its longest single value and then rests."""
    bars = len(lines) - 1
    voices: list[list[Beat]] = [[] for _ in range(bars)]
    struck = [False] * bars
    at = list(lines[:-1])
    level = DYNAMICS["F"]
    loudness = [level := dynamics.get(bar, level) for bar in range(bars)]

    def rests(bar: int, until: int) -> None:
        dynamic = NAMES[loudness[bar]]
        for _, rhythm in _values(until - at[bar]):
            voices[bar].append(Beat(rhythm=rhythm).model_copy(update={"dynamic": dynamic}))
        at[bar] = until

    for beat in beats:
        first = bisect_right(lines, beat.start) - 1
        last = bisect_left(lines, beat.end) - 1
        dynamic = beat.fields.get("dynamic")
        rests(first, beat.start)
        for grace in beat.graces:
            written = Beat(rhythm=GRACE, notes=tuple(grace.notes), grace_notes="BeforeBeat")
            voices[first].append(written.model_copy(update=grace.fields))
        spans = [
            (bar, max(beat.start, lines[bar]), min(beat.end, lines[bar + 1]))
            for bar in range(first, min(last, bars - 1) + 1)
        ]
        values = [_values(end - start) for _, start, end in spans]
        if kind == "drums":
            values = [found[:1] for found in values]
        count = sum(map(len, values))
        pieces = iter(zip(*(_pieces(note, count) for note in beat.notes), strict=True))
        place = 0
        for (bar, start, end), found in zip(spans, values, strict=True):
            rests(bar, start)
            for ticks, rhythm in found:
                fields = beat.fields if place == 0 else {"dynamic": dynamic}
                voices[bar].append(
                    Beat(rhythm=rhythm, notes=next(pieces)).model_copy(update=fields)
                )
                at[bar] += ticks
                place += 1
            struck[bar] = True
            if kind == "drums":
                rests(bar, end)
    for bar in range(bars):
        if struck[bar]:
            rests(bar, lines[bar + 1])
    return [
        Bar(
            clef=CLEFS[kind],
            voices=(tuple(voice), None, None, None) if struck[bar] else (None,) * 4,
        )
        for bar, voice in enumerate(voices)
    ]


def _song(
    made: list[tuple[str, Kind, Tuning, list[_Beat]]],
    signatures: TimeSignatureMap,
    bpms: Mapping[int, float],
    end: int,
) -> Song:
    end = max([end, 1, *(beat.end for *_, beats in made for beat in beats)])
    count = signatures.bar_at(end - 1) + 1
    lines = [signatures.bar_start(bar) for bar in range(count + 1)]
    times = [signatures.signature_at(line) for line in lines[:-1]]
    tracks: list[Track] = []
    for name, kind, tuning, beats in made:
        dynamics = _dynamics(beats, signatures, kind == "drums")
        tracks.append(
            Track(
                name=name,
                instrument=INSTRUMENTS[kind],
                articulations=DRUM_KIT if kind == "drums" else (None,),
                octave=OCTAVES[kind],
                staves=(Staff(tuning=tuning, bars=tuple(_bars(beats, lines, dynamics, kind))),),
            )
        )
    return Song(
        tracks=tuple(tracks),
        master_bars=tuple(
            MasterBar(time=(time.numerator, time.denominator), transpose_as="Sharps")
            for time in times
        ),
        tempos=tuple(
            Tempo(bar=bar, position=0, bpm=bpm) for bar, bpm in sorted(bpms.items()) if bar < count
        ),
    )
