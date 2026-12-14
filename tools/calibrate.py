"""Calibration from the performed MIDI in `private/midi/`. This version measures; fitting follows.

Every file of a folder that `private/data/midi-folders.toml` assigns a kit is read through that
kit with `normalize()`, as the app reads a song, and cut into grooves (ADR 0059): a file of up to
`WINDOW_BARS` bars is one groove, and a longer one is cut into equal windows of at most that. Each
groove gets the statistics the engine is tested on (`render/measure.py`, ADR 0061):
- **energy:** the mean velocity of its normal-typed notes;
- **dynamic range:** the mean, over drums with two or more, of the spread of their normal-typed
  notes' velocities;
- **timing spread:** the spread of its notes' offsets from the grid, graces left out, in ms;
- **feel:** the mean offset of its snare and rider hits less that of its kicks, in ms.

What a file leaves open is measured around (ADR 0059): notes its kit doesn't map are left out and
counted, as are notes on the pitches its folder's assignment leaves out (ADR 0057), ambiguous
beats keep the quantizer's best guess, and a file without a tempo has its velocities measured and
its timing not. A file that can't be read, or whose drum track is unclear, is counted with why.

Timing is measured only on a groove with at least `MIN_NOTES` notes, graces left out, and not on
one held to the grid (ADR 0060): one whose notes pile up at one offset from the grid, more than
`ON_GRID` of them there and more than `SPIKE` times as many as one step either side, as
quantizing all or some of its drums leaves them; or whose notes spread by under `MIN_STEPS`
steps, as quantized notes with a tick or so of jitter do. A step is the smallest gap between the
groove's offsets, a tick unless the file was saved at a finer resolution than it was played at.

Grooves the grid doesn't fit are left out of the timing fits (ADR 0064): a groove with more than
`MISFIT` of its notes over 20 ms from their grid point. `--misfit SHARE` measures with another
share, and the report shows the bands with those grooves left out and, beside, kept in. A pack, a
folder's first-level subfolder, is a source (ADR 0063), so a band is flagged when one pack supplies
most of it. Velocities are fitted once for every style (ADR 0065), on every groove whose velocities
aren't flat.

Each groove also gives what each limb's dynamics are fitted on: the kick's own noise, the spread
of either foot's kick hits about each class's mean (ADR 0152); the lift on the bar's first beat, of
its hits there over its other quarter-note hits, by limb (ADR 0155); and how much louder a cymbal
hit is with a snare hit than without (ADR 0154). A folder whose assignment says it was played on
an electronic kit (`electronic`) is marked, so the fits can tell its grooves from the others'.
A note on the bar's first beat is left out of its role's quarter-note level, which the lift
gives instead.

A folder's `info.csv`, when it has one, labels its files: each row's `beat_type`, `beat` or
`fill`, for the file its `midi_filename` names, relative to the folder. The fills' fit reads the
grooves of files labelled `fill`.

The song's timing drift is measured on whole files, not windows, of the folders whose assignment
says they were played to a click at the file's own tempo (`drift`): a take with performed timing,
spanning at least `DRIFT_QUARTERS` quarter notes, gives its onsets' offsets as a variogram, half
their squared difference summed by lag (`take`), after taking out each limb's mean and the take's
own pattern by place in the bar, which is no drift. The grid and misfit rules apply to the whole
take.

`measure` prints, for every folder pooled and then for each one, how many files and grooves were
measured and why any weren't, the distribution of timing spread of the grooves with performed
timing, the grooves the shared velocity fit would draw on, the bands that cuts at the thirds, at
whole milliseconds near them, and at thirds that count each pack the same would make, and each
pack's counts. With `--excluded` it also measures the timing of the folders the assignments leave
out, apart from the rest, through a kit in which every pitch is a drum of its own, since an
offset from the grid needs no name. Nothing is written: the numbers name folders, so they stay on
the screen (ADR 0007).

`fit` fits the styles on the same grooves (`fit_styles.py`), prints what each fit drew on, every
value beside the placeholder's, and anything that runs against Appendix A's directions or the
plan's limits, and writes `data/styles/`, or with `--check` compares with it and writes nothing.

Run from the repository root:
    uv run python tools/calibrate.py measure
    uv run python tools/calibrate.py measure --excluded --cuts 4,8
    uv run python tools/calibrate.py fit [--check]
"""

import argparse
import csv
import math
import sys
import time
import tomllib
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise
from pathlib import Path, PurePosixPath
from typing import Literal, cast

import numpy as np

from human_o_matic.controls import StyleName
from human_o_matic.decisions import DecisionRequired
from human_o_matic.instruments.drums import drum_parts
from human_o_matic.maps.kit import DrumKit
from human_o_matic.maps.loader import built_in_vocabulary
from human_o_matic.maps.schema import Library
from human_o_matic.midi.io import MidiFileError, read_midi
from human_o_matic.midi.tempo import FloatArray, tempo_map
from human_o_matic.midi.tracks import choose_drum_track
from human_o_matic.normalize.grid import FAR_MS
from human_o_matic.normalize.pipeline import normalize
from human_o_matic.normalize.score import Score, ScoreNote
from human_o_matic.render.parts import BODIES, METRIC_LEVELS, Body, Limb, Part, Role
from human_o_matic.render.style import PLACEHOLDER
from human_o_matic.resources import data_dir
from midi_folders import ASSIGNMENTS, MIDI, AssignmentError, Assignments, folders, midi_files

WINDOW_BARS = 16
"""The most bars a groove spans. The engine's 3.1 ms at the defaults is measured over 16 bars
(ADR 0051), and slow drift shows more over longer stretches."""
MIN_NOTES = 32
"""The fewest notes, graces left out, whose offsets give a groove a timing spread."""
ON_GRID = 0.2
"""More than this share of a groove's notes at one offset from the grid, with a spike there, holds
it to the grid."""
SPIKE = 2.0
"""A pile at one offset is a spike when it holds more than this many times as many notes as the
offsets one step either side, on average. A smooth spread, however narrow, holds about as many
there."""
MIN_STEPS = 1.5
"""A groove whose offsets spread by less than this many steps is held to the grid: quantized
notes with a tick or so of jitter, tighter than any drummer at 480 PPQ."""
MISFIT = 0.1
"""A groove with more than this share of its notes over 20 ms from their grid point is one the
grid doesn't fit, left out of the timing fits (ADR 0064). A drummer at the plan's loosest, 12 ms,
puts about this share there by chance."""
NO_TEMPO_BPM = 120.0
"""The tempo a file without one is normalized at, for its velocities only. Its timing is left
out, since its milliseconds would be made up."""
FLAT_NOTES = 4
"""A drum needs this many normal-typed notes in a groove to tell flat velocities from varied."""
NEAR_ONE_PACK = 0.9
"""A band is flagged when one pack supplies at least this much of its grooves (ADR 0063)."""
DRIFT_QUARTERS = 64.0
"""The fewest quarter notes, first note to last, a take spans to feed the drift fit: longer than
the windows the other fits read, since the drift is slow."""
LAG_EDGES = (0.0, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0, 512.0, 1024.0)
"""The lags, in quarter notes, a take's variogram is summed between."""
LABELS = "info.csv"
"""A folder's file of labels, beat or fill, by file."""
PERCENTILES = (5, 10, 25, 33, 50, 67, 75, 90, 95)
HISTOGRAM_MS = 15
"""The histogram has a bin per millisecond up to this, and one for everything above."""
EXIT_USAGE = 2

type Timing = Literal["performed", "on_grid", "no_tempo", "too_few"]
"""Whether a groove's timing is measured, or why not."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Detail:
    """What the style fits read from one groove: its aggregates, never its notes."""

    roles: dict[Role, tuple[float, int]] = field(default_factory=dict[Role, tuple[float, int]])
    """Each role's mean velocity over its normal-typed notes, and how many there are."""
    metric: dict[tuple[Role, int], tuple[float, int]] = field(
        default_factory=dict[tuple[Role, int], tuple[float, int]]
    )
    """The same by role and metric level, the notes on the bar's first beat left out."""
    noise: float | None = None
    """The mean spread of the normal-typed notes' velocities on one drum in one role, riders left
    out, since their strong and weak hits differ by design."""
    kick_noise: float | None = None
    """The spread of the normal-typed kick hits, either foot's, about their class's mean, the
    classes being their role, foot, metric level and whether they are on the bar's first beat, as
    `_class_noise` measures it."""
    beat_one: dict[Body, float] = field(default_factory=dict[Body, float])
    """How much louder each limb's normal-typed hits on the bar's first beat are than its other
    quarter-note hits of their class, fills left out."""
    with_snare: float | None = None
    """How much louder a normal-typed cymbal hit, rider or accent, is on a grid point with a snare
    hit not typed soft than without one, in its class, the bar's first beat left out."""
    rider_gap: float | None = None
    """How much louder the strong alternating rider hits are than the weak ones."""
    rider_noise: float | None = None
    """The spread of the normal-typed rider hits' velocities about their class's mean on one
    drum, the classes being the alternating strong and weak hits and the other hits by shape and
    metric level, as `_rider_noise` measures it."""
    alternating_noise: float | None = None
    """The same over the alternating hits alone, strong and weak (ADR 0153)."""
    accent: float | None = None
    """How much louder accent-typed notes are than normal ones, over the drums with both."""
    soft_sd: float | None = None
    """The mean spread of the soft-typed notes' velocities on one drum."""
    fill_metric: dict[int, float] = field(default_factory=dict[int, float])
    """How much louder a fill's notes on each metric level are than its notes on average."""
    fill_rise: float | None = None
    """How much louder the fill notes in the second half of their crescendo are than the rest."""
    fill_into: float | None = None
    """How much further into the crescendo, from 0 to 1, those notes are than the rest, on
    average, which turns the rise into the style's crescendo."""
    shared_var: float | None = None
    """The variance of the offset an onset's hits share, in ms², with what limbs add left out."""
    jitter_var: float | None = None
    """The variance of each hit's own offset about its onset's, in ms²."""
    limbs: dict[Limb, float] = field(default_factory=dict[Limb, float])
    """Each limb's mean offset less the `other` limb's, in ms."""
    bpm: float = 0.0
    """The tempo at its first note."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Groove:
    """One groove's statistics."""

    folder: str
    pack: str
    """The folder and the subfolder the file is in, or the folder alone for a file directly in
    it. A pack is a source (ADR 0063)."""
    file: str
    """Its path under the folder of folders."""
    bars: tuple[int, int]
    """Its first bar and the bar after its last, counted from 0."""
    notes: int
    """Its notes, graces left out."""
    at_one_offset: float
    """The share of those notes at the groove's most common offset from the grid, in ticks."""
    spike: float
    """How many times as many notes are at that offset as one step either side, on average."""
    steps: float
    """The spread of the notes' offsets, in steps."""
    timing: Timing
    far: float
    """The share of its notes more than 20 ms from their grid point."""
    ambiguous: float
    """The share of its beats whose grid is a guess."""
    spread_ms: float | None
    feel_ms: float | None
    energy: float | None
    dynamic_range: float | None
    flat: bool | None
    """Every drum with `FLAT_NOTES` normal-typed notes or more has at most two velocities, as a
    programmed part does; None when no drum has that many."""
    detail: Detail = field(default_factory=Detail)
    label: str | None = None
    """Its file's label from its folder's `LABELS`, `beat` or `fill`, if it has one."""
    electronic: bool = False
    """Its folder was played on an electronic kit."""

    def misfit(self, share: float | None) -> bool:
        """Whether the grid doesn't fit it: more than `share` of its notes far from the grid."""
        return share is not None and self.far > share


@dataclass(frozen=True, slots=True, kw_only=True)
class Take:
    """What the drift fit reads from a whole file with performed timing: its onsets' variogram,
    summed by lag between `LAG_EDGES`, never its notes."""

    pack: str
    far: float
    """The share of its notes more than 20 ms from their grid point."""
    sums: tuple[float, ...]
    """Half the squared difference of two onsets' offsets, in ms², summed over the pairs whose
    lag falls in each bin."""
    counts: tuple[int, ...]
    """The pairs in each bin."""
    lags: tuple[float, ...]
    """Their lags summed, in quarter notes."""

    def misfit(self, share: float | None) -> bool:
        return share is not None and self.far > share


@dataclass(slots=True)
class FileResult:
    path: str
    folder: str
    grooves: list[Groove] = field(default_factory=list[Groove])
    label: str | None = None
    """The file's label from its folder's `LABELS`, if it has one."""
    electronic: bool = False
    """Its folder was played on an electronic kit."""
    take: Take | None = None
    """What the drift fit reads, for a take long enough with performed timing."""
    problem: str | None = None
    """Why the file wasn't measured."""
    unmapped: int = 0
    """Notes its kit doesn't map, left out of every statistic."""
    left_out: int = 0
    """Notes on pitches its folder's assignment leaves out, left out of every statistic."""
    ambiguous_beats: int = 0
    tempo: bool = True


@dataclass(frozen=True, slots=True)
class Source:
    """How a file is read: through a kit, with some pitches left out."""

    kit: DrumKit
    leave_out: frozenset[int] = frozenset()
    drift: bool = False
    """Its long takes feed the drift fit: played to a click at the file's own tempo."""
    electronic: bool = False
    """Played on an electronic kit."""


def every_pitch_kit() -> DrumKit:
    """A kit in which every pitch is a drum of its own, `sample.1.hit` for note 0 and so on, for
    measuring timing without trusting any names. It is built here, never loaded from a file."""
    library = Library.model_validate(
        {
            "schema": 1,
            "id": "every-pitch",
            "name": "Every pitch a drum of its own",
            "kits": [
                {
                    "id": "default",
                    "name": "Every pitch",
                    "articulations": [
                        {
                            "name": f"sample.{pitch + 1}.hit",
                            "notes": [pitch],
                            "source": "inferred",
                            "confidence": "low",
                        }
                        for pitch in range(128)
                    ],
                }
            ],
        }
    )
    return DrumKit(library, library.kits[0], built_in_vocabulary())


def measure_file(
    path: Path, relative: PurePosixPath, source: Source, label: str | None = None
) -> FileResult:
    """A file's grooves, or why it couldn't be measured."""
    folder = relative.parts[0]
    result = FileResult(
        path=str(relative), folder=folder, label=label, electronic=source.electronic
    )
    try:
        song = read_midi(path)
        drums = choose_drum_track(song).track
    except (OSError, MidiFileError) as error:
        result.problem = f"not read: {error}"
        return result
    except DecisionRequired as asked:
        result.problem = f"{asked.request.kind}: needs an answer"
        return result
    if source.leave_out:
        kept = tuple(
            note for note in song.notes if note.track != drums or note.pitch not in source.leave_out
        )
        result.left_out = len(song.notes) - len(kept)
        song = replace(song, notes=kept)
    try:
        tempo_map(song)
    except DecisionRequired:
        result.tempo = False
    try:
        normalized = normalize(
            song, source.kit, track=drums, bpm=None if result.tempo else NO_TEMPO_BPM
        )
    except DecisionRequired as asked:
        result.problem = f"{asked.request.kind}: needs an answer"
        return result
    except MidiFileError as error:
        result.problem = f"not read: {error}"
        return result
    score = normalized.score
    result.unmapped = len(normalized.pending)
    result.ambiguous_beats = len(score.ambiguous)
    pack = "/".join(relative.parts[:2]) if len(relative.parts) > 2 else folder
    parts = drum_parts(score)
    for first, end in windows(score):
        chosen = [
            (note, part)
            for note, part in zip(score.notes, parts, strict=True)
            if first <= score.signatures.bar_at(note.tick) < end
        ]
        beats = [beat for beat in score.beats if first <= beat.bar < end]
        ambiguous = sum(beat.ambiguous for beat in beats) / max(len(beats), 1)
        groove = _groove(chosen, result, pack, (first, end), ambiguous)
        bpm = score.tempos.bpm(min(note.tick for note, _ in chosen)) if result.tempo else 0.0
        result.grooves.append(replace(groove, detail=detail(chosen, groove, bpm)))
    if source.drift and score.notes:
        whole = _groove(list(zip(score.notes, parts, strict=True)), result, pack, (0, 0), 0.0)
        if whole.timing == "performed":
            result.take = take(score, parts, pack, whole.far)
    return result


def take(score: Score, parts: Sequence[Part], pack: str, far: float) -> Take | None:
    """A whole file's variogram for the drift fit, or None when it spans fewer than
    `DRIFT_QUARTERS`. Each onset's offset is the mean of its hits', each less its limb's mean over
    the take, and the onsets' mean at each place in the bar is taken out, since a pattern that
    repeats each bar, such as a swing, is no drift."""
    mains = [(n, p) for n, p in zip(score.notes, parts, strict=True) if n.grace_of is None]
    ticks = [note.tick for note, _ in mains]
    if not ticks or (max(ticks) - min(ticks)) / score.ppq < DRIFT_QUARTERS:
        return None
    by_limb: dict[Limb, list[float]] = {}
    for note, part in mains:
        by_limb.setdefault(part.limb, []).append(note.offset_ms)
    limb_mean = {limb: float(np.mean(values)) for limb, values in by_limb.items()}
    onsets: dict[int, list[float]] = {}
    for note, part in mains:
        onsets.setdefault(note.tick, []).append(note.offset_ms - limb_mean[part.limb])
    order = sorted(onsets)
    times = np.array(order, dtype=np.float64) / score.ppq
    values = np.array([np.mean(onsets[tick]) for tick in order], dtype=np.float64)
    signatures = score.signatures
    places = np.array([tick - signatures.bar_start(signatures.bar_at(tick)) for tick in order])
    for place in np.unique(places):
        values[places == place] -= values[places == place].mean()
    edges = np.array(LAG_EDGES, dtype=np.float64)
    bins = edges.size - 1
    sums, counts, lags = np.zeros(bins), np.zeros(bins), np.zeros(bins)
    for first in range(times.size - 1):
        last = int(np.searchsorted(times, float(times[first]) + LAG_EDGES[-1], "left"))
        lag: FloatArray = times[first + 1 : last] - times[first]
        where = np.searchsorted(edges, lag, "right") - 1
        half: FloatArray = 0.5 * (values[first + 1 : last] - values[first]) ** 2
        sums += np.bincount(where, half, bins)
        counts += np.bincount(where, None, bins)
        lags += np.bincount(where, lag, bins)
    return Take(
        pack=pack,
        far=far,
        sums=tuple(sums.tolist()),
        counts=tuple(int(count) for count in counts),
        lags=tuple(lags.tolist()),
    )


def labels(folder: Path) -> dict[str, str]:
    """Each file's label, `beat` or `fill`, by its path relative to the folder, from the folder's
    `LABELS` file, or none when it has no such file or its rows lack the columns."""
    path = folder / LABELS
    if not path.is_file():
        return {}
    with path.open(newline="") as file:
        return {
            row["midi_filename"]: row["beat_type"]
            for row in csv.DictReader(file)
            if row.get("midi_filename") and row.get("beat_type")
        }


def windows(score: Score) -> list[tuple[int, int]]:
    """The grooves of a score, as bar ranges: one for up to `WINDOW_BARS` bars, and otherwise
    the fewest equal windows of at most that many, from its first bar with notes to its last."""
    if not score.notes:
        return []
    bars = [score.signatures.bar_at(note.tick) for note in score.notes]
    first, last = min(bars), max(bars)
    count = last - first + 1
    pieces = math.ceil(count / WINDOW_BARS)
    edges = [first + round(index * count / pieces) for index in range(pieces + 1)]
    return list(pairwise(edges))


@dataclass(frozen=True, slots=True)
class GridTest:
    """How a groove's offsets from the grid sit, in ticks (ADR 0060)."""

    at_one_offset: float
    spike: float
    steps: float

    @property
    def held(self) -> bool:
        piled = self.at_one_offset > ON_GRID and self.spike > SPIKE
        return piled or self.steps < MIN_STEPS


def grid_test(offsets: Sequence[int]) -> GridTest:
    """The test of ADR 0060 on a groove's offsets from their grid points, in ticks."""
    if not offsets:
        return GridTest(at_one_offset=0.0, spike=0.0, steps=0.0)
    counts = Counter(offsets)
    mode, top = counts.most_common(1)[0]
    step = 0
    for offset in counts:
        step = math.gcd(step, offset - mode)
    if step == 0:
        return GridTest(at_one_offset=1.0, spike=math.inf, steps=0.0)
    side = (counts[mode - step] + counts[mode + step]) / 2
    return GridTest(
        at_one_offset=top / len(offsets),
        spike=top / side if side else math.inf,
        steps=float(np.std(np.array(offsets, dtype=np.float64))) / step,
    )


def _groove(
    chosen: Sequence[tuple[ScoreNote, Part]],
    result: FileResult,
    pack: str,
    bars: tuple[int, int],
    ambiguous: float,
) -> Groove:
    mains = [(note, part) for note, part in chosen if note.grace_of is None]
    offsets = np.array([note.offset_ms for note, _ in mains], dtype=np.float64)
    test = grid_test([note.source.start - note.tick for note, _ in mains])
    timing: Timing
    if len(mains) < MIN_NOTES:
        timing = "too_few"
    elif not result.tempo:
        timing = "no_tempo"
    elif test.held:
        timing = "on_grid"
    else:
        timing = "performed"
    performed = timing == "performed"
    notes = [note for note, _ in chosen]
    return Groove(
        folder=result.folder,
        pack=pack,
        file=result.path,
        bars=bars,
        notes=len(mains),
        at_one_offset=test.at_one_offset,
        spike=test.spike,
        steps=test.steps,
        timing=timing,
        far=float(np.mean(np.abs(offsets) > FAR_MS)) if len(offsets) else 0.0,
        ambiguous=ambiguous,
        spread_ms=float(np.std(offsets)) if performed else None,
        feel_ms=_feel(mains) if performed else None,
        energy=_energy(notes),
        dynamic_range=_dynamic_range(notes),
        flat=_flat(notes),
        label=result.label,
        electronic=result.electronic,
    )


def detail(chosen: Sequence[tuple[ScoreNote, Part]], groove: Groove, bpm: float) -> Detail:
    """The aggregates the style fits read from a groove's notes and their parts. Its timing
    aggregates are only for a groove with performed timing."""
    mains = [(note, part) for note, part in chosen if note.grace_of is None]
    normal = [(note, part) for note, part in mains if note.hit_type == "normal"]
    roles: dict[Role, list[int]] = {}
    metric: dict[tuple[Role, int], list[int]] = {}
    groups: dict[tuple[Role, str, int], list[int]] = {}
    for note, part in normal:
        roles.setdefault(part.role, []).append(note.source.velocity)
        if not part.beat_one:
            metric.setdefault((part.role, part.metric), []).append(note.source.velocity)
        if part.role != "rider":
            key = (part.role, note.family, note.piece)
            groups.setdefault(key, []).append(note.source.velocity)
    spreads = [float(np.std(values)) for values in groups.values() if len(values) >= FLAT_NOTES]
    riders = [(note, part) for note, part in normal if part.role == "rider"]
    alternating = [(note, part) for note, part in normal if part.rider == "alternate"]
    strong = [note.source.velocity for note, part in alternating if part.strong or part.fixed]
    weak = [note.source.velocity for note, part in alternating if not (part.strong or part.fixed)]
    soft = [note for note, _ in mains if note.hit_type == "soft"]
    soft_drums: dict[tuple[str, int], list[int]] = {}
    for note in soft:
        soft_drums.setdefault((note.family, note.piece), []).append(note.source.velocity)
    soft_spreads = [float(np.std(v)) for v in soft_drums.values() if len(v) >= FLAT_NOTES]
    fills = [(note, part) for note, part in normal if part.role == "fill"]
    fill_mean = float(np.mean([note.source.velocity for note, _ in fills])) if fills else 0.0
    fill_levels: dict[int, list[int]] = {}
    for note, part in fills:
        fill_levels.setdefault(part.metric, []).append(note.source.velocity)
    late = [note.source.velocity for note, part in fills if part.crescendo > 0.5]
    early = [note.source.velocity for note, part in fills if part.crescendo <= 0.5]
    late_into = [part.crescendo for _, part in fills if part.crescendo > 0.5]
    early_into = [part.crescendo for _, part in fills if part.crescendo <= 0.5]
    timing = _timing(mains) if groove.timing == "performed" else None
    return Detail(
        roles={role: (float(np.mean(v)), len(v)) for role, v in roles.items()},
        metric={key: (float(np.mean(v)), len(v)) for key, v in metric.items()},
        noise=float(np.mean(spreads)) if spreads else None,
        rider_gap=float(np.mean(strong) - np.mean(weak))
        if len(strong) >= 2 and len(weak) >= 2
        else None,
        kick_noise=_class_noise(
            [(note, part) for note, part in normal if part.role in ("kick", "double_kick")],
            lambda part: (part.role, part.foot, part.metric, part.beat_one),
        ),
        beat_one=_beat_one(normal),
        with_snare=_with_snare(normal),
        rider_noise=_rider_noise(riders),
        alternating_noise=_rider_noise(alternating),
        accent=_accent([note for note, _ in mains]),
        soft_sd=float(np.mean(soft_spreads)) if soft_spreads else None,
        fill_metric={
            level: float(np.mean(v)) - fill_mean
            for level, v in fill_levels.items()
            if level < METRIC_LEVELS
        },
        fill_rise=float(np.mean(late) - np.mean(early)) if late and early else None,
        fill_into=float(np.mean(late_into) - np.mean(early_into)) if late and early else None,
        shared_var=timing[0] if timing else None,
        jitter_var=timing[1] if timing else None,
        limbs=timing[2] if timing else {},
        bpm=bpm,
    )


def _rider_noise(riders: Sequence[tuple[ScoreNote, Part]]) -> float | None:
    """The spread of rider hits' velocities about their class's mean, the engine's rider noise
    (ADR 0076). A hit's class is its shape, whether it is strong, its lifts and its metric level
    (`render/parts.py`), so what the alternation, the lifts and the metric level add is taken
    out."""
    return _class_noise(
        riders,
        lambda part: (
            part.rider,
            part.strong or part.fixed,
            part.with_snare,
            part.beat_one,
            part.metric,
        ),
    )


def _class_noise(
    notes: Sequence[tuple[ScoreNote, Part]], key: Callable[[Part], object]
) -> float | None:
    """The spread of the notes' velocities about the mean of their class on their drum, the class
    being what `key` gives their part. The spread is pooled over a drum's classes, with a degree
    of freedom taken for each class's mean, on a drum with `FLAT_NOTES` hits or more, and averaged
    over those drums."""
    drums: dict[tuple[str, int], dict[object, list[int]]] = {}
    for note, part in notes:
        classes = drums.setdefault((note.family, note.piece), {})
        classes.setdefault(key(part), []).append(note.source.velocity)
    spreads: list[float] = []
    for classes in drums.values():
        count = sum(len(values) for values in classes.values())
        freedom = count - len(classes)
        if count < FLAT_NOTES or freedom < 1:
            continue
        squares = sum(
            float(np.sum((np.array(values, dtype=np.float64) - np.mean(values)) ** 2))
            for values in classes.values()
        )
        spreads.append(math.sqrt(squares / freedom))
    return float(np.mean(spreads)) if spreads else None


def _beat_one(normal: Sequence[tuple[ScoreNote, Part]]) -> dict[Body, float]:
    """Each limb's lift on the bar's first beat: the mean, over its classes with hits on that beat
    and on other quarter notes, of how much louder the first are. A class is a drum, role, foot and
    rider shape, label and grid point's company, so the lift is all that differs. Fills are left
    out, since their accents are their own (ADR 0150)."""
    classes: dict[tuple[Body, tuple[object, ...]], tuple[list[int], list[int]]] = {}
    for note, part in normal:
        if part.role == "fill" or part.metric != 0:
            continue
        key = (note.family, note.piece, part.role, part.foot, part.rider, part.strong)
        key += (part.fixed, part.with_snare)
        lifted = classes.setdefault((part.body, key), ([], []))
        lifted[0 if part.beat_one else 1].append(note.source.velocity)
    lifts: dict[Body, list[float]] = {}
    for (body, _), (first, others) in classes.items():
        if first and others:
            lifts.setdefault(body, []).append(float(np.mean(first) - np.mean(others)))
    return {body: float(np.mean(values)) for body, values in lifts.items()}


def _with_snare(normal: Sequence[tuple[ScoreNote, Part]]) -> float | None:
    """How much louder a cymbal hit, rider or accent, is with a snare hit not typed soft than
    without one: the mean over the classes with both of the difference of their means. A class is
    a drum, role, metric level and rider shape and label, off the bar's first beat."""
    classes: dict[tuple[object, ...], tuple[list[int], list[int]]] = {}
    for note, part in normal:
        if part.role not in ("rider", "accent_cymbal") or part.beat_one:
            continue
        key = (note.family, note.piece, part.role, part.metric, part.rider, part.strong)
        classes.setdefault(key, ([], []))[0 if part.with_snare else 1].append(note.source.velocity)
    gaps = [float(np.mean(w) - np.mean(o)) for w, o in classes.values() if w and o]
    return float(np.mean(gaps)) if gaps else None


def _accent(notes: Sequence[ScoreNote]) -> float | None:
    """How much louder accent-typed notes are than normal ones, on average over the drums that
    have both, as `render/measure.py` measures a render."""
    gaps: list[float] = []
    for drum in {(note.family, note.piece) for note in notes}:
        mine = [note for note in notes if (note.family, note.piece) == drum]
        accents = [note.source.velocity for note in mine if note.hit_type == "accent"]
        normals = [note.source.velocity for note in mine if note.hit_type == "normal"]
        if accents and normals:
            gaps.append(float(np.mean(accents) - np.mean(normals)))
    return float(np.mean(gaps)) if gaps else None


def _timing(
    mains: Sequence[tuple[ScoreNote, Part]],
) -> tuple[float, float, dict[Limb, float]] | None:
    """A groove's offsets taken apart as the engine draws them: each limb's mean less the
    `other` limb's, the variance of what an onset's hits share, and of each hit's own part."""
    by_limb: dict[Limb, list[float]] = {}
    for note, part in mains:
        by_limb.setdefault(part.limb, []).append(note.offset_ms)
    if "other" not in by_limb:
        return None
    base = float(np.mean(by_limb["other"]))
    limb_mean = {limb: float(np.mean(values)) for limb, values in by_limb.items()}
    onsets: dict[int, list[float]] = {}
    for note, part in mains:
        onsets.setdefault(note.tick, []).append(note.offset_ms - limb_mean[part.limb])
    within = [
        (value - float(np.mean(values))) ** 2
        for values in onsets.values()
        if len(values) > 1
        for value in values
    ]
    freedom = sum(len(values) - 1 for values in onsets.values() if len(values) > 1)
    if freedom < 2:
        return None
    jitter = sum(within) / freedom
    means = [float(np.mean(values)) for values in onsets.values()]
    shared = float(np.var(means)) - jitter * float(np.mean([1 / len(v) for v in onsets.values()]))
    limbs: dict[Limb, float] = {
        limb: limb_mean[limb] - base for limb in ("snare", "rider") if limb in limb_mean
    }
    return max(shared, 0.0), jitter, limbs


def _feel(mains: Sequence[tuple[ScoreNote, Part]]) -> float | None:
    """The mean offset of the snare and the riders less that of the kicks: how far behind the
    feet they play, which a whole performance shifted against its grid doesn't change."""
    upper = [note.offset_ms for note, part in mains if part.limb in ("snare", "rider")]
    kicks = [note.offset_ms for note, part in mains if part.role in ("kick", "double_kick")]
    if not upper or not kicks:
        return None
    return float(np.mean(upper) - np.mean(kicks))


def _energy(notes: Sequence[ScoreNote]) -> float | None:
    velocities = [note.source.velocity for note in notes if note.hit_type == "normal"]
    return float(np.mean(velocities)) if velocities else None


def _by_drum(notes: Sequence[ScoreNote]) -> list[list[int]]:
    drums: dict[tuple[str, int], list[int]] = {}
    for note in notes:
        if note.hit_type == "normal":
            drums.setdefault((note.family, note.piece), []).append(note.source.velocity)
    return list(drums.values())


def _dynamic_range(notes: Sequence[ScoreNote]) -> float | None:
    spreads = [float(np.std(velocities)) for velocities in _by_drum(notes) if len(velocities) > 1]
    return float(np.mean(spreads)) if spreads else None


def _flat(notes: Sequence[ScoreNote]) -> bool | None:
    drums = [velocities for velocities in _by_drum(notes) if len(velocities) >= FLAT_NOTES]
    if not drums:
        return None
    return all(len(set(velocities)) <= 2 for velocities in drums)


def measure(
    root: Path, names: Iterable[str], source_of: Callable[[PurePosixPath], Source | None]
) -> list[FileResult]:
    """Every file of the named folders, each read as `source_of` says for its path, or left out
    when it gives nothing."""
    results: list[FileResult] = []
    for name in names:
        index = labels(root / name)
        for path in midi_files(root / name):
            relative = PurePosixPath(path.relative_to(root).as_posix())
            source = source_of(relative)
            if source is not None:
                label = index.get(path.relative_to(root / name).as_posix())
                results.append(measure_file(path, relative, source, label))
    return results


def timed(grooves: Iterable[Groove], misfit: float | None = MISFIT) -> list[Groove]:
    """The grooves the timing fits draw on: those with performed timing that the grid fits."""
    return [g for g in grooves if g.timing == "performed" and not g.misfit(misfit)]


def velocity_grooves(grooves: Iterable[Groove]) -> list[Groove]:
    """The grooves the shared velocity fit draws on: every one whose velocities aren't flat,
    whatever its timing (ADR 0065)."""
    return [groove for groove in grooves if groove.flat is False]


@dataclass(frozen=True, slots=True)
class Band:
    name: str
    low: float | None
    high: float | None
    """The band holds spreads from `low` up to, but not including, `high`."""

    def holds(self, spread: float) -> bool:
        above = self.low is None or spread >= self.low
        return above and (self.high is None or spread < self.high)


def bands(cuts: Sequence[float]) -> list[Band]:
    """The three bands two cuts make."""
    low, high = cuts
    return [Band("tight", None, low), Band("medium", low, high), Band("loose", high, None)]


def thirds(grooves: Sequence[Groove]) -> tuple[float, float]:
    spreads = np.array([_spread(groove) for groove in grooves], dtype=np.float64)
    low, high = np.percentile(spreads, [100 / 3, 200 / 3]).tolist()
    return low, high


def balanced_thirds(
    grooves: Sequence[Groove], source: Callable[[Groove], str]
) -> tuple[float, float]:
    """The thirds with each source, such as a pack, counted the same, however many grooves it
    has."""
    by_source = Counter(source(groove) for groove in grooves)
    spreads = np.array([_spread(groove) for groove in grooves], dtype=np.float64)
    weights = np.array([1 / by_source[source(groove)] for groove in grooves], dtype=np.float64)
    order = np.argsort(spreads)
    cumulative = np.cumsum(weights[order]) / weights.sum()
    picks = [float(spreads[order][np.searchsorted(cumulative, share)]) for share in (1 / 3, 2 / 3)]
    return picks[0], picks[1]


def _pack(groove: Groove) -> str:
    return groove.pack


def _spread(groove: Groove) -> float:
    assert groove.spread_ms is not None
    return groove.spread_ms


def alternatives(
    grooves: Sequence[Groove], extra: Sequence[tuple[float, float]] = ()
) -> list[tuple[str, tuple[float, float]]]:
    """The cuts to show: the thirds, whole milliseconds near them, the thirds that count each
    pack the same, and any given."""
    given = [(f"given {a:g} and {b:g} ms", (a, b)) for a, b in extra]
    if len(grooves) < 3:
        return given
    low, high = thirds(grooves)
    whole = max(round(low), 1)
    return [
        ("equal thirds", (low, high)),
        ("whole milliseconds near the thirds", (float(whole), float(max(round(high), whole + 1)))),
        ("thirds counting each pack the same", balanced_thirds(grooves, _pack)),
        *given,
    ]


def report(
    results: Sequence[FileResult],
    cuts: Sequence[tuple[float, float]] = (),
    misfit: float | None = MISFIT,
    *,
    velocities: bool = True,
) -> str:
    """What `measure` prints for some files: counts, the timing spread, the shared velocity fit
    unless `velocities` is off, the bands, and each pack."""
    grooves = [groove for result in results for groove in result.grooves]
    performed = [groove for groove in grooves if groove.timing == "performed"]
    fitted = timed(grooves, misfit)
    lines = _counts(results, grooves) + _takes(results, misfit)
    if misfit is not None:
        lines += _misfits(performed, misfit)
    lines += _spreads(fitted)
    if velocities:
        lines += _velocities(grooves)
    title = "" if misfit is None else ", the grooves the grid doesn't fit left out"
    for name, pair in alternatives(fitted, cuts):
        lines += _bands(f"{name}{title}", pair, fitted)
    if misfit is not None:
        lines.append("beside, with the grooves the grid doesn't fit kept in:")
        for name, pair in alternatives(performed, cuts):
            lines += _bands(name, pair, performed)
    lines += _packs(grooves, misfit)
    return "\n".join(lines)


def _counts(results: Sequence[FileResult], grooves: Sequence[Groove]) -> list[str]:
    problems = Counter(result.problem for result in results if result.problem)
    measured = [result for result in results if result.problem is None]
    lines = [
        f"files: {len(results)}, {len(measured)} measured"
        + (
            ", not: " + "; ".join(f"{why} ({n})" for why, n in sorted(problems.items()))
            if problems
            else ""
        ),
        f"  without a tempo: {sum(not result.tempo for result in measured)}; with unmapped notes:"
        f" {sum(result.unmapped > 0 for result in measured)} files, "
        f"{sum(result.unmapped for result in measured)} notes left out; notes on pitches the "
        f"assignments leave out: {sum(result.left_out for result in measured)}; with ambiguous "
        f"beats: {sum(result.ambiguous_beats > 0 for result in measured)} files",
    ]
    kinds = Counter(groove.timing for groove in grooves)
    held = [groove for groove in grooves if groove.timing == "on_grid"]
    piled = sum(groove.at_one_offset > ON_GRID and groove.spike > SPIKE for groove in held)
    lines.append(
        f"grooves: {len(grooves)} (windows of up to {WINDOW_BARS} bars); performed timing "
        f"{kinds['performed']}, held to the grid {kinds['on_grid']} ({piled} piled at one "
        f"offset, {len(held) - piled} only spread under {MIN_STEPS:g} steps), no tempo "
        f"{kinds['no_tempo']}, fewer than {MIN_NOTES} notes {kinds['too_few']}"
    )
    tested = [groove for groove in grooves if groove.timing in ("performed", "on_grid")]
    if tested:
        shares = np.array([groove.at_one_offset for groove in tested], dtype=np.float64)
        counts, _ = np.histogram(shares, bins=10, range=(0.0, 1.0))
        lines.append(
            "  share of notes at one offset from the grid, grooves with a tempo, by tenths: "
            + " ".join(str(int(count)) for count in counts)
        )
    return lines


def _takes(results: Sequence[FileResult], misfit: float | None) -> list[str]:
    labelled = Counter(result.label for result in results if result.label is not None)
    takes = [result.take for result in results if result.take is not None]
    fitting = [take for take in takes if not take.misfit(misfit)]
    return [
        "labelled files: "
        + (", ".join(f"{label} {n}" for label, n in sorted(labelled.items())) or "none")
        + f"; takes for the drift (performed, {DRIFT_QUARTERS:g} quarters or more): {len(takes)}"
        f" from {len({take.pack for take in takes})} packs, {len(fitting)} the grid fits from "
        f"{len({take.pack for take in fitting})} packs"
    ]


def _misfits(performed: Sequence[Groove], misfit: float) -> list[str]:
    left = [groove for groove in performed if groove.misfit(misfit)]
    packs = Counter(groove.pack for groove in left)
    return [
        f"the grid doesn't fit {len(left)} of {len(performed)} performed grooves (more than "
        f"{misfit:g} of their notes over {FAR_MS:g} ms from their grid point), from {len(packs)} "
        "packs"
        + (
            ": " + ", ".join(f"{pack} {count}" for pack, count in packs.most_common())
            if packs
            else ""
        )
    ]


def _spreads(grooves: Sequence[Groove]) -> list[str]:
    if not grooves:
        return ["timing spread: no groove for the timing fits"]
    spreads = np.array([_spread(groove) for groove in grooves], dtype=np.float64)
    values = np.percentile(spreads, PERCENTILES).tolist()
    lines = [
        f"timing spread, ms, of the {len(grooves)} grooves for the timing fits "
        "(Appendix A's tight style: 3 to 4 ms; ADR 0051: 3.1 ms over 16 bars at the defaults):",
        "  " + "  ".join(f"p{p} {value:.2f}" for p, value in zip(PERCENTILES, values, strict=True)),
    ]
    counts, _ = np.histogram(
        np.minimum(spreads, HISTOGRAM_MS), bins=HISTOGRAM_MS + 1, range=(0, HISTOGRAM_MS + 1)
    )
    top = max(int(counts.max()), 1)
    for start, count in enumerate(counts.tolist()):
        label = f"{start:>2}-{start + 1:<2}" if start < HISTOGRAM_MS else f"{HISTOGRAM_MS}+   "
        lines.append(f"  {label} {count:>6} {'#' * round(40 * count / top)}")
    feel = [groove.feel_ms for groove in grooves if groove.feel_ms is not None]
    if feel:
        q1, median, q3 = np.percentile(feel, [25, 50, 75]).tolist()
        lines.append(
            f"  feel, snare and riders less kicks, ms: median {median:.2f}, "
            f"quartiles {q1:.2f} to {q3:.2f}"
        )
    return lines


def _velocities(grooves: Sequence[Groove]) -> list[str]:
    lines: list[str] = []
    for kind, label in (("performed", "performed timing"), ("on_grid", "timing held to the grid")):
        chosen = [groove for groove in grooves if groove.timing == kind]
        energy = [groove.energy for groove in chosen if groove.energy is not None]
        spread = [groove.dynamic_range for groove in chosen if groove.dynamic_range is not None]
        if energy and spread:
            lines.append(
                f"velocities, grooves with {label}: energy median {np.median(energy):.1f}, "
                f"dynamic range median {np.median(spread):.1f}, flat "
                f"{sum(groove.flat is True for groove in chosen)} of {len(chosen)}"
            )
    shared = velocity_grooves(grooves)
    by_timing = Counter(groove.timing for groove in shared)
    lines.append(
        f"shared velocity fit: {len(shared)} grooves, from {len({g.folder for g in shared})} "
        f"folders and {len({g.pack for g in shared})} packs ("
        + ", ".join(f"{kind} {count}" for kind, count in sorted(by_timing.items()))
        + f"); left out: {sum(g.flat is True for g in grooves)} flat (every drum with "
        f"{FLAT_NOTES} or more normal notes at 2 velocities or fewer), "
        f"{sum(g.flat is None for g in grooves)} with no drum that has {FLAT_NOTES} normal notes"
    )
    return lines


def _bands(title: str, cuts: tuple[float, float], grooves: Sequence[Groove]) -> list[str]:
    lines = [f"cuts, {title}: {cuts[0]:.2f} and {cuts[1]:.2f} ms"]
    for band in bands(cuts):
        mine = [groove for groove in grooves if band.holds(_spread(groove))]
        folders_in = {groove.folder for groove in mine}
        packs = Counter(groove.pack for groove in mine)
        if not mine:
            lines.append(f"  {band.name:<6}      0 grooves")
            continue
        pack, count = packs.most_common(1)[0]
        median = float(np.median([_spread(groove) for groove in mine]))
        flag = ""
        if count >= NEAR_ONE_PACK * len(mine):
            flag = f"  <- {'one pack alone' if count == len(mine) else 'nearly one pack'}: {pack}"
        lines.append(
            f"  {band.name:<6} {len(mine):>6} grooves, {len(folders_in)} folders, {len(packs)} "
            f"packs, largest pack {100 * count / len(mine):.0f}%, median spread {median:.2f} ms"
            + flag
        )
    return lines


def _packs(grooves: Sequence[Groove], misfit: float | None) -> list[str]:
    lines = [
        "packs: grooves, performed, held, no tempo, too few"
        + (", misfit" if misfit is not None else "")
        + "; timing spread p25, median, p75 of the timing fits' grooves"
    ]
    for pack in sorted({groove.pack for groove in grooves}):
        mine = [groove for groove in grooves if groove.pack == pack]
        kinds = Counter(groove.timing for groove in mine)
        spreads = [_spread(groove) for groove in timed(mine, misfit)]
        quartiles = (
            " ".join(f"{value:.2f}" for value in np.percentile(spreads, [25, 50, 75]).tolist())
            if spreads
            else "-"
        )
        misfits = sum(groove.timing == "performed" and groove.misfit(misfit) for groove in mine)
        lines.append(
            f"  {pack}: {len(mine)}, {kinds['performed']}, {kinds['on_grid']}, "
            f"{kinds['no_tempo']}, {kinds['too_few']}"
            + (f", {misfits}" if misfit is not None else "")
            + f"; {quartiles}"
        )
    return lines


def _fit(results: Sequence[FileResult], *, check: bool) -> int:
    """Fit the styles, print the fit, and write the files or compare with them."""
    from fit_styles import Json, changes, contradictions, fit, style_toml, table

    found = fit(results)
    chosen = velocity_grooves([groove for result in results for groove in result.grooves])
    print(
        f"shared velocity fit: {found.velocity_grooves} grooves, {found.velocity_folders} "
        f"folders, {found.velocity_packs} packs"
    )
    for name, (grooves, folders_in, packs) in found.timing.items():
        tempo = ", ".join(str(count) for count in found.tempo[name])
        print(
            f"{name} timing: {grooves} grooves, {folders_in} folders, {packs} packs; by tempo band"
            f" {tempo} (0: the style's pooled timing)"
        )
    for fallback in found.fallbacks:
        print(f"fallback: {fallback}")
    for hold in found.held:
        print(f"held: {hold}")
    print(table(found))
    style = found.styles["tight"]
    kicks = sum(not g.electronic and g.detail.kick_noise is not None for g in chosen)
    print(
        f"kick_noise_sd {style.kick_noise_sd}, the kick's own, fitted over {kicks} grooves of the "
        f"folders not played on an electronic kit (ADR 0152), beside the shared noise_sd "
        f"{style.noise_sd}; the folders played on one give {found.kick_noise_beside.value} over "
        f"{found.kick_noise_beside.grooves} grooves"
    )
    for body in BODIES:
        beside = found.beat_one_beside[body]
        lifted = sum(g.electronic and body in g.detail.beat_one for g in chosen)
        print(
            f"beat_one.{body} {style.beat_one[body]}, fitted over {lifted} grooves of the folders "
            f"played on an electronic kit (ADR 0155); the other folders give {beside.value} over "
            f"{beside.grooves} grooves"
        )
    print(
        f"with_snare kept at the placeholder's {PLACEHOLDER.with_snare} (ADR 0154); the folders "
        f"not played on an electronic kit give {found.with_snare.value} over "
        f"{found.with_snare.grooves} grooves"
    )
    print(
        f"rider_noise_sd kept at the placeholder's {PLACEHOLDER.rider_noise_sd} (ADR 0076); the "
        f"grooves give {found.rider_noise.value} over {found.rider_noise.grooves} grooves, and "
        f"{found.alternating_noise.value} on the alternating hits alone over "
        f"{found.alternating_noise.grooves}"
    )
    for label, drift in (
        ("", found.drift),
        (", the takes the grid doesn't fit kept in", found.drift_beside),
    ):
        print(
            f"drift{label}: {drift.takes} takes from {drift.packs} packs; spread "
            + (
                f"{drift.value:.2f} ms over {PLACEHOLDER.drift_quarters} quarters, beside "
                f"Appendix A's {PLACEHOLDER.drift_sd}, and the onsets' own {drift.onset_sd:.2f} ms"
                if drift.value is not None
                else "not fitted"
            )
        )
        for lag, measured, modelled in drift.rows:
            print(
                f"  lag {lag:8.2f} quarters: variogram {measured:8.2f} ms², fitted {modelled:8.2f}"
            )
    grooves, packs, rising = found.fills
    print(
        f"fills: {grooves} labelled fill grooves from {packs} packs, {rising} with a crescendo; "
        f"fill_crescendo {found.styles['tight'].fill_crescendo}, beside Appendix A's "
        f"{PLACEHOLDER.fill_crescendo}"
    )
    for problem in contradictions(found):
        print(f"contradicts: {problem}")
    directory = data_dir() / "styles"
    today: dict[StyleName, Json] = {}
    for name in found.styles:
        if (path := directory / f"{name}.toml").is_file():
            with path.open("rb") as file:
                today[name] = cast(Json, tomllib.load(file))
    if today:
        text, differ = changes(found, today)
        print(f"today's styles beside the fit, {differ} values differing:")
        print(text)
    drift = 0
    for name, style in found.styles.items():
        path = directory / f"{name}.toml"
        text = style_toml(style)
        if check:
            if not path.is_file() or path.read_text() != text:
                drift += 1
                print(f"{path} differs from the fit")
        else:
            directory.mkdir(exist_ok=True)
            path.write_text(text)
            print(f"wrote {path.relative_to(data_dir().parent)}")
    return 1 if drift else 0


def _cuts(text: str) -> tuple[float, float]:
    try:
        low, high = (float(part) for part in text.split(","))
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"{text!r} is not two cuts in ms, as 4,7") from error
    if not 0 < low < high:
        raise argparse.ArgumentTypeError(f"{text!r}: the cuts must rise from above 0")
    return low, high


def _share(text: str) -> float:
    try:
        share = float(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"{text!r} is not a share from 0 to 1") from error
    if not 0 <= share <= 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a share from 0 to 1")
    return share


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Calibration from the performed MIDI.")
    commands = parser.add_subparsers(dest="command", required=True)
    measuring = commands.add_parser(
        "measure", help="measure every groove, and print the timing spread and proposed bands"
    )
    measuring.add_argument("--root", type=Path, default=MIDI, help="the folder of folders")
    measuring.add_argument(
        "--assignments", type=Path, default=ASSIGNMENTS, help="which kit reads which folder"
    )
    measuring.add_argument(
        "--cuts",
        type=_cuts,
        action="append",
        default=[],
        metavar="LOW,HIGH",
        help="also show the bands these cuts in ms make; may be given more than once",
    )
    measuring.add_argument(
        "--misfit",
        type=_share,
        default=MISFIT,
        metavar="SHARE",
        help=f"leave out of the timing fits a groove with more than this share of its notes over "
        f"{FAR_MS:g} ms from their grid point (default {MISFIT:g}), and show the bands without "
        "and with them",
    )
    measuring.add_argument(
        "--excluded",
        action="store_true",
        help="also measure the timing of the folders left out, apart, without their names",
    )
    fitting = commands.add_parser("fit", help="fit the three styles and write data/styles/")
    fitting.add_argument("--root", type=Path, default=MIDI, help="the folder of folders")
    fitting.add_argument(
        "--assignments", type=Path, default=ASSIGNMENTS, help="which kit reads which folder"
    )
    fitting.add_argument(
        "--check", action="store_true", help="compare with data/styles/ and write nothing"
    )
    args = parser.parse_args(argv)
    try:
        assignments = Assignments.read(args.assignments)
    except AssignmentError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE
    started = time.perf_counter()
    names = [folder.name for folder in folders(args.root)]

    def assigned(relative: PurePosixPath) -> Source | None:
        found = assignments.find(relative)
        if found is None or found.kit is None:
            return None
        return Source(found.kit, found.leave_out, found.drift, found.electronic)

    results = measure(args.root, names, assigned)
    if args.command == "fit":
        code = _fit(results, check=args.check)
        print(f"fitted in {time.perf_counter() - started:.1f} s", file=sys.stderr)
        return code
    print("== every assigned folder")
    print(report(results, args.cuts, args.misfit))
    for name in names:
        mine = [result for result in results if result.folder == name]
        if mine:
            print(f"\n== {name}")
            print(report(mine, args.cuts, args.misfit))
    if args.excluded:
        neutral = Source(every_pitch_kit())

        def left_out(relative: PurePosixPath) -> Source | None:
            found = assignments.find(relative)
            return neutral if found is not None and found.kit is None else None

        apart = measure(args.root, names, left_out)
        print("\n== the folders left out, timing only, every pitch a drum of its own")
        print(report(apart, args.cuts, args.misfit, velocities=False))
        for name in names:
            mine = [result for result in apart if result.folder == name]
            if mine:
                print(f"\n== {name}, left out")
                print(report(mine, args.cuts, args.misfit, velocities=False))
    print(f"measured in {time.perf_counter() - started:.1f} s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
