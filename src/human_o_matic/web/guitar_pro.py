"""What the Guitar Pro tab asks the worker: a `.gp` file's tracks, and its song as a zip of MIDI
files (section 3 of `docs/plans/2026-12-17-guitar-pro.md`, and ADR 0190), and for its other form,
what can play a row, and MIDI files as one `.gp` file.

Each call takes the files' bytes again and keeps nothing of them. A reply names the tracks, or the
rows, by their index, and holds no note. Whatever the file can make long, its names and what was
changed, is cut here, so a hostile file can't fill the page. The zip is stored, not compressed, and
its entries have one fixed date, so the same file and choices give the same bytes wherever the
engine runs, as does the `.gp`, which `write_gp` writes the same way.
"""

import unicodedata
import zipfile
from collections.abc import Callable, Iterable, Mapping
from io import BytesIO
from itertools import chain, groupby, islice
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from human_o_matic.guitarpro.from_midi import (
    MAX_CHANGES,
    MAX_ROWS,
    Played,
    Row,
    Strings,
    from_midi,
)
from human_o_matic.guitarpro.gpif import (
    ZIP_TIME,
    GpFileError,
    Song,
    Track,
    Unread,
    read_gp,
    write_gp,
)
from human_o_matic.guitarpro.guitars import Guitar, Tunings, bass, guitars
from human_o_matic.guitarpro.to_midi import MAX_NAME, Change, Choice, Converted, Drums, to_midi
from human_o_matic.midi.io import MidiSong
from human_o_matic.normalize.grid import Grid
from human_o_matic.reports import BeatKey
from human_o_matic.service import Reply, ToolError, built_in_kit

PLAIN = "plain"
"""The instrument that is plain MIDI. Any other is a guitar's ID, or a kit as `library/kit`."""
BASS = "bass"
OTHER = "other"
"""A row's instruments but a guitar's ID and a kit: a bass, and anything else, both plain MIDI."""
MAX_LISTED = 40
"""The changes a reply holds, beside the count of them all. A real song has at most 25."""
MAX_RUNS = 6
"""The runs of bars each change gives, beside the count of the bars after them."""
MAX_WHAT = 120
"""A change is cut here, since it can hold a name of the file's."""
MAX_STEM = 50
"""A track's name is cut here in its file's name, which every system can then hold."""


class TrackChoice(BaseModel):
    """What plays a track, and the answers to what a kit couldn't place."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    instrument: str
    unmapped: dict[int, str] = Field(default_factory=dict[int, str])
    substitutions: dict[str, str] = Field(default_factory=dict[str, str])


class MidiRow(BaseModel):
    """A row of the MIDI files' form: its file, by its display name and its size among the bytes
    sent, the track it goes in, what played it, in which tuning, and the answers so far: a drum
    kit's, and the track's unclear beats', given on its first row."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    size: int = Field(ge=0)
    track: str
    instrument: str
    tuning: str | None = None
    """One of its guitar's or the bass's tunings, its standard one when none is given."""
    unmapped: dict[int, str] = Field(default_factory=dict[int, str])
    substitutions: dict[str, str] = Field(default_factory=dict[str, str])
    grids: dict[BeatKey, Grid] = Field(default_factory=dict[BeatKey, Grid])


def gp_tracks(name: str, data: bytes) -> Reply:
    """The tracks of the `.gp` file the page sends: each one's name, whether it is a drum kit, and
    the first guess at what plays it, with the guitars a track can take. Raises `ToolError`."""
    song, _ = _read(name, data)
    return {
        "file": name,
        "tracks": [
            {
                "name": track.name[:MAX_NAME],
                "drums": track.instrument == "drumKit",
                "guess": _guess(track),
            }
            for track in song.tracks
        ],
        "guitars": [{"id": guitar.id, "name": guitar.name} for guitar in guitars().values()],
    }


def gp_to_midi(
    name: str, data: bytes, choices: dict[int, TrackChoice], download: bool = False
) -> Reply | bytes:
    """The song with each track of `choices` played by its instrument, any other skipped: what is
    still asked or refused, by track, and what was changed or left out, or with `download`, once
    nothing is, the zip of its MIDI files. Raises `ToolError`."""
    if not choices:
        raise ToolError("choose an instrument for at least one track")
    song, unread = _read(name, data)
    played: dict[int, Choice] = {index: _choice(choice) for index, choice in choices.items()}
    try:
        made = to_midi(song, played)
    except ValueError as error:
        raise ToolError(f"{name}: {error}") from error
    if download and not (made.decisions or made.refused):
        return _zipped(
            {index: _file_name(song, index, played[index]) for index in made.files}, made
        )
    return {
        "file": name,
        "files": len(made.files),
        "decisions": [
            {"track": index, "requests": [request.model_dump(mode="json") for request in asked]}
            for index, asked in made.decisions.items()
        ],
        "refused": [{"track": index, "why": why} for index, why in made.refused.items()],
        **_listed(made.changes, [each for each in unread if each.track in {None, *played}]),
    }


def gp_instruments() -> Reply:
    """What can play a row of MIDI beside a drum kit and anything else: each guitar and the bass,
    with their tunings and the one a row takes first."""
    strung: list[JsonValue] = [
        {"id": guitar.id, "name": guitar.name, **_tunings(guitar)} for guitar in guitars().values()
    ]
    return {"guitars": strung, "bass": _tunings(bass())}


def _tunings(strung: Tunings) -> Reply:
    return {"tunings": [*strung.tunings], "standard": strung.standard}


def midi_to_gp(
    read: Callable[[str, bytes], MidiSong],
    data: bytes,
    bpm: float,
    rows: Annotated[list[MidiRow], Field(min_length=1, max_length=MAX_ROWS)],
    times: Annotated[dict[int, tuple[int, int]], Field(max_length=MAX_CHANGES)] | None = None,
    bpms: Annotated[dict[int, float], Field(max_length=MAX_CHANGES)] | None = None,
    download: bool = False,
) -> Reply | bytes:
    """The rows' files, sent one after another in `data` and each read by `read`, as one song at
    `bpm`, with the time signatures of `times` and the tempos of `bpms`, each by the bar it is from,
    counted from 0: what is still asked or refused, by row, and what was changed, or with
    `download`, once nothing is, the `.gp` file. Raises `ToolError`."""
    if sum(row.size for row in rows) != len(data):
        raise ToolError("rows: their sizes don't add up to the files sent")
    played: list[Row] = []
    start = 0
    for index, row in enumerate(rows):
        song = read(row.name, data[start : start + row.size])
        start += row.size
        played.append(Row(name=row.track, song=song, played=_played(index, row), grids=row.grids))
    try:
        made = from_midi(played, bpm, times, bpms)
    except ValueError as error:
        raise ToolError(str(error)) from error
    if download and made.song is not None:
        return write_gp(made.song)
    return {
        "tracks": 0 if made.song is None else len(made.song.tracks),
        "decisions": [
            {"row": index, "requests": [request.model_dump(mode="json") for request in asked]}
            for index, asked in made.decisions.items()
        ],
        "refused": [{"row": index, "why": why} for index, why in made.refused.items()],
        **_listed(made.changes, (), by="row"),
    }


def _played(index: int, row: MidiRow) -> Played:
    """What played a row. Raises `ToolError` for an instrument or a tuning there is none of."""
    if row.instrument == OTHER:
        return "other"
    guitar = guitars().get(row.instrument)
    if guitar is None and row.instrument != BASS:
        return Drums(
            kit=built_in_kit(row.instrument, f"row {index + 1}'s instrument"),
            unmapped=row.unmapped,
            substitutions=row.substitutions,
        )
    strung = guitar or bass()
    tuning = row.tuning or strung.standard
    if tuning not in strung.tunings:
        named = guitar.name if guitar else "the bass"
        raise ToolError(f"row {index + 1}'s tuning: {named} has no tuning {tuning!r}")
    return Strings(tuning=strung.tunings[tuning], guitar=guitar)


def _read(name: str, data: bytes) -> tuple[Song, tuple[Unread, ...]]:
    try:
        return read_gp(data)
    except GpFileError as error:
        raise ToolError(f"{name}: {error}") from error


def _guess(track: Track) -> str | None:
    """None for a drum track: only the page knows the last kit chosen."""
    if track.instrument == "drumKit":
        return None
    fitting = (guitar.id for guitar in guitars().values() if track.instrument in guitar.guess_for)
    return next(fitting, PLAIN)


def _choice(choice: TrackChoice) -> Choice:
    if choice.instrument == PLAIN:
        return PLAIN
    guitar = guitars().get(choice.instrument)
    if guitar is not None:
        return guitar
    return Drums(
        kit=built_in_kit(choice.instrument, "instrument"),
        unmapped=choice.unmapped,
        substitutions=choice.substitutions,
    )


def _listed(changes: Iterable[Change], unread: Iterable[Unread], by: str = "track") -> Reply:
    """The first of what was changed or left out, the conversion's before the reading's, and the
    count of it all, each by its track's index, or its row's, under `by`."""
    changes, unread = [*changes], [*unread]
    left = (
        Change(what=f"Not read from the file: {each.what}", track=each.track, bars=each.bars)
        for each in unread
    )
    first: list[JsonValue] = []
    for change in islice(chain(changes, left), MAX_LISTED):
        runs = _runs(change.bars)
        shown = runs[:MAX_RUNS]
        first.append(
            {
                by: change.track,
                "what": change.what[:MAX_WHAT],
                "bars": [[start, bars] for start, bars in shown],
                "more": len(change.bars) - sum(bars for _, bars in shown),
            }
        )
    return {"changes": first, "count": len(changes) + len(unread)}


def _runs(bars: Iterable[int]) -> list[tuple[int, int]]:
    """Bars in order as runs: the first of each, from 0, and how many."""
    runs = (
        [bar for _, bar in run]
        for _, run in groupby(enumerate(bars), key=lambda item: item[1] - item[0])
    )
    return [(run[0], len(run)) for run in runs]


def _cleaned(text: str) -> str:
    """A name with only letters, digits, spaces, `-` and `_`, one space at a time."""
    kept = (c for c in unicodedata.normalize("NFC", text) if c.isalnum() or c in " -_")
    return " ".join("".join(kept).split())


def _file_name(song: Song, index: int, choice: Choice) -> str:
    """`<track>-<instrument>`."""
    track = _cleaned(song.tracks[index].name[:MAX_NAME])[:MAX_STEM].strip()
    match choice:
        case Drums(kit=kit):
            # A library's one kit goes without saying.
            instrument = kit.library.name if len(kit.library.kits) == 1 else kit.label
        case Guitar(name=instrument):
            pass
        case _:
            instrument = "Plain MIDI"
    return f"{track or f'Track {index + 1}'}-{_cleaned(instrument)}"


def _zipped(names: Mapping[int, str], made: Converted) -> bytes:
    """Each track's file under its name, numbered when it repeats, in any case of its letters, as
    systems that don't tell them apart would otherwise keep one of the two."""
    out = BytesIO()
    used: set[str] = set()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as archive:
        for index, name in names.items():
            numbered = chain([name], (f"{name} {number}" for number in range(2, len(names) + 2)))
            free = next(each for each in numbered if each.casefold() not in used)
            used.add(free.casefold())
            archive.writestr(zipfile.ZipInfo(f"{free}.mid", ZIP_TIME), made.files[index])
    return out.getvalue()
