"""Guitar Pro songs built in code: a blank project of four tracks, and one with every technique of
section 4 of `docs/plans/2026-12-17-guitar-pro.md` in a bar of its own. And what a `.gp` file says,
read from its XML with nothing of the app's, to compare two files by."""

import zipfile
from collections.abc import Iterator, Sequence
from io import BytesIO
from typing import Any
from xml.etree import ElementTree
from xml.etree.ElementTree import Element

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
    Voice,
    blank,
)

GUITAR = (40, 45, 50, 55, 59, 64)
BASS = (28, 33, 38, 43)
DRUM_KIT = tuple(drum.midi for drum in blank().drums)
CHORD = ((0, 0), (1, 2), (2, 2), (3, 1), (4, 0), (5, 0))
"""E major, as strings and frets."""

DYNAMICS = ("PPP", "PP", "P", "MP", "MF", "F", "FF", "FFF")
HARMONICS = ("Natural", "Artificial", "Pinch", "Tap", "Semi", "Feedback")


# The techniques are `Any` because they are whichever fields of `Note` and `Beat` a bar needs, and
# pydantic checks each one.


def note(string: int, fret: int, tuning: Sequence[int] = GUITAR, **technique: Any) -> Note:
    return Note(midi=tuning[string] + fret, string=string, fret=fret, **technique)


def drum(midi: int, **technique: Any) -> Note:
    """A note of Guitar Pro's drum kit, by the number the `guitar-pro` map knows it by."""
    place = DRUM_KIT.index(midi)
    return Note(midi=midi, string=0, fret=midi, instrument_articulation=place, **technique)


def beat(
    value: Any, *notes: Note, dots: int = 0, tuplet: tuple[int, int] | None = None, **technique: Any
) -> Beat:
    """A beat this long, a rest when it has no notes."""
    rhythm = Rhythm(note_value=value, augmentation_dot=dots, primary_tuplet=tuplet)
    technique.setdefault("dynamic", "F")
    return Beat(rhythm=rhythm, notes=notes, **technique)


def bar(*beats: Beat, clef: str = "G2") -> Bar:
    return Bar(clef=clef, voices=(beats, None, None, None) if beats else (None,) * 4)


def track(
    name: str, instrument: str, tuning: Sequence[int], bars: Sequence[Bar], octave: int = 0
) -> Track:
    return Track(
        name=name,
        instrument=instrument,
        articulations=DRUM_KIT if instrument == "drumKit" else (None,),
        octave=octave,
        staves=(Staff(tuning=tuple(tuning), bars=tuple(bars)),),
    )


def song(*tracks: Track, bpm: float = 120) -> Song:
    bars = len(tracks[0].staves[0].bars)
    return Song(
        tracks=tracks,
        master_bars=(MasterBar(transpose_as="Sharps"),) * bars,
        tempos=(Tempo(bar=0, position=0, bpm=bpm),),
    )


def blank_song() -> Song:
    """A guitar, a bass, a drum and a keyboard track, each with a bar of plain notes and an empty
    one."""
    guitar = bar(*(beat("Quarter", note(0, fret)) for fret in (0, 3, 5, 7)))
    bass = bar(*(beat("Half", note(0, fret, BASS)) for fret in (0, 5)), clef="F4")
    drums = bar(*(beat("Quarter", drum(hit), drum(42)) for hit in (36, 38, 36, 38)), clef="Neutral")
    keys = bar(beat("Whole", *(note(string, fret) for string, fret in CHORD)))
    return song(
        track("Guitar", "electricGuitar", GUITAR, (guitar, bar()), octave=-1),
        track("Bass", "electricBass", BASS, (bass, bar(clef="F4")), octave=-1),
        track("Drums", "drumKit", (0,) * 6, (drums, bar(clef="Neutral"))),
        track("Keyboard", "acousticPiano", GUITAR, (keys, bar())),
    )


def curve(*points: float) -> Curve:
    """A bend's or the tremolo bar's points: the value and the offset of the start, the value and
    the two offsets of the middle, and the value and the offset of the end."""
    start, start_at, middle, middle_at, middle_to, end, end_at = points
    return Curve(
        origin_value=start,
        origin_offset=start_at,
        middle_value=middle,
        middle_offset1=middle_at,
        middle_offset2=middle_to,
        destination_value=end,
        destination_offset=end_at,
    )


def _one(**technique: Any) -> Voice:
    """A half note with a technique of the note's, and a rest."""
    return beat("Half", note(2, 7, **technique)), beat("Half")


def _pair(first: int, second: int, then: dict[str, Any] | None = None, **technique: Any) -> Voice:
    """Two notes on a string, joined by the first one's technique."""
    joined = note(2, first, **technique), note(2, second, **(then or {}))
    return *(beat("Quarter", n) for n in joined), beat("Half")


def _chord(**technique: Any) -> Beat:
    return beat("Half", *(note(string, fret) for string, fret in CHORD), **technique)


def _bent(*points: float) -> Voice:
    return _one(bended=True, bend=curve(*points))


def _single(**technique: Any) -> Beat:
    return beat("Quarter", note(2, 7), **technique)


def _triplet(string: int) -> Voice:
    return tuple(beat("Eighth", note(string, fret), tuplet=(3, 2)) for fret in (5, 7, 9))


GUITAR_TECHNIQUES: dict[str, Voice] = {
    "palm mute": tuple(beat("Quarter", note(0, 0, palm_muted=True)) for _ in range(4)),
    "dead note": tuple(beat("Quarter", note(0, 0, muted=True)) for _ in range(4)),
    "pick stroke down, up": (
        beat("Half", note(0, 0), pick_stroke="Down"),
        beat("Half", note(0, 0), pick_stroke="Up"),
    ),
    "hammer-on": _pair(5, 7, {"hopo_destination": True}, hopo_origin=True),
    "pull-off": _pair(7, 5, {"hopo_destination": True}, hopo_origin=True),
    "tapping": _one(tapped=True),
    "left-hand tapping": _one(left_hand_tapped=True),
    "legato slide": _pair(5, 9, slide=2),
    "shift slide": _pair(5, 9, slide=1),
    "slide out downwards": _one(slide=4),
    "slide out upwards": _one(slide=8),
    "slide in from below": _one(slide=16),
    "slide in from above": _one(slide=32),
    "pick scrape down": _one(slide=64),
    "pick scrape up": _one(slide=128),
    "bend": _bent(0, 0, 50, 25, 25, 100, 50),
    "bend and release": _bent(0, 0, 100, 25, 50, 0, 75),
    "pre-bend": _bent(100, 0, 100, 50, 50, 100, 100),
    "pre-bend and release": _bent(100, 0, 50, 50, 50, 0, 100),
    "tremolo bar dip": (
        beat("Half", note(2, 7), whammy=curve(0, 0, -50, 43, 55, 0, 99)),
        beat("Half"),
    ),
    "tremolo bar dive": (
        beat("Half", note(2, 7), whammy=curve(0, 0, -50, 35, 35, -100, 75)),
        beat("Half"),
    ),
    "slight vibrato": _one(vibrato="Slight"),
    "wide vibrato": _one(vibrato="Wide"),
    "slight tremolo bar vibrato": (
        beat("Half", note(2, 7), vibrato_w_trem_bar="Slight"),
        beat("Half"),
    ),
    "wide tremolo bar vibrato": (
        beat("Half", note(2, 7), vibrato_w_trem_bar="Wide"),
        beat("Half"),
    ),
    **{
        f"{kind.lower()} harmonic": (
            beat(
                "Half",
                note(
                    2,
                    12 if kind == "Natural" else 5,
                    harmonic=True,
                    harmonic_type=kind,
                    harmonic_fret=12,
                ),
            ),
            beat("Half"),
        )
        for kind in HARMONICS
    },
    "tremolo picking at each speed": (
        *(_single(tremolo=speed) for speed in ("1/2", "1/4", "1/8")),
        beat("Quarter"),
    ),
    "trill": _one(trill=GUITAR[2] + 9),
    "grace note before the beat": (
        beat("32nd", note(2, 5), grace_notes="BeforeBeat"),
        *_one(),
    ),
    "grace note on the beat": (beat("32nd", note(2, 5), grace_notes="OnBeat"), *_one()),
    "brush down, up": (_chord(brush="Down"), _chord(brush="Up")),
    "arpeggio down, up": (_chord(arpeggio="Down"), _chord(arpeggio="Up")),
    "rasgueado": (_chord(rasgueado="ii_1"), beat("Half")),
    "slap": (beat("Half", note(0, 0), slapped=True), beat("Half")),
    "pop": (beat("Half", note(0, 0), popped=True), beat("Half")),
    "let ring": tuple(
        beat("Quarter", note(string, fret, let_ring=True)) for string, fret in CHORD[:4]
    ),
    "staccato": _one(accent=1),
    "ghost note, accent, heavy accent": (
        beat("Quarter", note(2, 7, anti_accent="Normal")),
        beat("Quarter", note(2, 7, accent=8)),
        beat("Quarter", note(2, 7, accent=4)),
        beat("Quarter"),
    ),
    "ppp to fff": tuple(beat("Eighth", note(2, 7), dynamic=dynamic) for dynamic in DYNAMICS),
    "crescendo": tuple(_single(hairpin="Crescendo") for _ in range(4)),
    "decrescendo": tuple(_single(hairpin="Decrescendo") for _ in range(4)),
    "wah open, closed": (
        beat("Half", note(2, 7), wah="Open"),
        beat("Half", note(2, 7), wah="Closed"),
    ),
    "golpe finger, thumb": (
        beat("Half", note(2, 7), golpe="Finger"),
        beat("Half", note(2, 7), golpe="Thumb"),
    ),
    "fade in, fade out, volume swell": (
        *(_single(fadding=fade) for fade in ("FadeIn", "FadeOut", "VolumeSwell")),
        beat("Quarter"),
    ),
    "dotted quarter, triplet, tie": (
        beat("Quarter", note(2, 7), dots=1),
        *_triplet(2),
        beat("Quarter", note(2, 9, tie_origin=True), dots=1),
    ),
    "the end of the tie": (beat("Half", note(2, 9, tie_destination=True)), beat("Half")),
}
"""One bar of the guitar's for each technique, by its name."""

SNARE, RIMSHOT, SIDE_STICK, CHOKED_CRASH = 38, 91, 37, 97
CLOSED_HAT, HALF_OPEN_HAT, OPEN_HAT = 42, 92, 46

DRUM_TECHNIQUES: dict[str, Voice] = {
    "ghost, accent, heavy accent": (
        beat("Quarter", drum(SNARE, anti_accent="Normal")),
        beat("Quarter", drum(SNARE, accent=8)),
        beat("Quarter", drum(SNARE, accent=4)),
        beat("Quarter"),
    ),
    "flam": (
        beat("32nd", drum(SNARE), grace_notes="BeforeBeat"),
        beat("Half", drum(SNARE)),
        beat("Half"),
    ),
    "rimshot, side stick": (beat("Half", drum(RIMSHOT)), beat("Half", drum(SIDE_STICK))),
    "closed, half-open, open hi-hat": (
        *(beat("Quarter", drum(hat)) for hat in (CLOSED_HAT, HALF_OPEN_HAT, OPEN_HAT)),
        beat("Quarter"),
    ),
    "choked crash": (beat("Half", drum(CHOKED_CRASH)), beat("Half")),
    "tremolo": (beat("Half", drum(SNARE), tremolo="1/4"), beat("Half")),
}
"""One bar of the drums' for each technique, by its name."""


def techniques_song() -> Song:
    """Each technique in a bar of its own, named by a text on its first beat."""

    def named(techniques: dict[str, Voice], clef: str) -> list[Bar]:
        bars = [
            bar(voice[0].model_copy(update={"free_text": name}), *voice[1:], clef=clef)
            for name, voice in techniques.items()
        ]
        return bars + [bar(clef=clef)] * (len(GUITAR_TECHNIQUES) - len(bars))

    return song(
        track("Guitar", "electricGuitar", GUITAR, named(GUITAR_TECHNIQUES, "G2"), octave=-1),
        track("Drums", "drumKit", (0,) * 6, named(DRUM_TECHNIQUES, "Neutral")),
    )


NOT_MUSIC = {
    "TransposedPitchStemOrientation",
    "ConcertPitchStemOrientation",
    "PrimaryPickupVolume",
    "PrimaryPickupTone",
    "ConcertPitch",
    "TransposedPitch",
}
"""How a beat or a note is drawn, spelled or picked up, which a read passes over."""

type Said = tuple[Any, ...]
"""`Any` because it nests as deep as the XML does, and is only ever compared."""


def what_it_says(data: bytes) -> Iterator[tuple[tuple[int, ...], Said]]:
    """Everything a `.gp` file's score says about each beat of each voice, by bar, staff, voice and
    place, with its notes and its rhythm, and about each track, bar and tempo."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        score = ElementTree.fromstring(archive.read("Content/score.gpif"))
    lists = {
        tag: {item.get("id"): item for item in score.iterfind(f"{tag}s/{tag}")}
        for tag in ("Bar", "Voice", "Beat", "Note", "Rhythm")
    }
    for place, tempo in enumerate(score.iterfind("MasterTrack/Automations/Automation")):
        yield (-1, place), _said(tempo)
    for place, track in enumerate(score.iterfind("Tracks/Track")):
        kit = track.iterfind("InstrumentSet/Elements/Element/Articulations/Articulation")
        paths = ("Name", "InstrumentSet/Type", "Transpose/Chromatic", "Transpose/Octave")
        numbers = [articulation.findtext("InputMidiNumbers") for articulation in kit]
        yield (-3, place), (*(track.findtext(path) for path in paths), numbers)
    for staff, element in enumerate(score.iterfind("Tracks/Track/Staves/Staff")):
        for name in ("Tuning", "CapoFret"):
            found = element.find(f"Properties/Property[@name='{name}']")
            assert found is not None
            yield (-2, staff), (name, found[0].text)
    for index, master_bar in enumerate(score.iterfind("MasterBars/MasterBar")):
        yield (index,), tuple(_said(e) for e in master_bar if e.tag in ("Key", "Time"))
        for staff, bar_id in enumerate(_words(master_bar, "Bars")):
            slots = _words(lists["Bar"][bar_id], "Voices")
            yield (index, staff), (lists["Bar"][bar_id].findtext("Clef"), len(slots))
            for slot, voice in enumerate(slots):
                if voice == "-1":
                    continue
                for place, beat_id in enumerate(_words(lists["Voice"][voice], "Beats")):
                    element = lists["Beat"][beat_id]
                    rhythm = element.find("Rhythm")
                    assert rhythm is not None
                    notes = [_said(lists["Note"][n]) for n in _words(element, "Notes")]
                    said = _said(lists["Rhythm"][rhythm.get("ref")]), _said(element), notes
                    yield (index, staff, slot, place), said


def _words(element: Element, tag: str) -> list[str]:
    return (element.findtext(tag) or "").split()


def _said(element: Element) -> Said:
    """An element's content in no order, its numbers as numbers, without its ID and its places in
    the other lists."""
    children = [
        _said(child)
        for child in element
        if child.get("name", child.tag) not in NOT_MUSIC | {"Notes", "Rhythm"}
    ]
    attributes = [(key, _number(v)) for key, v in element.attrib.items() if key not in ("id",)]
    own = element.get("id") if element.tag == "XProperty" else None
    text = _number((element.text or "").strip())
    return element.tag, own, sorted(attributes), text, sorted(children, key=repr)


def _number(text: str) -> float | str:
    try:
        return float(text)
    except ValueError:
        return text
