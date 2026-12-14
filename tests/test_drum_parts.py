"""Each drum note's role, from families, names, ticks and hit types (ADR 0047)."""

import pytest

from grooves import (
    BAR,
    CHINA,
    CRASH,
    HAT,
    KICK,
    PEDAL,
    PPQ,
    RIDE,
    SIXTEENTH,
    SNARE,
    SOFT,
    TOM_1,
    TOM_2,
    TOM_3,
    Hit,
    normalized,
    rock,
    song,
)
from human_o_matic.instruments.drums import drum_parts
from human_o_matic.normalize.score import Score
from human_o_matic.render.parts import Part, Role


def parts_of(hits: list[Hit]) -> tuple[Score, tuple[Part, ...]]:
    score = normalized(song(hits)).score
    return score, drum_parts(score)


def roles_at(hits: list[Hit], pitch: int) -> list[tuple[int, Role]]:
    """`(tick, role)` of each note of the pitch, in order."""
    score, parts = parts_of(hits)
    return [
        (note.tick, part.role)
        for note, part in zip(score.notes, parts, strict=True)
        if note.source.pitch == pitch
    ]


def test_a_rock_groove_has_kick_backbeats_and_riders() -> None:
    score, parts = parts_of(rock(2))

    roles = {(note.family, part.role) for note, part in zip(score.notes, parts, strict=True)}

    assert roles == {("kick", "kick"), ("snare", "backbeat"), ("hat", "rider")}
    assert {
        part.limb for note, part in zip(score.notes, parts, strict=True) if note.family == "snare"
    } == {"snare"}


def test_a_snare_on_the_bar_s_first_beat_or_off_the_beat_or_soft_is_no_backbeat() -> None:
    hits: list[Hit] = [
        (0, SNARE),
        (PPQ, SNARE),
        (PPQ + PPQ // 2, SNARE),
        (2 * PPQ, SNARE, SOFT),
        (3 * PPQ, SNARE),
    ]

    assert roles_at(hits, SNARE) == [
        (0, "snare"),
        (PPQ, "backbeat"),
        (PPQ + PPQ // 2, "snare"),
        (2 * PPQ, "snare"),
        (3 * PPQ, "backbeat"),
    ]


def test_8th_hats_alternate_on_one_arm_strong_on_the_beat_and_fixed_with_the_snare() -> None:
    score, parts = parts_of(rock(1))

    hats = [
        (note.tick, part.rider, part.strong, part.fixed, part.with_snare, part.beat_one)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family == "hat"
    ]

    assert hats == [
        (0, "alternate", True, False, False, True),
        (PPQ // 2, "alternate", False, False, False, False),
        (PPQ, "alternate", True, True, True, False),
        (3 * PPQ // 2, "alternate", False, False, False, False),
        (2 * PPQ, "alternate", True, False, False, False),
        (5 * PPQ // 2, "alternate", False, False, False, False),
        (3 * PPQ, "alternate", True, True, True, False),
        (7 * PPQ // 2, "alternate", False, False, False, False),
    ]
    assert {part.arm for part in parts} == {0}


def test_quarter_note_cymbals_alternate_strong_with_the_snare_or_from_the_first_without() -> None:
    backbeat: list[Hit] = [(beat * PPQ, RIDE) for beat in range(8)]
    backbeat += [(PPQ, SNARE), (3 * PPQ, SNARE), (BAR + PPQ, SNARE), (BAR + 3 * PPQ, SNARE)]
    alone: list[Hit] = [(0, CRASH), *((beat * PPQ, RIDE) for beat in range(8))]

    for hits, strong in ((backbeat, [False, True] * 4), (alone, [True, False] * 4)):
        score, parts = parts_of(hits)
        rides = [
            (part.rider, part.strong)
            for note, part in zip(score.notes, parts, strict=True)
            if note.family == "ride"
        ]
        assert rides == [("alternate", each) for each in strong]


def backbeat_ride(steps: tuple[int, ...], bars: int = 2) -> list[Hit]:
    """A ride on each beat's 8th-triplet `steps`, over kick on 1 and 3 and snare on 2 and 4."""
    hits: list[Hit] = []
    for bar in range(bars):
        at = bar * BAR
        hits.extend([(at, KICK), (at + 2 * PPQ, KICK), (at + PPQ, SNARE), (at + 3 * PPQ, SNARE)])
        hits.extend(
            (at + beat * PPQ + step * PPQ // 3, RIDE) for beat in range(4) for step in steps
        )
    return hits


@pytest.mark.parametrize("steps", [(0, 1, 2), (0, 2)], ids=["8th triplets", "shuffle"])
def test_a_ride_on_a_triplet_grid_is_one_arm_alternating_on_the_beats(
    steps: tuple[int, ...],
) -> None:
    score, parts = parts_of(backbeat_ride(steps))

    rides = [
        (note.tick % BAR, part.rider, part.strong, part.fixed, part.arm)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family == "ride" and note.tick >= BAR
    ]

    # The beats alternate by the snare's vote, strong and never swapped with it on 2 and 4, and
    # the triplet notes between them are weak.
    expected: list[tuple[int, str, bool, bool, int]] = []
    for beat in range(4):
        for step in steps:
            snared = step == 0 and beat % 2 == 1
            shape = "alternate" if step == 0 else "weak"
            expected.append((beat * PPQ + step * PPQ // 3, shape, snared, snared, 0))
    assert rides == expected


def test_16th_hats_are_two_arms_each_strong_on_its_first_hit_of_a_beat() -> None:
    _, parts = parts_of([(step * SIXTEENTH, HAT) for step in range(16)])

    hats = [(part.arm, part.strong) for part in parts]

    assert hats == [(0, True), (1, True), (0, False), (1, False)] * 4


@pytest.mark.parametrize("backbeat", [False, True], ids=["alone", "over a backbeat"])
def test_16th_triplet_hats_are_two_arms_by_turns_each_alternating(backbeat: bool) -> None:
    hits: list[Hit] = [(step * PPQ // 6, HAT) for step in range(48)]
    hits += [(bar * BAR + PPQ * beat, KICK) for bar in range(2) for beat in (0, 2)]
    if backbeat:
        hits += [(bar * BAR + PPQ * beat, SNARE) for bar in range(2) for beat in (1, 3)]
    score, parts = parts_of(hits)

    hats = [
        (note.tick % BAR // (PPQ // 6), part.arm, part.strong, part.fixed)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family == "hat"
    ]

    # The hands take the hits by turns, and each arm alternates on its own hits. Over a
    # backbeat, the snare's vote puts the arm on the beats strong with the snare, never swapped.
    expected: list[tuple[int, int, bool, bool]] = []
    for step in range(48):
        arm, own = step % 2, step % 24 // 2
        snared = backbeat and step % 12 == 6
        expected.append((step % 24, arm, own % 2 == (1 if backbeat and arm == 0 else 0), snared))
    assert hats == expected


def triplet_groove(kicks: int, cymbal: int, every: int, bars: int = 2) -> list[Hit]:
    """A cymbal hit `every` ticks over `kicks` triplet kicks a beat and snare on 2 and 4."""
    hits: list[Hit] = []
    for bar in range(bars):
        at = bar * BAR
        hits.extend([(at + PPQ, SNARE), (at + 3 * PPQ, SNARE)])
        hits.extend((at + step * PPQ // kicks, KICK) for step in range(4 * kicks))
        hits.extend((at + tick, cymbal) for tick in range(0, BAR, every))
    return hits


@pytest.mark.parametrize("kicks", [3, 6], ids=["8th-triplet kick", "16th-triplet double kick"])
def test_a_straight_8th_ride_over_triplet_kicks_is_one_arm_strong_on_the_beats(kicks: int) -> None:
    score, parts = parts_of(triplet_groove(kicks, RIDE, PPQ // 2))

    rides = [
        (note.tick % BAR, part.rider, part.strong, part.arm)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family == "ride" and note.tick >= BAR
    ]

    # The run is read by its own hits, not the grid the kicks give its beats.
    assert rides == [(eighth * PPQ // 2, "alternate", eighth % 2 == 0, 0) for eighth in range(8)]


@pytest.mark.parametrize("cymbal", [RIDE, CHINA], ids=["ride", "china"])
def test_a_half_note_cymbal_in_a_triplet_groove_alternates(cymbal: int) -> None:
    score, parts = parts_of(triplet_groove(3, cymbal, 2 * PPQ, bars=3))

    played = [
        (note.tick % BAR, part.rider, part.strong)
        for note, part in zip(score.notes, parts, strict=True)
        if note.source.pitch == cymbal and note.tick >= BAR
    ]

    assert played == [(0, "alternate", True), (2 * PPQ, "alternate", False)] * 2


def test_a_half_note_ride_with_a_triplet_pickup_still_alternates() -> None:
    pickup = 3 * PPQ + 2 * PPQ // 3
    hits: list[Hit] = []
    for bar in range(8):
        at = bar * BAR
        hits.extend([(at + PPQ, SNARE), (at + 3 * PPQ, SNARE), (at, RIDE), (at + 2 * PPQ, RIDE)])
        if bar % 4 == 3:
            hits.append((at + pickup, RIDE))
    score, parts = parts_of(hits)

    rides = {
        (note.tick % BAR, part.rider, part.strong)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family == "ride"
    }

    # Its middle gap is a half note, so the pickup leaves it a straight run on its own grid.
    assert rides == {(0, "alternate", True), (2 * PPQ, "alternate", False), (pickup, "weak", False)}


def test_a_stray_triplet_note_leaves_a_straight_run_whole() -> None:
    stray = 2 * BAR + 3 * PPQ + 2 * PPQ // 3
    hits: list[Hit] = []
    for bar in range(4):
        at = bar * BAR
        hits.extend([(at + PPQ, SNARE), (at + 3 * PPQ, SNARE)])
        hits.extend((at + eighth * PPQ // 2, RIDE) for eighth in range(8))
    hits = [hit for hit in hits if hit != (2 * BAR + 7 * PPQ // 2, RIDE)] + [(stray, RIDE)]
    score, parts = parts_of(hits)

    rides = [
        (note.tick, part.rider, part.strong)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family == "ride"
    ]

    # Its bar is still mostly straight, so the run is one, the stray note off its 8th grid.
    assert rides == [
        (tick, "weak", False) if tick == stray else (tick, "alternate", tick % PPQ == 0)
        for tick in sorted(hit[0] for hit in hits if hit[1] == RIDE)
    ]


def test_a_china_joining_the_crash_makes_both_strong_and_never_swapped() -> None:
    hits: list[Hit] = [(beat * PPQ, CRASH) for beat in range(8)]
    hits += [(5 * PPQ, CHINA), (6 * PPQ, CHINA)]
    score, parts = parts_of(hits)

    found = {
        (note.family, note.tick): (part.role, part.fixed)
        for note, part in zip(score.notes, parts, strict=True)
    }

    # The china's first hit starts its run on a beat, an accent, and its second rides with the
    # crash, so the crash's hits with it are strong too.
    assert found[("crash", 4 * PPQ)] == ("rider", False)
    assert found[("crash", 5 * PPQ)] == ("rider", True)
    assert found[("crash", 6 * PPQ)] == ("rider", True)
    assert found[("china", 5 * PPQ)] == ("accent_cymbal", False)
    assert found[("china", 6 * PPQ)] == ("rider", True)


def test_each_note_has_the_limb_that_plays_it_and_the_bar_s_first_beat_is_marked() -> None:
    kicks: list[Hit] = [(step * SIXTEENTH, KICK) for step in range(4)]
    hits: list[Hit] = [*kicks, (BAR, KICK), (BAR, PEDAL), (BAR, SNARE), (BAR, HAT), (BAR, CRASH)]
    hits += [(BAR + PPQ, TOM_1), (BAR + PPQ, HAT)]
    score, parts = parts_of(hits)

    found = {
        (note.source.pitch, note.tick, part.body, part.beat_one)
        for note, part in zip(score.notes, parts, strict=True)
    }

    assert found == {
        (KICK, 0, "right_foot", True),
        (KICK, SIXTEENTH, "left_foot", False),
        (KICK, 2 * SIXTEENTH, "right_foot", False),
        (KICK, 3 * SIXTEENTH, "left_foot", False),
        (KICK, BAR, "right_foot", True),
        (PEDAL, BAR, "left_foot", True),
        (SNARE, BAR, "hand", True),
        (HAT, BAR, "rider", True),
        (CRASH, BAR, "hand", True),
        (TOM_1, BAR + PPQ, "hand", False),
        (HAT, BAR + PPQ, "rider", False),
    }


def test_a_cymbal_with_a_snare_not_typed_soft_is_lifted() -> None:
    hits: list[Hit] = [(0, CRASH), (0, SNARE), (BAR, CRASH), (BAR, SNARE, SOFT)]
    score, parts = parts_of(hits)

    crashes = [
        (part.role, part.with_snare)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family == "crash"
    ]

    assert crashes == [("accent_cymbal", True), ("accent_cymbal", False)]


def test_a_rider_hit_alone_is_at_its_center_and_the_hat_pedal_is_no_rider() -> None:
    score, parts = parts_of([(0, RIDE), (3 * PPQ, RIDE), (PPQ, PEDAL)])

    found = [
        (note.family, part.role, part.rider) for note, part in zip(score.notes, parts, strict=True)
    ]

    assert found == [
        ("ride", "rider", "center"),
        ("hat", "other", "center"),
        ("ride", "rider", "center"),
    ]


def test_a_crash_alone_or_starting_a_run_on_a_beat_is_an_accent_and_the_rest_ride() -> None:
    crashes: list[Hit] = [(0, CRASH), *((BAR + eighth * PPQ // 2, CRASH) for eighth in range(4))]
    off_beat: list[Hit] = [(3 * BAR + PPQ // 2, CHINA), (3 * BAR + PPQ, CHINA)]
    lone: list[Hit] = [(5 * BAR + PPQ // 2, CHINA)]

    assert roles_at(crashes, CRASH) == [
        (0, "accent_cymbal"),
        (BAR, "accent_cymbal"),
        *((BAR + eighth * PPQ // 2, "rider") for eighth in range(1, 4)),
    ]
    assert [role for _, role in roles_at(off_beat + lone, CHINA)] == [
        "rider",
        "rider",
        "accent_cymbal",
    ]


def test_a_run_of_snare_and_toms_is_a_fill_with_a_crescendo_at_its_end() -> None:
    fill: list[Hit] = [
        (BAR - 4 * SIXTEENTH, SNARE),
        (BAR - 3 * SIXTEENTH, SNARE),
        (BAR - 2 * SIXTEENTH, TOM_1),
        (BAR - SIXTEENTH, TOM_2),
    ]
    score, parts = parts_of([(0, KICK), *fill, (BAR, CRASH)])

    filled = [
        (part.role, part.metric, part.hand)
        for note, part in zip(score.notes, parts, strict=True)
        if note.family in ("snare", "tom")
    ]

    assert filled == [("fill", 0, 1), ("fill", 2, -1), ("fill", 1, 1), ("fill", 2, -1)]
    rises = [part.crescendo for part in parts if part.role == "fill"]
    assert rises == [0.0, 1 / 3, 2 / 3, 1.0]


def test_snare_quarters_or_8ths_without_a_tom_are_no_fill() -> None:
    quarters: list[Hit] = [(beat * PPQ, SNARE) for beat in range(4)]
    eighths: list[Hit] = [(eighth * PPQ // 2, SNARE) for eighth in range(8)]

    assert {role for _, role in roles_at(quarters, SNARE)} == {"snare", "backbeat"}
    assert {role for _, role in roles_at(eighths, SNARE)} == {"snare", "backbeat"}


def test_a_run_that_goes_on_past_two_bars_is_no_fill() -> None:
    toms: list[Hit] = [(eighth * PPQ // 2, TOM_3) for eighth in range(17)]
    two_bars = toms[:16]

    assert {role for _, role in roles_at(toms, TOM_3)} == {"other"}
    assert {role for _, role in roles_at(two_bars, TOM_3)} == {"fill"}


def test_four_kicks_at_16ths_are_double_kick_with_the_feet_by_turns() -> None:
    hits: list[Hit] = [(step * SIXTEENTH, KICK) for step in range(4)]
    three: list[Hit] = [(BAR + step * SIXTEENTH, KICK) for step in range(3)]
    score, parts = parts_of(hits + three)

    kicks = [(part.role, part.foot) for part in parts]

    assert kicks == [
        *(("double_kick", foot) for foot in (1, -1, 1, -1)),
        *(("kick", 0) for _ in range(3)),
    ]
    assert len(score.notes) == 7


def test_a_grace_takes_its_main_note_s_part() -> None:
    grace = round(PPQ * 30 / 500)
    score, parts = parts_of([(PPQ - grace, SNARE, SOFT), (PPQ, SNARE), (0, HAT)])

    (main,) = [
        p
        for note, p in zip(score.notes, parts, strict=True)
        if note.family == "snare" and note.grace_of is None
    ]
    (graced,) = [p for note, p in zip(score.notes, parts, strict=True) if note.grace_of is not None]

    assert graced == main
    assert main.role == "backbeat"
