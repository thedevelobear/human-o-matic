"""Drums: each note's role, found from canonical families and the score alone (ADR 0047).

Roles never look at a pitch or a library, only at families, names, ticks and hit types, so every
library is read the same way (ADR 0008). Lengths are in quarter notes, which is what the plan's
Appendix A calls beats. Graces take their main note's part. In turn:
- **Fills** are runs of snare and tom hits at most `FILL_GAP` apart, of at least `FILL_NOTES`,
  with a tom or a gap of at most `FILL_TIGHT_GAP`, whose last hit is less than `FILL_BARS` bars
  after its first: a run that fills two bars is a fill, and a snare roll or tom groove that goes
  on into a third is not. Each note has its metric level, a hand by turns, and
  how far it is into the crescendo over the fill's last `CRESCENDO_QUARTERS` at most.
- **Double kick** is a run of at least `DOUBLE_KICK_NOTES` kick hits at most `DOUBLE_KICK_GAP`
  apart. Feet alternate from the right, unless a name says `left` or `right`.
- **Snare backbeats** are snare hits not typed soft and in no fill, on the start of a beat of
  the time signature other than the bar's first. Other snare hits are `snare`.
- **Accent cymbals** are crash, china, splash and stack hits that are alone, or first of a run
  and on the start of a beat. A run is hits on one cymbal at most `RUN_GAP` apart.
- **Riders** are hat hits other than the pedal, ride hits, and the other crash-family hits. A run
  of a rider's hits at most `RUN_GAP` apart is played by arms (ADR 0153). Its grid is the
  quarter, 8th or half note its middle gap reaches, from the bar: one arm plays it, and its hits on
  that grid alternate strong and weak, strong on the beat. On a quarter-note grid the strong hits
  are those whose quarter note has the parity on which more of the run's hits land with a snare
  hit, even on a tie. A straight run whose middle gap is under an 8th is played by two arms on a
  16th grid, each alternating on its own: the 8th notes strong on the beat, and the 16ths between
  them strong on the first. A triplet run, whose middle gap is under a quarter note and most of
  whose hits off a quarter note are on a third or sixth of one that no straight 8th or 16th is
  on, whatever grid other drums give its beats, is one arm on the quarter-note grid in 8th
  triplets and shuffles, and two arms in 16th triplets, whose middle gap is under an 8th triplet:
  hand by hand on the 16th-triplet grid, each arm alternating its own hits, its strong ones on
  the parity the snare's vote gives it. A run is split where its bars' own hits change between
  straight and triplet places, and each part is read as a run of its own. A hit off its grid is
  weak, and a rider hit alone is at its center.
- A rider hit on a grid point with a snare hit not typed soft, or with a hit on another cymbal, is
  strong and never swapped (ADR 0153), and a cymbal hit, rider or accent, with a snare hit not
  typed soft is lifted (ADR 0154).
- Everything else, toms outside fills, the hat pedal, percussion and sample layers, is `other`.

Each note's body is the limb that plays it, for its dynamics (ADR 0152): the right foot plays the
kick and a double kick's right foot, the left foot the hat pedal and a double kick's left foot, a
riding hand the riders, and the hands the rest. A note on the bar's first beat is marked, for its
body's lift there (ADR 0155).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from human_o_matic.controls import Controls
from human_o_matic.normalize.score import Score, ScoreNote
from human_o_matic.render.compiler import Params, compile_section
from human_o_matic.render.creative import Proposal, SectionView
from human_o_matic.render.parts import Body, Limb, Part, RiderShape, Role, play_key
from human_o_matic.render.style import Style

FILL_FAMILIES = frozenset({"snare", "tom"})
FILL_GAP = 0.5
FILL_TIGHT_GAP = 0.26
FILL_NOTES = 3
FILL_BARS = 2
CRESCENDO_QUARTERS = 4.0
DOUBLE_KICK_GAP = 0.25
DOUBLE_KICK_NOTES = 4
CRASH_FAMILIES = frozenset({"crash", "china", "splash", "stack"})
RIDER_FAMILIES = frozenset({"hat", "ride"})
RUN_GAP = 2.0
"""The longest gap within a run of one cymbal's hits: a half note."""
GRIDS = ((2, 1), (1, 1), (1, 2))
"""A rider run's one-arm grids, a half note, a quarter and an 8th, each as quarter notes over a
divisor, from the slowest. A run whose middle gap is under an 8th is played by two arms on
`TWO_ARMS`."""
TWO_ARMS = (1, 4)
"""The grid of a straight run played by two arms: a 16th."""
QUARTERS = (1, 1)
"""The grid of a run in 8th triplets or a shuffle, played by one arm: its hits between beats are
weak."""
TRIPLET_ARMS = (1, 6)
"""The grid of a run in 16th triplets, played by two arms: a 16th triplet."""

type Drum = tuple[str, int]


class Drums:
    """The drums: a role for each note."""

    def parts(self, score: Score) -> tuple[Part, ...]:
        return drum_parts(score)

    def compile(self, controls: Controls, style: Style, bpm: float) -> Params:
        return compile_section(controls, style, bpm)

    def additions(self, view: SectionView, rng: np.random.Generator) -> Proposal:
        # The additions read the roles this module gives, so they import it, and it them here.
        from human_o_matic.instruments.additions import propose

        return propose(view, rng)


DRUMS = Drums()


def drum_parts(score: Score) -> tuple[Part, ...]:
    """The part of each of the score's notes, in the order of `Score.notes`. Notes are taken in
    `play_key` order, so a tie on one tick never depends on how the notes were played."""
    notes = score.notes
    mains = sorted(
        (position for position, note in enumerate(notes) if note.grace_of is None),
        key=lambda position: (play_key(notes[position]), position),
    )
    fills = _fills(score, mains)
    feet = _double_kick(score, mains)
    accents = _accent_cymbals(score, mains)
    riders = _riders(score, mains, accents)
    snared = {
        notes[position].tick
        for position in mains
        if notes[position].family == "snare" and notes[position].hit_type != "soft"
    }
    """The grid points of the snare hits not typed soft, which lift a cymbal with them."""
    cymbals: dict[int, set[Drum]] = {}
    for position in mains:
        note = notes[position]
        if _cymbal(note) and note.hit_type != "soft":
            cymbals.setdefault(note.tick, set()).add((note.family, note.piece))
    parts: dict[int, Part] = {}
    """Each main note's part, by its source index."""
    for position in mains:
        note = notes[position]
        role: Role
        if position in fills:
            role = "fill"
        elif note.family == "kick":
            role = "double_kick" if position in feet else "kick"
        elif note.family == "snare":
            role = "backbeat" if _backbeat(score, note) else "snare"
        elif position in accents:
            role = "accent_cymbal"
        elif position in riders:
            role = "rider"
        else:
            role = "other"
        limb: Limb = "snare" if note.family == "snare" else "rider" if role == "rider" else "other"
        metric, hand, crescendo = fills.get(position, (metric_level(score, note.tick), 0, 0.0))
        shape = riders.get(position, Shape())
        foot = feet.get(position, 0)
        body: Body = "hand"
        if note.family == "kick":
            body = "left_foot" if foot < 0 else "right_foot"
        elif note.family == "hat" and is_pedal(note):
            body = "left_foot"
        elif role == "rider":
            body = "rider"
        with_snare = role in ("rider", "accent_cymbal") and note.tick in snared
        crowded = len(cymbals.get(note.tick, set()) - {(note.family, note.piece)}) > 0
        parts[note.source_index] = Part(
            role=role,
            limb=limb,
            body=body,
            rider=shape.shape,
            strong=shape.strong,
            arm=shape.arm,
            fixed=role == "rider" and (with_snare or crowded),
            with_snare=with_snare,
            beat_one=_bar_offset(score, note.tick) == 0,
            foot=foot,
            metric=metric,
            hand=hand,
            crescendo=crescendo,
        )
    return tuple(
        parts[note.source_index if note.grace_of is None else note.grace_of] for note in notes
    )


def _runs(score: Score, positions: Sequence[int], gap: float) -> list[list[int]]:
    """The positions split into runs wherever two in a row are more than `gap` quarters apart."""
    limit = gap * score.ppq
    runs: list[list[int]] = []
    for position in positions:
        if runs and score.notes[position].tick - score.notes[runs[-1][-1]].tick <= limit:
            runs[-1].append(position)
        else:
            runs.append([position])
    return runs


def _by_drum(score: Score, positions: Sequence[int]) -> dict[Drum, list[int]]:
    drums: dict[Drum, list[int]] = {}
    for position in positions:
        note = score.notes[position]
        drums.setdefault((note.family, note.piece), []).append(position)
    return drums


def _bar_offset(score: Score, tick: int) -> int:
    """How far the tick is into its bar."""
    return tick - score.signatures.bar_start(score.signatures.bar_at(tick))


def _triplet(score: Score, ticks: Sequence[int]) -> bool | None:
    """Whether most of the hits off a quarter note are on a third or sixth of one that no straight
    8th or 16th is on, read from these hits alone, or None if none is off one (ADR 0153)."""
    ppq = score.ppq
    off = [offset for tick in ticks if (offset := _bar_offset(score, tick) % ppq)]
    if not off:
        return None
    return sum(offset * 6 % ppq == 0 and offset * 4 % ppq != 0 for offset in off) * 2 > len(off)


def _feels(score: Score, runs: Sequence[list[int]]) -> list[list[int]]:
    """Each run split where its bars' own hits change between straight and triplet places, a bar
    with no hit off a quarter note going with the bar before it (ADR 0153)."""
    parts: list[list[int]] = []
    for run in runs:
        bars: dict[int, list[int]] = {}
        for position in run:
            bar = score.signatures.bar_at(score.notes[position].tick)
            bars.setdefault(bar, []).append(position)
        feel: bool | None = None
        parts.append([])
        for positions in bars.values():
            found = _triplet(score, [score.notes[position].tick for position in positions])
            if found is not None and feel is not None and found != feel:
                parts.append([])
            feel = feel if found is None else found
            parts[-1].extend(positions)
    return parts


def metric_level(score: Score, tick: int) -> int:
    """0 on a quarter note, 1 on an 8th, 2 on a 16th, and 3 elsewhere, counted from the bar."""
    offset = _bar_offset(score, tick)
    for level, per_quarter in enumerate((1, 2, 4)):
        if offset * per_quarter % score.ppq == 0:
            return level
    return 3


def _on_beat(score: Score, note: ScoreNote) -> bool:
    """Whether the note starts a beat of the time signature."""
    return note.tick == score.beats[note.beat].start


def _backbeat(score: Score, note: ScoreNote) -> bool:
    return note.hit_type != "soft" and _on_beat(score, note) and score.beats[note.beat].beat != 0


def _fills(score: Score, mains: Sequence[int]) -> dict[int, tuple[int, int, float]]:
    """Each fill note's metric level, hand and place in the crescendo, by position."""
    notes = score.notes
    candidates = [position for position in mains if notes[position].family in FILL_FAMILIES]
    found: dict[int, tuple[int, int, float]] = {}
    for run in _runs(score, candidates, FILL_GAP):
        ticks = [notes[position].tick for position in run]
        tight = any(
            later - earlier <= FILL_TIGHT_GAP * score.ppq for earlier, later in pairwise(ticks)
        )
        has_tom = any(notes[position].family == "tom" for position in run)
        if len(run) < FILL_NOTES or not (has_tom or tight):
            continue
        first, last = ticks[0], ticks[-1]
        bar = score.signatures.bar_at(first)
        bar_length = score.signatures.bar_start(bar + 1) - score.signatures.bar_start(bar)
        if last - first >= FILL_BARS * bar_length:
            continue
        rise = max(first, last - round(CRESCENDO_QUARTERS * score.ppq))
        for number, (position, tick) in enumerate(zip(run, ticks, strict=True)):
            into = (tick - rise) / (last - rise) if last > rise and tick >= rise else 0.0
            found[position] = (metric_level(score, tick), 1 if number % 2 == 0 else -1, into)
    return found


def _double_kick(score: Score, mains: Sequence[int]) -> dict[int, int]:
    """Each double kick note's foot, by position."""
    kicks = [position for position in mains if score.notes[position].family == "kick"]
    feet: dict[int, int] = {}
    for run in _runs(score, kicks, DOUBLE_KICK_GAP):
        if len(run) < DOUBLE_KICK_NOTES:
            continue
        for number, position in enumerate(run):
            words = score.notes[position].articulation.split("|")[0].split(".")
            if "left" in words:
                feet[position] = -1
            elif "right" in words:
                feet[position] = 1
            else:
                feet[position] = 1 if number % 2 == 0 else -1
    return feet


def _accent_cymbals(score: Score, mains: Sequence[int]) -> set[int]:
    crashes = [position for position in mains if score.notes[position].family in CRASH_FAMILIES]
    accents: set[int] = set()
    for positions in _by_drum(score, crashes).values():
        for run in _runs(score, positions, RUN_GAP):
            if len(run) == 1 or _on_beat(score, score.notes[run[0]]):
                accents.add(run[0])
    return accents


def is_pedal(note: ScoreNote) -> bool:
    return "pedal" in note.articulation.split("|")[0].split(".")


@dataclass(frozen=True, slots=True)
class Shape:
    """A rider hit's place in its run: its shape, whether it is where its arm's strong hits are,
    and its arm."""

    shape: RiderShape = "center"
    strong: bool = False
    arm: int = 0


def _cymbal(note: ScoreNote) -> bool:
    return note.family in RIDER_FAMILIES | CRASH_FAMILIES and not is_pedal(note)


def _riders(score: Score, mains: Sequence[int], accents: set[int]) -> dict[int, Shape]:
    """Each rider hit's shape, and for an alternating one whether it is where its arm's strong
    hits are, and its arm, by position (ADR 0153)."""
    notes = score.notes
    candidates = [
        position
        for position in mains
        if (notes[position].family in RIDER_FAMILIES and not is_pedal(notes[position]))
        or (notes[position].family in CRASH_FAMILIES and position not in accents)
    ]
    snare = {notes[position].tick for position in mains if notes[position].family == "snare"}
    found: dict[int, Shape] = {}
    for positions in _by_drum(score, candidates).values():
        for run in _feels(score, _runs(score, positions, RUN_GAP)):
            ticks = sorted({notes[position].tick for position in run})
            if len(ticks) == 1:
                found.update((position, Shape()) for position in run)
                continue
            gaps = sorted(later - earlier for earlier, later in pairwise(ticks))
            gap = gaps[(len(gaps) - 1) // 2]
            if gap < score.ppq and _triplet(score, ticks):
                two = gap * 3 < score.ppq
                beats, per = TRIPLET_ARMS if two else QUARTERS
            else:
                two = gap * 2 < score.ppq
                beats, per = (
                    TWO_ARMS if two else next(g for g in GRIDS if gap * g[1] >= g[0] * score.ppq)
                )
            unit = beats * score.ppq
            steps: dict[int, int] = {}
            """Each hit on the run's grid, by position: how many steps into its bar it is."""
            for position in run:
                scaled = _bar_offset(score, notes[position].tick) * per
                if scaled % unit == 0:
                    steps[position] = scaled // unit
            # Each hit's arm, and how many of its arm's hits into the bar it is: two arms take the
            # grid's steps by turns.
            arms = {
                position: (number % 2, number // 2) if two else (0, number)
                for position, number in steps.items()
            }
            strong = [0, 0]
            """Each arm's strong parity, even unless the snare's vote gives it the odd one."""
            if (beats, per) in (QUARTERS, TRIPLET_ARMS):
                votes = [[0, 0], [0, 0]]
                for position, (arm, own) in arms.items():
                    if notes[position].tick in snare:
                        votes[arm][own % 2] += 1
                strong = [1 if odd > even else 0 for even, odd in votes]
            for position in run:
                if position not in arms:
                    found[position] = Shape("weak")
                else:
                    arm, own = arms[position]
                    found[position] = Shape("alternate", own % 2 == strong[arm], arm)
    return found
