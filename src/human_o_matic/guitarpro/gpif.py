"""Reading and writing `.gp` files, Guitar Pro 7's and 8's.

A `.gp` is a zip with the score in `Content/score.gpif`, as XML. There, bars, voices, beats, notes
and rhythms are flat lists that refer to each other by ID. The model here puts them back together,
under the file's own names, so `Beat.fadding` is the file's `Fadding`. Guitar Pro publishes no
specification: the names are those of real files and of alphaTab's source, as section 10 of
`docs/plans/2026-12-17-guitar-pro.md` lists them.

A read keeps the music: bars, voices, beats, notes, every technique, tunings, the tempo map, keys,
time signatures, swing, a pickup bar, fermatas and sections. It passes over what no conversion uses
(`PASSED_OVER`): how the score looks and sounds in Guitar Pro, a track's changes of sound in the
middle of the song included, and its title, artist, album and credits. Everything else it doesn't
know it gives as `Unread`.
`ConcertPitch` and `TransposedPitch` only spell a note's `Midi`, so they are passed over too, and
written with sharps.

A write fills the blank project in `data/guitarpro/blank.toml`, and the same song gives the same
bytes.

The files are untrusted: the limits are section 7's, counted as the file is read.
"""

import re
import struct
import tomllib
import zipfile
import zlib
from collections import defaultdict
from collections.abc import Container, Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from io import BytesIO
from itertools import groupby
from string import Template
from typing import Annotated, Literal, NamedTuple, NoReturn
from xml.etree import ElementTree
from xml.etree.ElementTree import Element
from xml.sax.saxutils import escape, quoteattr

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_pascal

from human_o_matic.resources import data_dir

MAX_ZIPPED = 2 * 1024 * 1024
MAX_UNZIPPED = 32 * 1024 * 1024
MAX_EVENTS = 100_000
"""The most bars, beats and notes a song plays, each staff's bars counted. A few bytes can refer to
one long voice from every bar, so the size of the file alone doesn't bound the work. The largest
real song has under 20,000 (ADR 0191)."""
MAX_STRINGS = 16
MAX_TRACKS = 64
"""Each track becomes a row on the page and a file. The largest real song has 14."""
MAX_DEPTH = 64
"""The most elements of the score inside one another, which a real one has 9 of. Python frees nested
elements one inside the other, and under Pyodide a few thousand of them end the engine."""
MAX_X_PROPERTIES = 64
"""The most extended properties of a beat or a note, since they are read each time it is played.
Real ones have two at most."""

SCORE = "Content/score.gpif"
KNOWN_ENTRIES = {
    "VERSION",
    "Content/",
    "Content/BinaryStylesheet",
    "Content/LayoutConfiguration",
    "Content/PartConfiguration",
    "Content/Preferences.json",
    "meta.json",
    SCORE,
}
LAYOUT_FOLDERS = ("Content/ScoreViews/", "Content/Stylesheets/")
"""Where Guitar Pro 8 keeps how the score is laid out."""
ZIP_TIME = (1980, 1, 1, 0, 0, 0)

VOICES = 4
"""Every bar of every staff has this many voices, most of them empty."""
NO_VOICE = "-1"

PASSED_OVER = {
    # The whole file.
    "GPVersion",
    "GPRevision",
    "Encoding",
    "Score",
    "ScoreViews",
    # A track's look and sound.
    "ShortName",
    "Color",
    "SystemsDefautLayout",
    "SystemsLayout",
    "AutoBrush",
    "PalmMute",
    "AutoAccentuation",
    "PlayingStyle",
    "UseOneChannelPerString",
    "IconId",
    "NotationPatch",
    "RSE",
    "ForcedSound",
    "Sounds",
    "MidiConnection",
    "PlaybackState",
    "AudioEngineState",
    # A staff's.
    "FretCount",
    "TuningFlat",
    "Name",
    # A beat's.
    "TransposedPitchStemOrientation",
    "ConcertPitchStemOrientation",
    "UserTransposedPitchStemOrientation",
    "PrimaryPickupVolume",
    "PrimaryPickupTone",
    # A note's: its `Midi`, spelled.
    "ConcertPitch",
    "TransposedPitch",
}
"""What a read leaves out without saying so, since no conversion uses it: how the score looks and
sounds in Guitar Pro, and its title, artist, album and credits, in `Score`. A track's changes of
sound, its `Sound` automations, are left out the same way."""

OFTEN_EMPTY = {
    "AudioTracks",
    "Lyrics",
    "PartialCapoFret",
    "PartialCapoStringFlags",
    "ChordCollection",
    "ChordWorkingSet",
    "DiagramCollection",
    "DiagramWorkingSet",
}
"""What every file holds, mostly with nothing or only zeros in it, when there is nothing to say."""

LAYOUT_XPROPERTY = "1124"
"""How the IDs of extended properties about beams and bar widths start."""

NOTE_PROPERTIES = {
    "Bended": "Enable",
    "Fret": "Fret",
    "Harmonic": "Enable",
    "HarmonicFret": "HFret",
    "HarmonicType": "HType",
    "HopoDestination": "Enable",
    "HopoOrigin": "Enable",
    "LeftHandTapped": "Enable",
    "Midi": "Number",
    "Muted": "Enable",
    "PalmMuted": "Enable",
    "Slide": "Flags",
    "String": "String",
    "Tapped": "Enable",
}
"""The note's fields the file keeps as a `Property`, each with the tag of its value."""
FLAGS = {"Accent", "Slide"}
"""The note's fields that are words added up as a number."""

BEAT_PROPERTIES = {
    "Brush": "Direction",
    "PickStroke": "Direction",
    "Popped": "Enable",
    "Rasgueado": "Rasgueado",
    "Slapped": "Enable",
    "VibratoWTremBar": "Strength",
    "WhammyBar": "Enable",
}
"""The beat's fields the file keeps as a `Property`, each with the tag of its value."""


class GpFileError(ValueError):
    """The data is not a `.gp` file this app can read."""


type XProperty = tuple[str, str, str]
"""An extended property: its ID, the tag of its value and the value. Guitar Pro keeps a brush's
length and a trill's speed in them, so each is kept as it is."""

# No number is left without a limit: a hostile one would otherwise reach whatever reads the song.
type Midi = Annotated[int, Field(ge=0, le=127)]
type Steps = Annotated[int, Field(ge=-127, le=127)]
"""So many frets, semitones, octaves, sharps or flats."""
type Count = Annotated[int, Field(ge=1, le=128)]
"""A number of a time signature or a tuplet."""
type Amount = Annotated[float, Field(ge=-10_000, le=10_000)]
type XProperties = Annotated[tuple[XProperty, ...], Field(max_length=MAX_X_PROPERTIES)]
type Strength = Literal["Slight", "Wide"]
type Direction = Literal["Up", "Down"]


class _Part(BaseModel):
    """A part of the score. Its fields have the file's names, in Python's spelling."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        allow_inf_nan=False,
        alias_generator=to_pascal,
        populate_by_name=True,
    )


class Rhythm(_Part):
    """How long a beat is."""

    note_value: Literal[
        "Long",
        "DoubleWhole",
        "Whole",
        "Half",
        "Quarter",
        "Eighth",
        "16th",
        "32nd",
        "64th",
        "128th",
        "256th",
    ]
    augmentation_dot: int = Field(default=0, ge=0, le=3)
    primary_tuplet: tuple[Count, Count] | None = None
    """How many are played in the time of how many: 3, 2 for a triplet."""


class Curve(_Part):
    """The points of a bend or of the tremolo bar. A value of 100 is a whole tone, and an offset is
    a percentage of the length. The middle value is held between the two middle offsets."""

    origin_value: Amount | None = None
    origin_offset: Amount | None = None
    middle_value: Amount | None = None
    middle_offset1: Amount | None = None
    middle_offset2: Amount | None = None
    destination_value: Amount | None = None
    destination_offset: Amount | None = None


class Note(_Part):
    """One note of a beat."""

    midi: Midi
    """The pitch as it sounds, of the fretted note for a harmonic. On a drum track, the drum's
    number in Guitar Pro's own list."""
    string: int | None = Field(default=None, ge=0, lt=MAX_STRINGS)
    """Counted from 0, the lowest."""
    fret: Steps | None = None
    """Below 0 where a track was tuned up under notes it already had, as a real file has."""
    instrument_articulation: int = Field(default=0, ge=0, le=999)
    """The drum's place in its track's `articulations`. 0 on any other track."""
    tie_origin: bool = False
    tie_destination: bool = False
    accent: int = Field(default=0, ge=0, le=31)
    """Flags: 1 staccato, 2 staccatissimo, 4 heavy accent, 8 accent, 16 tenuto."""
    anti_accent: Literal["Normal"] | None = None
    """A ghost note."""
    let_ring: bool = False
    palm_muted: bool = False
    muted: bool = False
    """A dead note."""
    hopo_origin: bool = False
    hopo_destination: bool = False
    tapped: bool = False
    left_hand_tapped: bool = False
    slide: int = Field(default=0, ge=0, le=255)
    """Flags: 1 shift, 2 legato, 4 out downwards, 8 out upwards, 16 in from below, 32 in from
    above, 64 pick scrape down, 128 pick scrape up."""
    harmonic: bool = False
    harmonic_type: (
        Literal["NoHarmonic", "Natural", "Artificial", "Pinch", "Tap", "Semi", "Feedback"] | None
    ) = None
    harmonic_fret: Amount | None = None
    bended: bool = False
    bend: Curve | None = None
    vibrato: Strength | None = None
    trill: Midi | None = None
    """The pitch it alternates with."""
    x_properties: XProperties = ()


class Beat(_Part):
    """The notes of one voice that start together, or a rest when there are none."""

    rhythm: Rhythm
    notes: tuple[Note, ...] = ()
    dynamic: Literal["PPP", "PP", "P", "MP", "MF", "F", "FF", "FFF"] | None = None
    grace_notes: Literal["OnBeat", "BeforeBeat"] | None = None
    """Set on a grace beat, which takes no time of its own."""
    whammy_bar: bool = False
    whammy: Curve | None = None
    vibrato_w_trem_bar: Strength | None = None
    tremolo: Literal["1/2", "1/4", "1/8"] | None = None
    fadding: Literal["FadeIn", "FadeOut", "VolumeSwell"] | None = None
    hairpin: Literal["Crescendo", "Decrescendo"] | None = None
    arpeggio: Direction | None = None
    brush: Direction | None = None
    rasgueado: str | None = None
    """The fingers' pattern, such as `ii_1`."""
    pick_stroke: Direction | None = None
    slapped: bool = False
    popped: bool = False
    wah: Literal["Open", "Closed"] | None = None
    golpe: Literal["Finger", "Thumb"] | None = None
    free_text: str | None = None
    x_properties: XProperties = ()


type Voice = tuple[Beat, ...]


class Bar(_Part):
    """One bar of one staff."""

    clef: str = "G2"
    voices: tuple[Voice | None, ...] = (None,) * VOICES


class Staff(_Part):
    tuning: tuple[Midi, ...] = Field(max_length=MAX_STRINGS)
    """Each string's open pitch, from the lowest. All 0 on a drum track."""
    capo_fret: Midi = 0
    bars: tuple[Bar, ...]
    """One for each of the song's `master_bars`."""


class Track(_Part):
    name: str
    instrument: str
    """Guitar Pro's type of instrument, such as `electricGuitar`, and `drumKit` for drums."""
    articulations: tuple[Midi | None, ...] = (None,)
    """On a drum track, the number of each drum sound it has, which the `guitar-pro` map names."""
    chromatic: Steps = 0
    octave: Steps = 0
    """With `chromatic`, how far from its sound the score is written: -1 for a guitar."""
    staves: tuple[Staff, ...]


class Section(_Part):
    """A part of the song, from its bar on, such as A, Verse."""

    letter: str = ""
    text: str = ""


class Fermata(_Part):
    type: Literal["Short", "Medium", "Long"] | None = None
    length: Amount | None = None
    offset: str = ""
    """Where it is in the bar, as a fraction."""


class MasterBar(_Part):
    """What every track's bar shares."""

    time: tuple[Count, Count] = (4, 4)
    accidental_count: Steps = 0
    """Sharps when positive, flats when negative."""
    mode: str = "Major"
    transpose_as: str | None = None
    section: Section | None = None
    """Set where a section starts."""
    triplet_feel: (
        Literal[
            "NoTripletFeel",
            "Triplet8th",
            "Triplet16th",
            "Dotted8th",
            "Dotted16th",
            "Scottish8th",
            "Scottish16th",
        ]
        | None
    ) = None
    """How its pairs of eighths or of sixteenths are swung."""
    fermatas: tuple[Fermata, ...] = ()


class Tempo(_Part):
    """A tempo from a place in a bar on."""

    bar: int = Field(ge=0)
    position: float = Field(ge=0, le=1)
    """How far into the bar, where 1 is its end."""
    bpm: float = Field(ge=1, le=1000)
    unit: int = Field(default=2, ge=1, le=5)
    """What a beat of it is: 1 an eighth, 2 a quarter, 3 a dotted quarter, 4 a half, 5 a dotted
    half."""
    linear: bool = False
    """The tempo moves evenly to the next one."""
    visible: bool = True
    text: str | None = None


class Song(_Part):
    """The music of a `.gp` file."""

    tracks: tuple[Track, ...]
    master_bars: tuple[MasterBar, ...]
    tempos: tuple[Tempo, ...]
    anacrusis: bool = False
    """The first bar is a pickup, which lasts as long as its beats."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Unread:
    """Something in the file the song doesn't hold, and where."""

    what: str
    """The file's own name for it, with its value when the value is what isn't known."""
    track: int | None = None
    """The track's index in the song, or None when it is in no one track."""
    bars: tuple[int, ...] = ()
    """Counted from 0. Empty when it is in no one bar."""


# Reading


class _Builder(ElementTree.TreeBuilder):
    """Refuses a document type, which no score has and which is where XML's attacks start, and
    elements too deep inside one another."""

    depth = 0

    def doctype(self, name: str, pubid: str | None, system: str | None) -> NoReturn:
        raise GpFileError("the score has a document type, which no Guitar Pro file has")

    def start(self, tag: str, attrs: dict[str, str], /) -> Element:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise GpFileError(f"the score's XML is over {MAX_DEPTH} elements deep")
        return super().start(tag, attrs)

    def end(self, tag: str, /) -> Element:
        self.depth -= 1
        return super().end(tag)


def read_gp(data: bytes) -> tuple[Song, tuple[Unread, ...]]:
    """The song in the bytes of a `.gp` file, and what the file holds besides.

    Raises `GpFileError` for anything that isn't a whole `.gp` file within the limits, and for a
    repeat, an alternate ending or a jump, naming its bar.
    """
    score, unread = _unzipped(data)
    if score.tag != "GPIF":
        raise GpFileError("the file holds no Guitar Pro score")
    return _Reader(score, unread).song()


def _unzipped(data: bytes) -> tuple[Element, list[str]]:
    """The score's XML, and the names in the zip no score has."""
    if len(data) > MAX_ZIPPED:
        raise GpFileError(f"the file is over {MAX_ZIPPED // 1024 // 1024} MB")
    parser = ElementTree.XMLParser(target=_Builder())
    size = 0
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            names = archive.namelist()
            if SCORE not in names:
                raise GpFileError("not a file saved by Guitar Pro 7 or later: it holds no score")
            entry = archive.getinfo(SCORE)
            # The other methods can ask for far more memory than they give back.
            if entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise GpFileError("the score is compressed in a way Guitar Pro doesn't use")
            with archive.open(entry) as file:
                while chunk := file.read(1 << 16):
                    size += len(chunk)
                    if size > MAX_UNZIPPED:
                        raise GpFileError(f"the score is over {MAX_UNZIPPED // 1024 // 1024} MB")
                    parser.feed(chunk)
        root = parser.close()
    except GpFileError:
        raise
    except zipfile.BadZipFile as error:
        raise GpFileError(f"not a file saved by Guitar Pro 7 or later: {error}") from error
    except ElementTree.ParseError as error:
        raise GpFileError(f"the score is not readable XML: {error}") from error
    except (
        zlib.error,
        struct.error,
        EOFError,
        LookupError,  # An encoding Python doesn't have.
        OSError,
        ValueError,
        RuntimeError,
    ) as error:
        reason = str(error) or type(error).__name__
        raise GpFileError(f"not a readable .gp file: {reason}") from error
    return root, [
        name for name in names if name not in KNOWN_ENTRIES and not name.startswith(LAYOUT_FOLDERS)
    ]


class _Items:
    """One of the score's flat lists, by ID."""

    def __init__(self, score: Element, tag: str) -> None:
        self.kind = tag[:-1]
        found = score.findall(f"{tag}/{self.kind}")
        self.items = {item.get("id", ""): item for item in found}
        if len(self.items) < len(found):
            raise GpFileError(f"two {tag} of the score have the same ID")

    def get(self, item: str) -> Element:
        found = self.items.get(item)
        if found is None:
            raise GpFileError(f"the score refers to {self.kind} {item[:20]!r}, which it lacks")
        return found


@dataclass(frozen=True, slots=True)
class _Read[T]:
    """A part that is read once and used wherever the score refers to it."""

    part: T
    unread: frozenset[str]
    events: int = 0
    """The beats and notes in it."""


class _Reader:
    """Puts the score's lists together. Each item is read once, however often it is used."""

    def __init__(self, score: Element, unread: list[str]) -> None:
        self.score = score
        self.unread: defaultdict[tuple[str, int | None], set[int]] = defaultdict(set)
        """The bars of everything unread, by its name and its track. None when it is in no bar."""
        self._report(unread)
        self.work = 0
        """The references followed to read the score's items, and the names left unread in them."""
        self.tracks = _Items(score, "Tracks")
        self.bars = _Items(score, "Bars")
        self.voices = _Items(score, "Voices")
        self.beats = _Items(score, "Beats")
        self.notes = _Items(score, "Notes")
        self.rhythms = _Items(score, "Rhythms")
        self.read_bars: dict[str, _Read[Bar]] = {}
        self.read_voices: dict[str, _Read[Voice]] = {}
        self.read_beats: dict[str, _Read[Beat]] = {}
        self.read_notes: dict[str, _Read[Note]] = {}
        self.read_rhythms: dict[str, _Read[Rhythm]] = {}

    def song(self) -> tuple[Song, tuple[Unread, ...]]:
        known = {"MasterTrack", "Tracks", "MasterBars", "Bars", "Voices", "Beats", "Notes"}
        self._report(_unknown(self.score, known | {"Rhythms"}))
        master_track = _child(self.score, "MasterTrack")
        self._report(_unknown(master_track, {"Tracks", "Automations", "Anacrusis"}))
        order = _ids(master_track, "Tracks")
        if sorted(order) != sorted(self.tracks.items) or not order:
            raise GpFileError("the score's list of tracks doesn't match its tracks")
        if len(order) > MAX_TRACKS:
            raise GpFileError(f"the song has over {MAX_TRACKS} tracks")
        tracks = [self.tracks.get(track) for track in order]
        staves = [track.findall("Staves/Staff") for track in tracks]
        track_of = [index for index, found in enumerate(staves) for _ in found]
        columns: list[list[Bar]] = [[] for _ in track_of]
        master_bars: list[MasterBar] = []
        played = 0
        for index, element in enumerate(self.score.iterfind("MasterBars/MasterBar")):
            played = _within(played + 1 + len(columns))
            master_bars.append(self._master_bar(element, index))
            bars = _ids(element, "Bars")
            if len(bars) != len(columns):
                raise GpFileError(f"bar {index + 1} doesn't have one bar for each staff")
            for bar, column, track in zip(bars, columns, track_of, strict=True):
                read = self._bar(bar, index)
                played = _within(played + read.events + len(read.unread))
                column.append(read.part)
                self._report(read.unread, track, index)
        if not master_bars:
            raise GpFileError("the score has no bars")
        filled = iter(columns)
        song = Song(
            tracks=tuple(
                self._track(
                    track,
                    index,
                    # zip would take one column too many if `filled` came first.
                    tuple(self._staff(e, index, c) for e, c in zip(found, filled, strict=False)),
                )
                for index, (track, found) in enumerate(zip(tracks, staves, strict=True))
            ),
            master_bars=tuple(master_bars),
            tempos=self._tempos(master_track, len(master_bars)),
            anacrusis=master_track.find("Anacrusis") is not None,
        )
        unread = (
            Unread(what=what, track=track, bars=tuple(sorted(bars)))
            for (what, track), bars in self.unread.items()
        )
        return song, tuple(
            sorted(unread, key=lambda u: (-1 if u.track is None else u.track, u.bars, u.what))
        )

    def _report(self, names: Iterable[str], track: int | None = None, *bars: int) -> None:
        """Note what is left unread, once for each name and track."""
        for name in names:
            self.unread[name, track].update(bars)

    def _read[T](self, part: T, unread: set[str], events: int = 0) -> _Read[T]:
        self.work = _within(self.work + len(unread))
        return _Read(part, frozenset(unread), events)

    def _refs(self, element: Element, tag: str) -> list[str]:
        """The items a beat or a voice refers to, counted before any of them is read."""
        ids = _ids(element, tag)
        self.work = _within(self.work + len(ids))
        return ids

    def _master_bar(self, element: Element, index: int) -> MasterBar:
        repeat = element.find("Repeat")
        if repeat is not None and "true" in (repeat.get("start"), repeat.get("end")):
            _refuse("a repeat", index)
        if element.find("AlternateEndings") is not None:
            _refuse("an alternate ending", index)
        if element.find("Directions/Jump") is not None:
            _refuse("a jump", index)
        known = {
            "Key",
            "Time",
            "Bars",
            "XProperties",
            "Repeat",
            "Section",
            "TripletFeel",
            "Fermatas",
        }
        _, others = _x_properties(element.find("XProperties"))
        others |= _unknown(element, known)
        key, section = element.find("Key"), element.find("Section")
        feel = element.findtext("TripletFeel")
        where = f"bar {index + 1}"
        fields: dict[str, object] = {
            "Time": tuple(_text(element, "Time").split("/", 2)),
            "Fermatas": tuple(
                _part(Fermata, _texts(fermata), f"{where}'s fermata", others)
                for fermata in element.iterfind("Fermatas/Fermata")
            ),
        }
        if key is not None:
            fields |= _texts(key)
        if section is not None:
            fields["Section"] = _part(Section, _texts(section), f"{where}'s section", others)
        if feel is not None:
            fields["TripletFeel"] = feel
        part = _part(MasterBar, fields, where, others)
        self._report(others, None, index)
        return part

    def _tempos(self, master_track: Element, bars: int) -> tuple[Tempo, ...]:
        tempos: list[Tempo] = []
        for element in master_track.iterfind("Automations/Automation"):
            kind = _text(element, "Type")
            if kind != "Tempo":
                self._report([f"Automation {kind}"])
                continue
            fields: dict[str, object] = {
                child.tag: child.text or ""
                for child in element
                if child.tag not in ("Type", "Value")
            }
            # Older files give no unit, which is then a quarter note.
            bpm, _, unit = _text(element, "Value").strip().partition(" ")
            fields |= {"Bpm": bpm, "Unit": unit or "2"}
            unread: set[str] = set()
            tempo = _part(Tempo, fields, "a tempo", unread)
            if tempo.bar < bars:
                tempos.append(tempo)
            else:
                self._report(["Automation Tempo"], None, tempo.bar)
            self._report(unread)
        return tuple(tempos)

    def _track(self, element: Element, index: int, staves: tuple[Staff, ...]) -> Track:
        if not staves:
            raise GpFileError(f"track {index + 1} has no staff")
        known = {"Name", "InstrumentSet", "Transpose", "Staves", "Automations"}
        self._report(_unknown(element, known), index)
        for automation in element.iterfind("Automations/Automation"):
            kind = _text(automation, "Type")
            if kind != "Sound":
                bar = _text(automation, "Bar")
                bars = [int(bar)] if re.fullmatch("[0-9]{1,6}", bar) else []
                self._report([f"Automation {kind}"], index, *bars)
        numbers = [
            _text(articulation, "InputMidiNumbers").split(maxsplit=1)
            for articulation in element.iterfind(
                "InstrumentSet/Elements/Element/Articulations/Articulation"
            )
        ]
        fields: dict[str, object] = {
            "Name": _text(element, "Name"),
            "Instrument": _text(element, "InstrumentSet/Type"),
            "Articulations": tuple(number[0] if number else None for number in numbers) or (None,),
            "Chromatic": _text(element, "Transpose/Chromatic") or 0,
            "Octave": _text(element, "Transpose/Octave") or 0,
            "Staves": staves,
        }
        return _part(Track, fields, f"track {index + 1}", set())

    def _staff(self, element: Element, track: int, bars: Iterable[Bar]) -> Staff:
        properties = _child(element, "Properties")
        self._report(_unknown(properties, {"Tuning", "CapoFret"}), track)
        self._report(_unknown(element, {"Properties"}), track)
        fields: dict[str, object] = {
            "Tuning": tuple(
                _text(properties, "Property[@name='Tuning']/Pitches").split(maxsplit=MAX_STRINGS)
            ),
            "CapoFret": _text(properties, "Property[@name='CapoFret']/Fret") or 0,
            "Bars": tuple(bars),
        }
        return _part(Staff, fields, f"track {track + 1}'s staff", set())

    def _bar(self, bar: str, index: int) -> _Read[Bar]:
        if bar not in self.read_bars:
            element = self.bars.get(bar)
            if element.find("SimileMark") is not None:
                _refuse("a sign that repeats the bar before it", index)
            slots = _ids(element, "Voices")
            if len(slots) != VOICES:
                raise GpFileError(f"Bar {bar[:20]!r} doesn't have {VOICES} voices")
            voices = [None if slot == NO_VOICE else self._voice(slot) for slot in slots]
            _, unread = _x_properties(element.find("XProperties"))
            unread |= _unknown(element, {"Clef", "Voices", "XProperties"})
            part = Bar(
                clef=_text(element, "Clef") or "G2",
                voices=tuple(voice and voice.part for voice in voices),
            )
            self.read_bars[bar] = self._read(
                part,
                unread.union(*(voice.unread for voice in voices if voice)),
                sum(voice.events for voice in voices if voice),
            )
        return self.read_bars[bar]

    def _voice(self, voice: str) -> _Read[Voice]:
        if voice not in self.read_voices:
            element = self.voices.get(voice)
            refs = self._refs(element, "Beats")
            beats = {beat: self._beat(beat) for beat in dict.fromkeys(refs)}
            unread = _unknown(element, {"Beats"})
            self.read_voices[voice] = self._read(
                tuple(beats[beat].part for beat in refs),
                unread.union(*(beat.unread for beat in beats.values())),
                sum(beats[beat].events for beat in refs),
            )
        return self.read_voices[voice]

    def _beat(self, beat: str) -> _Read[Beat]:
        if beat not in self.read_beats:
            element = self.beats.get(beat)
            unread: set[str] = set()
            fields = _fields(element, Beat, unread, {"Notes", "Rhythm", "Whammy"})
            refs = self._refs(element, "Notes")
            notes = {note: self._note(note) for note in dict.fromkeys(refs)}
            rhythm = self._rhythm(_child(element, "Rhythm").get("ref", ""))
            unread.update(rhythm.unread, *(note.unread for note in notes.values()))
            fields |= {"Notes": tuple(notes[n].part for n in refs), "Rhythm": rhythm.part}
            whammy = element.find("Whammy")
            if whammy is not None:
                points = {name[:1].upper() + name[1:]: v for name, v in whammy.attrib.items()}
                fields["Whammy"] = _part(Curve, points, f"Beat {beat}'s Whammy", unread)
            part = _part(Beat, fields, f"Beat {beat}", unread)
            self.read_beats[beat] = self._read(part, unread, 1 + len(refs))
        return self.read_beats[beat]

    def _rhythm(self, rhythm: str) -> _Read[Rhythm]:
        if rhythm not in self.read_rhythms:
            unread: set[str] = set()
            fields: dict[str, object] = {}
            for child in self.rhythms.get(rhythm):
                match child.tag:
                    case "NoteValue":
                        fields[child.tag] = child.text
                    case "AugmentationDot":
                        fields[child.tag] = child.get("count")
                    case "PrimaryTuplet":
                        fields[child.tag] = (child.get("num"), child.get("den"))
                    case _:
                        unread.add(child.tag)
            part = _part(Rhythm, fields, f"Rhythm {rhythm}", unread)
            self.read_rhythms[rhythm] = self._read(part, unread)
        return self.read_rhythms[rhythm]

    def _note(self, note: str) -> _Read[Note]:
        if note not in self.read_notes:
            element = self.notes.get(note)
            unread: set[str] = set()
            points: dict[str, object] = {}
            fields = _fields(element, Note, unread, {"Tie"}, points)
            if points:
                fields["Bend"] = _part(Curve, points, f"Note {note}'s bend", unread)
            tie = element.find("Tie")
            if tie is not None:
                fields |= {f"Tie{name.capitalize()}": value for name, value in tie.attrib.items()}
            part = _part(Note, fields, f"Note {note}", unread)
            self.read_notes[note] = self._read(part, unread)
        return self.read_notes[note]


def _refuse(what: str, bar: int) -> NoReturn:
    raise GpFileError(
        f"bar {bar + 1} has {what}, which can't be converted: write the bars out in Guitar Pro"
    )


def _within(count: int) -> int:
    if count > MAX_EVENTS:
        raise GpFileError(f"the song has over {MAX_EVENTS:,} bars, beats and notes")
    return count


def _ids(element: Element, tag: str) -> list[str]:
    """The IDs in an element's text, no more of them than a song can have."""
    ids = _text(element, tag).split(maxsplit=MAX_EVENTS)
    _within(len(ids))
    return ids


def _child(element: Element, tag: str) -> Element:
    found = element.find(tag)
    if found is None:
        raise GpFileError(f"the score has a {element.tag} with no {tag}")
    return found


def _text(element: Element, path: str) -> str:
    return element.findtext(path) or ""


def _texts(element: Element) -> dict[str, object]:
    """Each child's text, by its name."""
    return {child.tag: child.text or "" for child in element}


def _unknown(element: Element, known: Container[str]) -> set[str]:
    """The names of an element's children that are neither known nor passed over."""
    children = ((e.get("name", e.tag) if e.tag == "Property" else e.tag, e) for e in element)
    return {name for name, e in children if name not in known and _says_something(name, e)}


def _says_something(name: str, element: Element) -> bool:
    """Whether leaving an unknown element out is worth telling the user."""
    if name in PASSED_OVER:
        return False
    if name in OFTEN_EMPTY:
        return any(
            (e.text or "").strip(" \r\n\t0") or (e is not element and e.attrib)
            for e in element.iter()
        )
    return True


def _x_properties(element: Element | None) -> tuple[tuple[XProperty, ...], set[str]]:
    """An element's extended properties, and the names of those that aren't about layout."""
    if element is None:
        return (), set()
    found = tuple((e.get("id", ""), v.tag, v.text or "") for e in element for v in e)
    others = {f"XProperty {x[0]}" for x in found if not x[0].startswith(LAYOUT_XPROPERTY)}
    return found, others


@cache
def _known(model: type[_Part]) -> dict[str, bool]:
    """The file's name of each of a part's fields, and whether it is a flag."""
    return {f.alias or "": f.annotation is bool for f in model.model_fields.values()}


def _fields(
    element: Element,
    model: type[_Part],
    unread: set[str],
    elsewhere: set[str],
    bend: dict[str, object] | None = None,
) -> dict[str, object]:
    """A beat's or a note's children and properties by name, each with its text, or True for a
    flag, which is set by being there. A bend's points go to `bend`, and the names in `elsewhere`
    are left to the caller."""
    fields: dict[str, object] = {}
    known = _known(model)
    for child in element:
        if child.tag == "Properties":
            values = [(e.get("name", ""), e, (e[0].text if len(e) else None)) for e in child]
        elif child.tag == "XProperties":
            fields["XProperties"], _ = _x_properties(child)
            continue
        else:
            values = [(child.tag, child, child.text)]
        for name, found, text in values:
            if name in elsewhere:
                continue
            if bend is not None and name.startswith("Bend") and name != "Bended":
                bend[name.removeprefix("Bend")] = text
            elif name in known:
                fields[name] = known[name] or text or ""
            elif _says_something(name, found):
                unread.add(name)
    return fields


def _part[T: _Part](
    model: type[T], fields: Mapping[str, object], where: str, unread: set[str]
) -> T:
    """The part with these fields, by the file's names.

    A field the part doesn't have, or a word the app doesn't know, such as a new kind of fade, is
    added to `unread` and left out, so a newer Guitar Pro's file still opens. Anything else that
    doesn't fit is a malformed file.
    """
    known = dict(fields)
    for _ in range(2):
        try:
            return model.model_validate(known)
        except ValidationError as error:
            problems = error.errors(include_url=False)
            for problem in problems:
                name = str(problem["loc"][0])
                word = problem["type"] in ("literal_error", "extra_forbidden") or name in FLAGS
                if not word:
                    raise GpFileError(f"{where} has a bad {name}: {problem['msg']}") from error
                unread.add(f"{name} {str(known.pop(name, ''))[:40]}".strip())
    raise GpFileError(f"{where} is not one this app knows")


# Writing


class Sound(NamedTuple):
    """One sound of an instrument, such as one of the drum kit's."""

    element: str
    element_type: str
    soundbank: str
    name: str
    staff_line: int
    noteheads: str
    placement: str
    symbol: str
    midi: int | None
    """The number the `guitar-pro` map knows a drum's by."""
    rse_sound: str
    output: int


PITCHED = Sound(
    element="Pitched",
    element_type="pitched",
    soundbank="",
    name="",
    staff_line=0,
    noteheads="noteheadBlack noteheadHalf noteheadWhole",
    placement="outside",
    symbol="",
    midi=None,
    rse_sound="",
    output=0,
)
"""The one sound of an instrument that isn't a drum kit."""


class Family(BaseModel):
    """What Guitar Pro plays and shows a family of instruments with."""

    short_name: str
    color: str
    playing_style: str
    icon: int
    sound: str
    path: str
    program: int
    patch: str | None = None
    tuned_as: str
    views: int


class Blank(BaseModel):
    """The blank project: what Guitar Pro needs beside the music."""

    score: str
    track: str
    staff: str
    drums: tuple[Sound, ...]
    families: dict[Literal["guitar", "bass", "drums", "other"], Family]


@cache
def blank() -> Blank:
    """The blank project in `data/guitarpro/blank.toml`."""
    with (data_dir() / "guitarpro" / "blank.toml").open("rb") as file:
        return Blank.model_validate(tomllib.load(file))


def write_gp(song: Song) -> bytes:
    """The bytes of a `.gp` file with the song in it.

    A pitched track keeps its instrument, with the sound of its family: guitar, bass or piano. A
    drum track gets Guitar Pro's own kit, and raises `GpFileError` for a sound the kit lacks.
    """
    views = [_family(track).views for track in song.tracks]
    parts = {
        "VERSION": b"7.0",
        "Content/": b"",
        # A list of settings with nothing in it, so each keeps Guitar Pro's default.
        "Content/BinaryStylesheet": bytes(4),
        "Content/LayoutConfiguration": _layout(len(views)),
        "Content/PartConfiguration": _views(views),
        SCORE: _score(song).encode(),
    }
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, content in parts.items():
            entry = zipfile.ZipInfo(name, ZIP_TIME)
            entry.create_system = 0  # Whatever system this runs on.
            entry.compress_type = zipfile.ZIP_DEFLATED if content else zipfile.ZIP_STORED
            entry.external_attr = 0x10 if entry.is_dir() else 0
            archive.writestr(entry, content)
    return out.getvalue()


def _views(views: list[int]) -> bytes:
    """Which staves each view shows: the view of every track first, then one for each track. A
    view is a flag for multi-bar rests, its number of tracks, and a byte of `Family.views` for each
    track. The view open at first, the first track's, is last."""
    shown = [views, *([view] for view in views)]
    body = b"".join(struct.pack(">?i", False, len(view)) + bytes(view) for view in shown)
    return struct.pack(">i", len(shown)) + body + struct.pack(">i", 1)


def _layout(tracks: int) -> bytes:
    """The zoom, 4 for 100%, the page view, a flag for the cursor over every voice, whether each
    track of each of `_views` is visible, and the index of the track that is open."""
    return struct.pack(">i??", 4, False, False) + b"\xff" * (2 * tracks) + bytes(4)


class _Rows:
    """One of the score's flat lists, as it is written."""

    def __init__(self, tag: str) -> None:
        self.tag = tag
        self.rows: list[str] = []
        self.ids: dict[str, int] = {}

    def add(self, body: str) -> int:
        """The ID of a new row."""
        self.rows.append(body)
        return len(self.rows) - 1

    def shared(self, body: str) -> int:
        """The ID of the row that says the same, or of a new one."""
        if body not in self.ids:
            self.ids[body] = self.add(body)
        return self.ids[body]

    def __str__(self) -> str:
        return _tag(f"{self.tag}s", *(_tag(self.tag, row, id=i) for i, row in enumerate(self.rows)))


def _score(song: Song) -> str:
    """The XML of `score.gpif`."""
    bars, voices, beats, notes, rhythms = map(_Rows, ("Bar", "Voice", "Beat", "Note", "Rhythm"))

    def voice_id(track: Track, voice: Voice | None) -> str:
        if voice is None:
            return NO_VOICE
        ids = [
            beats.shared(
                _beat_xml(
                    beat,
                    rhythms.shared(_rhythm_xml(beat.rhythm)),
                    [notes.shared(_note_xml(note, track)) for note in beat.notes],
                )
            )
            for beat in voice
        ]
        return str(voices.add(_tag("Beats", _joined(ids))))

    staves = [(track, staff) for track in song.tracks for staff in track.staves]
    master_bars: list[str] = []
    for index, master_bar in enumerate(song.master_bars):
        ids = [
            bars.add(
                _tag("Clef", escape(staff.bars[index].clef))
                + _tag("Voices", _joined(voice_id(track, v) for v in staff.bars[index].voices))
            )
            for track, staff in staves
        ]
        master_bars.append(_master_bar_xml(master_bar, ids))
    return '<?xml version="1.0" encoding="utf-8"?>\n' + _tag(
        "GPIF",
        blank().score.lstrip(),
        _tag(
            "MasterTrack",
            _tag("Tracks", _joined(range(len(song.tracks)))),
            _tag("Automations", *map(_tempo_xml, song.tempos)),
            _tag("Anacrusis") if song.anacrusis else "",
        ),
        _tag("AudioTracks"),
        _tag("Tracks", *(_track_xml(track, i) for i, track in enumerate(song.tracks))),
        _tag("MasterBars", *master_bars),
        *map(str, (bars, voices, beats, notes, rhythms)),
    )


def _joined(items: Iterable[object]) -> str:
    return " ".join(map(str, items))


def _tag(tag: str, /, *content: str, **attributes: object) -> str:
    """An element, its content already XML."""
    start = tag + "".join(f" {key}={quoteattr(str(v))}" for key, v in attributes.items())
    inside = "".join(content)
    return f"<{start}>{inside}</{tag}>\n" if inside else f"<{start} />\n"


def _cdata(text: str) -> str:
    """Text as CDATA, without the characters XML can't hold."""
    allowed = re.sub("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", text)
    return f"<![CDATA[{allowed.replace(']]>', ']]]]><![CDATA[>')}]]>"


def _value(name: str, value: object) -> str:
    """A field's element: empty for a flag that is set."""
    if isinstance(value, float):
        return _tag(name, f"{value:f}")
    return _tag(name) if value is True else _tag(name, escape(str(value)))


def _properties(fields: dict[str, object], tags: Mapping[str, str], *more: str) -> str:
    """The `Properties` of a beat or a note, taken out of its fields."""
    return _tag(
        "Properties",
        *(
            _tag("Property", _value(tag, fields.pop(name)), name=name)
            for name, tag in tags.items()
            if name in fields
        ),
        *more,
    )


def _x_properties_xml(properties: tuple[XProperty, ...]) -> str:
    rows = (_tag("XProperty", _tag(tag, escape(v)), id=key) for key, tag, v in properties)
    return _tag("XProperties", *rows) if properties else ""


def _family(track: Track) -> Family:
    families = blank().families
    if track.instrument == "drumKit":
        return families["drums"]
    for family in ("bass", "guitar"):
        if track.instrument.lower().endswith(family):
            return families[family]
    return families["other"]


def _elements_xml(instrument: Iterable[Sound]) -> str:
    return "".join(
        _tag(
            "Element",
            _tag("Name", escape(name)),
            _tag("Type", kind),
            _tag("SoundbankName", soundbank),
            _tag("Articulations", *map(_sound_xml, sounds)),
        )
        for (name, kind, soundbank), sounds in groupby(instrument, key=lambda sound: sound[:3])
    )


def _sound_xml(sound: Sound) -> str:
    return _tag(
        "Articulation",
        _tag("Name", escape(sound.name)),
        _tag("StaffLine", str(sound.staff_line)),
        _tag("Noteheads", sound.noteheads),
        _tag("TechniquePlacement", sound.placement),
        _tag("TechniqueSymbol", sound.symbol),
        _tag("InputMidiNumbers", "" if sound.midi is None else str(sound.midi)),
        _tag("OutputRSESound", sound.rse_sound),
        _tag("OutputMidiNumber", str(sound.output)),
    )


def _track_xml(track: Track, index: int) -> str:
    family = _family(track)
    drums = track.instrument == "drumKit"
    # Channel 10, 9 here, is the drums'.
    channels = [channel for channel in range(16) if channel != 9]
    channel, second = (9, 9) if drums else (channels[(2 * index + i) % 15] for i in (0, 1))
    words = re.sub("(?<!^)([A-Z])", r" \1", track.instrument)
    staves = "".join(
        Template(blank().staff.lstrip()).substitute(
            capo_fret=staff.capo_fret,
            no_strings="0" * len(staff.tuning),
            tuning=_joined(staff.tuning),
            tuned_as=family.tuned_as,
        )
        for staff in track.staves
    )
    return Template(blank().track.lstrip()).substitute(
        family.model_dump(exclude={"patch"}),
        id=index,
        name=_cdata(track.name),
        instrument=escape(track.instrument),
        instrument_name="Drums" if drums else escape(words[:1].upper() + words[1:]),
        elements=_elements_xml(blank().drums if drums else [PITCHED]),
        chromatic=track.chromatic,
        octave=track.octave,
        patch=_tag("RSE", _tag("SoundbankPatch", family.patch)) if family.patch else "",
        channel=channel,
        second_channel=second,
        staves=staves,
    )


def _number(number: float) -> str:
    """Every digit it takes to read the same number back."""
    return repr(number).removesuffix(".0")


def _tempo_xml(tempo: Tempo) -> str:
    return _tag(
        "Automation",
        _tag("Type", "Tempo"),
        _tag("Linear", str(tempo.linear).lower()),
        _tag("Bar", str(tempo.bar)),
        _tag("Position", _number(tempo.position)),
        _tag("Visible", str(tempo.visible).lower()),
        _tag("Text", _cdata(tempo.text)) if tempo.text is not None else "",
        _tag("Value", f"{_number(tempo.bpm)} {tempo.unit}"),
    )


def _master_bar_xml(bar: MasterBar, bars: list[int]) -> str:
    transpose_as = _tag("TransposeAs", escape(bar.transpose_as)) if bar.transpose_as else ""
    section = ""
    if bar.section is not None:
        letter, text = _cdata(bar.section.letter), _cdata(bar.section.text)
        section = _tag("Section", _tag("Letter", letter), _tag("Text", text))
    fermatas = [
        _tag("Fermata", *(_value(name, value) for name, value in _set_fields(f, set()).items()))
        for f in bar.fermatas
    ]
    return _tag(
        "MasterBar",
        _tag(
            "Key",
            _tag("AccidentalCount", str(bar.accidental_count)),
            _tag("Mode", escape(bar.mode)),
            transpose_as,
        ),
        _tag("Time", f"{bar.time[0]}/{bar.time[1]}"),
        _tag("Bars", _joined(bars)),
        section,
        _tag("TripletFeel", bar.triplet_feel) if bar.triplet_feel else "",
        _tag("Fermatas", *fermatas) if fermatas else "",
    )


def _rhythm_xml(rhythm: Rhythm) -> str:
    dots, tuplet = rhythm.augmentation_dot, rhythm.primary_tuplet
    return (
        _tag("NoteValue", rhythm.note_value)
        + (_tag("AugmentationDot", count=dots) if dots else "")
        + (_tag("PrimaryTuplet", num=tuplet[0], den=tuplet[1]) if tuplet else "")
    )


def _beat_xml(beat: Beat, rhythm: int, notes: list[int]) -> str:
    fields = _set_fields(beat, {"rhythm", "notes", "whammy", "free_text", "x_properties"})
    properties = _properties(fields, BEAT_PROPERTIES)
    grace = _value("GraceNotes", fields.pop("GraceNotes")) if beat.grace_notes else ""
    dynamic = _value("Dynamic", fields.pop("Dynamic")) if beat.dynamic else ""
    whammy = ""
    if beat.whammy is not None:
        points = _set_fields(beat.whammy, set()).items()
        whammy = _tag("Whammy", **{n[0].lower() + n[1:]: f"{value:f}" for n, value in points})
    return "".join(
        (
            grace,
            dynamic,
            _tag("Rhythm", ref=rhythm),
            _tag("TransposedPitchStemOrientation", "Undefined"),
            _tag("ConcertPitchStemOrientation", "Undefined"),
            whammy,
            *(_value(name, value) for name, value in fields.items()),
            _tag("FreeText", _cdata(beat.free_text)) if beat.free_text is not None else "",
            _tag("Notes", _joined(notes)) if notes else "",
            properties,
            _x_properties_xml(beat.x_properties),
        )
    )


def _note_xml(note: Note, track: Track) -> str:
    left_out = {"bend", "tie_origin", "tie_destination", "instrument_articulation", "x_properties"}
    fields = _set_fields(note, left_out)
    drums = track.instrument == "drumKit"
    written = note.midi - track.chromatic - 12 * track.octave
    properties = _properties(
        fields,
        NOTE_PROPERTIES,
        *(
            _tag("Property", _value("Float", value), name=f"Bend{name}")
            for name, value in (_set_fields(note.bend, set()) if note.bend else {}).items()
        ),
        _tag("Property", _pitch_xml(None if drums else note.midi), name="ConcertPitch"),
        _tag("Property", _pitch_xml(None if drums else written), name="TransposedPitch"),
    )
    tie = ""
    if note.tie_origin or note.tie_destination:
        ends = {"origin": note.tie_origin, "destination": note.tie_destination}
        tie = _tag("Tie", **{end: str(tied).lower() for end, tied in ends.items()})
    return "".join(
        (
            *(_value(name, value) for name, value in fields.items()),
            tie,
            _tag("InstrumentArticulation", str(_articulation(note, track) if drums else 0)),
            properties,
            _x_properties_xml(note.x_properties),
        )
    )


def _set_fields(part: _Part, left_out: set[str]) -> dict[str, object]:
    """The part's fields that aren't at their default, by the file's names."""
    return part.model_dump(by_alias=True, exclude_defaults=True, exclude=left_out)


def _articulation(note: Note, track: Track) -> int:
    """The place in the blank project's kit of the drum sound a note plays in its track's."""
    place = note.instrument_articulation
    midi = track.articulations[place] if place < len(track.articulations) else None
    kit = [drum.midi for drum in blank().drums]
    if place < len(kit) and kit[place] == midi:
        return place
    if midi not in kit:
        raise GpFileError(f"{track.name!r} plays a drum sound Guitar Pro's kit doesn't have")
    return kit.index(midi)


def _pitch_xml(midi: int | None) -> str:
    """A pitch spelled with sharps, where middle C, 60, is C5. A drum has C-1."""
    step, octave = ("C", -1) if midi is None else (_STEPS[midi % 12], midi // 12)
    return _tag(
        "Pitch",
        _tag("Step", step[0]),
        _tag("Accidental", step[1:]),
        _tag("Octave", str(octave)),
    )


_STEPS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
