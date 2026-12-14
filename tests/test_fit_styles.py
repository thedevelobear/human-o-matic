"""`tools/fit_styles.py`: the style fits, on grooves whose aggregates are built here."""

import json
import math
import tomllib
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest

import calibrate
from calibrate import LAG_EDGES, Detail, FileResult, Groove, Take, _fit
from fit_styles import (
    MAX_FILL_CRESCENDO,
    MIN_GROOVES,
    QUARTERS,
    STYLE_NAMES,
    Fit,
    Json,
    Measured,
    changes,
    contradictions,
    drift_fit,
    drift_variance,
    fit,
    ranks,
    style_toml,
    table,
)
from human_o_matic.controls import StyleName
from human_o_matic.render.parts import ROLES, Body
from human_o_matic.render.style import PLACEHOLDER, Anchors, Style

OFFSETS = {role: 2.0 * number for number, role in enumerate(ROLES)}
"""How much louder each role plays than the groove's kick, in the grooves built here."""


def velocity_groove(energy: float, pack: str = "a/p") -> Groove:
    """A groove held to the grid whose roles play about `energy`."""
    return Groove(
        folder="a",
        pack=pack,
        file="a/x.mid",
        bars=(0, 4),
        notes=48,
        at_one_offset=1.0,
        spike=math.inf,
        steps=0.0,
        timing="on_grid",
        far=0.0,
        ambiguous=0.0,
        spread_ms=None,
        feel_ms=None,
        energy=energy,
        dynamic_range=4.0,
        flat=False,
        detail=Detail(
            roles={role: (energy + OFFSETS[role], 8) for role in ROLES},
            metric={("kick", 0): (energy + 1, 4), ("kick", 2): (energy - 1, 4)},
            noise=4.0,
            rider_gap=6.0,
            rider_noise=6.0,
            alternating_noise=5.0,
            accent=20.0,
            soft_sd=5.0,
            fill_metric={0: 3.0, 1: 1.0, 2: -1.0, 3: -2.0},
            fill_rise=2.0,
        ),
    )


FEELS = (0.0, 1.0, 1.0, 1.0, 3.0)
"""Feel in ms, skewed late as Appendix A's is."""


def timing_groove(
    spread: float, jitter: float, bpm: float, pack: str, far: float = 0.0, feel: float = 1.0
) -> Groove:
    """A performed groove of this spread whose hits each move by `jitter` ms."""
    return replace(
        velocity_groove(100.0, pack),
        timing="performed",
        spread_ms=spread,
        feel_ms=feel,
        far=far,
        detail=Detail(
            shared_var=9.0 + drift_variance(PLACEHOLDER.drift_sd, PLACEHOLDER.drift_quarters),
            jitter_var=jitter**2,
            limbs={"snare": 1.0, "rider": 0.5},
            bpm=bpm,
        ),
    )


def grooves() -> list[Groove]:
    found = [velocity_groove(66 + 0.6 * step, f"a/p{step % 3}") for step in range(100)]
    for spread, jitter in ((2.0, 1.0), (4.0, 2.0), (8.0, 3.0)):
        for number in range(40):
            bpm = 120.0 if number % 2 else 170.0
            feel = FEELS[number % len(FEELS)]
            pack = f"a/p{number // 2 % 2}"
            found.append(timing_groove(spread, jitter, bpm, pack, feel=feel))
    # The grid doesn't fit this one, so its jitter stays out of `tight`.
    found.append(timing_groove(2.0, 50.0, 120.0, "a/p0", far=0.5))
    return found


@pytest.fixture(scope="module")
def fitted() -> Fit:
    return fit([FileResult(path="a/x.mid", folder="a", grooves=grooves())])


def test_ranks_run_from_0_to_1_and_ties_share_their_middle() -> None:
    assert ranks([10.0, 20.0, 20.0, 30.0]) == [0.0, 0.5, 0.5, 1.0]


def test_velocities_are_shared_and_rise_through_the_anchors(fitted: Fit) -> None:
    tight, medium, loose = (fitted.styles[name] for name in STYLE_NAMES)

    assert tight.velocity == medium.velocity == loose.velocity
    kick = tight.velocity["kick"]
    assert kick.low < kick.half < kick.full
    # Each role keeps its offset from the kick, and its band is the placeholder's.
    for role in ROLES:
        assert tight.velocity[role].full - kick.full == pytest.approx(OFFSETS[role], abs=0.02)
        assert tight.velocity[role].band == PLACEHOLDER.velocity[role].band
    assert tight.metric_velocity["kick"] == (1.0, 0.0, -1.0, 0.0)
    assert (tight.noise_sd, tight.soft_sd) == (
        pytest.approx(math.sqrt(16 - drift_variance(2.0, (64.0,))), abs=0.01),
        5.0,
    )
    assert tight.fill_metric == (3.0, 1.0, -1.0, -2.0)


def test_timing_comes_from_each_band_s_grooves_by_tempo(fitted: Fit) -> None:
    for name, jitter in zip(STYLE_NAMES, (1.0, 2.0, 3.0), strict=True):
        style = fitted.styles[name]
        assert style.tempo_cuts == (150.0,)
        for timing in style.timing:
            # At the default tightness, 0.75, each hit's own spread is the bands' median.
            loose, tight = timing.jitter_sd
            assert loose + (tight - loose) * 0.75 == pytest.approx(jitter, abs=0.01)
            assert timing.shared_sd * 0.75 == pytest.approx(3.0, abs=0.01)
            assert (timing.limb_ms["snare"], timing.limb_ms["rider"]) == (1.0, 0.5)
    assert fitted.timing == {"tight": (40, 1, 2), "medium": (40, 1, 2), "loose": (40, 1, 2)}
    assert fitted.tempo == dict.fromkeys(STYLE_NAMES, (20, 20))


def test_what_a_performance_can_t_give_keeps_the_placeholder_exactly(fitted: Fit) -> None:
    for style in fitted.styles.values():
        assert not style.placeholder
        assert style.defaults == PLACEHOLDER.defaults
        for name in ("feet", "rider_flip", "rider_groove", "soft", "soft_groove", "fill_hand"):
            assert getattr(style, name) == getattr(PLACEHOLDER, name), name
        assert style.drift_quarters == PLACEHOLDER.drift_quarters
    assert "| rider_flip | 0.775 | kept | kept | kept |" in table(fitted)


def test_the_rider_gap_and_accent_keep_the_placeholder_though_grooves_give_them(
    fitted: Fit,
) -> None:
    # The grooves built here measure a rider gap of 6 and an accent contrast of 20.
    for style in fitted.styles.values():
        assert (style.rider_gap, style.accent) == (PLACEHOLDER.rider_gap, PLACEHOLDER.accent)
    text = table(fitted)
    for row in ("rider_gap | [4.0, 14.0]", "accent | [2.0, 6.0]"):
        assert f"| {row} | kept | kept | kept |" in text


def test_without_labelled_fills_or_takes_the_crescendo_and_drift_keep_the_placeholder(
    fitted: Fit,
) -> None:
    # The grooves built here rise by 2 in their fills, but none is labelled a fill.
    for style in fitted.styles.values():
        assert (style.fill_crescendo, style.drift_sd) == (11.0, 2.5)
    assert {"fill_crescendo: kept", "drift_sd: kept"} <= set(fitted.fallbacks)
    assert (fitted.fills, fitted.drift.value) == ((0, 0, 0), None)


def fill_groove(energy: float, pack: str) -> Groove:
    """A groove of a file labelled a fill: its late notes 4 louder and a half further in."""
    groove = velocity_groove(energy, pack)
    detail = replace(
        groove.detail,
        fill_metric={0: 8.0, 1: 4.0, 2: 0.0, 3: -4.0},
        fill_rise=4.0,
        fill_into=0.5,
        roles=groove.detail.roles | {"fill": (energy + 30, 8)},
    )
    return replace(groove, label="fill", detail=detail)


def test_the_fills_accents_and_crescendo_come_from_the_labelled_fills() -> None:
    labelled = [fill_groove(80 + step, f"a/f{step % 2}") for step in range(MIN_GROOVES)]

    found = fit([FileResult(path="a/x.mid", folder="a", grooves=grooves() + labelled)])

    style = found.styles["tight"]
    # A rise of 4 between notes a half apart in the crescendo, at the default `fill_intensity`
    # of 0.5, is a crescendo of 4 / (0.5 * 0.5).
    assert style.fill_crescendo == 16.0
    assert style.fill_metric == (8.0, 4.0, 0.0, -4.0)
    # Their centers come from every groove, as the other roles' do: the labelled fills' own
    # loudness, 30 over their kick, is far from the other grooves' 12.
    assert style.velocity["fill"].full - style.velocity["kick"].full < 20
    assert found.fills == (MIN_GROOVES, 2, MIN_GROOVES)
    assert found.held == []


def test_a_crescendo_past_what_m3_s_exit_passes_on_is_held_at_it() -> None:
    steep = [
        replace(g, detail=replace(g.detail, fill_rise=5.0))
        for g in (fill_groove(80 + step, f"a/f{step % 2}") for step in range(MIN_GROOVES))
    ]

    found = fit([FileResult(path="a/x.mid", folder="a", grooves=grooves() + steep)])

    # A rise of 5 is a crescendo of 20, held at 17.
    assert {style.fill_crescendo for style in found.styles.values()} == {MAX_FILL_CRESCENDO}
    assert found.held == [
        "fill_crescendo 20.00 held at 17, the largest whole value M3's exit passes on"
    ]


def onset_take(pack: str, onset: float, sd: float, bins: int) -> Take:
    """A take whose variogram is exactly the engine's drift of spread `sd` over its onsets' own
    variance `onset`, in its first `bins` lag bins, a hundred pairs each."""
    lags = [(low + high) / 2 for low, high in pairwise(LAG_EDGES)]
    gammas = [
        onset + sd**2 * (1 - np.mean([np.exp(-lag / c) for c in PLACEHOLDER.drift_quarters]))
        for lag in lags
    ]
    counts = [100 if number < bins else 0 for number in range(len(lags))]
    return Take(
        pack=pack,
        far=0.0,
        sums=tuple(float(g) * n for g, n in zip(gammas, counts, strict=True)),
        counts=tuple(counts),
        lags=tuple(lag * n for lag, n in zip(lags, counts, strict=True)),
    )


def test_the_drift_is_fitted_over_each_take_s_own_onset_spread() -> None:
    constants = PLACEHOLDER.drift_quarters
    # A short tight take and a long loose one: pooled, their onsets would pass for a drift.
    calm = [onset_take("a/p", 4.0, 0.0, 6), onset_take("b/p", 100.0, 0.0, 12)]
    drifting = [onset_take("a/p", 4.0, 2.5, 6), onset_take("b/p", 100.0, 2.5, 12)]

    assert drift_fit(calm, constants).value == pytest.approx(0.0, abs=1e-6)
    found = drift_fit(drifting, constants)
    assert found.value == pytest.approx(2.5)
    assert (found.takes, found.packs, len(found.rows)) == (2, 2, 12)
    assert drift_fit(drifting[:1], constants).value is None


def test_the_styles_take_the_drift_of_the_takes_the_grid_fits() -> None:
    takes = [onset_take("a/p", 9.0, 1.5, 12), onset_take("b/p", 16.0, 1.5, 12)]
    misfit = replace(onset_take("c/p", 9.0, 6.0, 12), far=0.5)
    results = [FileResult(path="a/x.mid", folder="a", grooves=grooves())]
    results += [FileResult(path=f"t{n}.mid", folder="t", take=take) for n, take in enumerate(takes)]
    results.append(FileResult(path="t.mid", folder="t", take=misfit))

    found = fit(results)

    for style in found.styles.values():
        assert style.drift_sd == 1.5
    assert (found.drift.takes, found.drift_beside.takes) == (2, 3)
    # The shared spread is what's left once the drift the styles draw is taken out.
    within = drift_variance(1.5, PLACEHOLDER.drift_quarters)
    shared = math.sqrt(9.0 + drift_variance(2.5, PLACEHOLDER.drift_quarters) - within)
    assert found.styles["tight"].timing[0].shared_sd * 0.75 == pytest.approx(shared, abs=0.01)


def test_a_clip_past_the_offsets_cap_is_held_at_it() -> None:
    # A hit's own spread of 7 ms gives a clip of 7 x 4 / 2.1, 13.33 ms, at both tempos.
    wide = [replace(g, detail=replace(g.detail, jitter_var=49.0)) for g in grooves()[-41:-1]]

    found = fit([FileResult(path="a/x.mid", folder="a", grooves=grooves()[:-41] + wide)])

    assert [timing.jitter_clip for timing in found.styles["loose"].timing] == [12.0, 12.0]
    assert found.held == [
        f"loose, tempo band {band}: jitter_clip 13.33 ms held at the 12 ms cap" for band in (0, 1)
    ]
    assert not contradictions(found)


def test_today_s_styles_are_printed_beside_the_fit(fitted: Fit) -> None:
    today: dict[StyleName, Json] = {
        name: style.model_dump(mode="json") for name, style in fitted.styles.items()
    }
    today["loose"] = {**style_data(today["loose"]), "noise_sd": 1.0, "gone": [1.0, 2.0]}

    text, differ = changes(fitted, today)

    noise = fitted.styles["tight"].noise_sd
    assert f"| noise_sd | {noise} | {noise} | 1.0 -> {noise} |" in text
    # A value only today's files have, as when the style model drops a field, shows as gone.
    assert "| gone | - | - | [1.0, 2.0] -> - |" in text
    assert differ == 2
    assert changes(fitted, {})[1] > 0


def style_data(data: Json) -> dict[str, Json]:
    assert isinstance(data, dict)
    return data


def test_the_riders_keep_appendix_a_s_noise_below_the_fitted_noise(fitted: Fit) -> None:
    for style in fitted.styles.values():
        assert style.rider_noise_sd == PLACEHOLDER.rider_noise_sd == 2.5
        assert style.rider_noise_sd < style.noise_sd
    assert "| rider_noise_sd | 2.5 | kept | kept | kept |" in table(fitted)


def test_the_fit_measures_the_riders_noise_it_keeps_less_the_energy_drift(
    fitted: Fit,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    within = drift_variance(2.0, (64.0,))
    # The velocity grooves built here measure a rider noise of 6 and 5, and the others none.
    assert fitted.rider_noise == Measured(round(math.sqrt(36 - within), 2), 100)
    assert fitted.alternating_noise == Measured(round(math.sqrt(25 - within), 2), 100)
    monkeypatch.setattr(calibrate, "data_dir", lambda: tmp_path)

    _fit([FileResult(path="a/x.mid", folder="a", grooves=grooves())], check=False)

    assert (
        f"rider_noise_sd kept at the placeholder's 2.5 (ADR 0076); the grooves give "
        f"{fitted.rider_noise.value} over 100 grooves, and {fitted.alternating_noise.value} on "
        "the alternating hits alone over 100"
    ) in capsys.readouterr().out


def test_a_style_file_reads_back_as_the_style(fitted: Fit) -> None:
    for style in (PLACEHOLDER, *fitted.styles.values()):
        text = style_toml(style)

        assert Style.model_validate_json(json.dumps(tomllib.loads(text))) == style
        assert text.startswith(f"# The `{style.name}` style")


def test_too_few_grooves_keep_the_placeholder() -> None:
    few = [velocity_groove(60 + step, "a/p") for step in range(MIN_GROOVES - 1)]
    few.append(timing_groove(2.0, 1.0, 120.0, "a/p"))
    few += [timing_groove(4.0, 2.0, 120.0, "a/p"), timing_groove(8.0, 3.0, 120.0, "a/p")]

    found = fit([FileResult(path="a/x.mid", folder="a", grooves=few)])

    style = found.styles["tight"]
    assert style.velocity["kick"].full == PLACEHOLDER.velocity["kick"].full
    assert "velocity.kick.full: kept" in found.fallbacks
    assert any("takes the style's pooled timing" in fallback for fallback in found.fallbacks)


def test_contradictions_name_what_runs_against_appendix_a(fitted: Fit) -> None:
    assert contradictions(fitted) == []
    tight = fitted.styles["tight"]
    late = tight.timing[0].model_copy(
        update={"limb_ms": {"snare": -1.0, "rider": 0.5, "other": 0.0}}
    )
    wrong = tight.model_copy(
        update={
            "velocity": tight.velocity | {"kick": Anchors(full=100, half=110, low=90, band=6)},
            "feel_ms": (1.0, 2.0),
            "timing": (late, tight.timing[1]),
            "fill_crescendo": 0.0,
        }
    )

    problems = contradictions(replace(fitted, styles=fitted.styles | {"tight": wrong}))

    assert any("kick's velocity falls" in problem for problem in problems)
    assert any("kick at energy 1.0 is 100" in problem for problem in problems)
    assert any("pushed side" in problem for problem in problems)
    assert any("the snare plays early" in problem for problem in problems)
    assert any("crescendo doesn't rise" in problem for problem in problems)

    wide = tight.timing[0].model_copy(update={"jitter_clip": 12.5})
    loose = tight.model_copy(update={"timing": (wide, tight.timing[1])})
    problems = contradictions(replace(fitted, styles=fitted.styles | {"loose": loose}))
    assert problems == [
        "loose, tempo band 0: a hit's own offset is cut at 12.5 ms, past the 12 ms cap"
    ]


def test_an_accepted_contradiction_is_printed_and_the_check_still_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # As in the performed grooves: `medium` pushes further than it lays back, and `loose`'s riders
    # play early at fast tempos.
    found: list[Groove] = []
    for groove in grooves():
        if groove.spread_ms == 4.0 and groove.feel_ms is not None:
            groove = replace(groove, feel_ms=-groove.feel_ms)
        if groove.spread_ms == 8.0 and groove.detail.bpm >= 150:
            groove = replace(
                groove, detail=replace(groove.detail, limbs={"snare": 1.0, "rider": -1.0})
            )
        found.append(groove)
    results = [FileResult(path="a/x.mid", folder="a", grooves=found)]
    monkeypatch.setattr(calibrate, "data_dir", lambda: tmp_path)

    assert _fit(results, check=False) == 0
    assert _fit(results, check=True) == 0

    text = capsys.readouterr().out
    assert "contradicts: medium: feel's pushed side, 2.0, isn't under its laid-back 1.0" in text
    assert "contradicts: loose, tempo band 1: the rider plays early, -1.0 ms" in text


def test_the_drift_within_a_groove_is_the_engine_s_own() -> None:
    assert QUARTERS == 64
    within = drift_variance(PLACEHOLDER.drift_sd, PLACEHOLDER.drift_quarters)
    assert 0 < within < PLACEHOLDER.drift_sd**2
    assert drift_variance(PLACEHOLDER.drift_sd, PLACEHOLDER.drift_quarters) == within


def limb_groove(
    groove: Groove, *, electronic: bool, kick: float, lifts: dict[Body, float]
) -> Groove:
    """The groove with the kick's noise and each limb's lift on beat 1, its folder played on an
    electronic kit or not."""
    detail = replace(groove.detail, kick_noise=kick, beat_one=lifts, with_snare=kick / 10)
    return replace(groove, electronic=electronic, detail=detail)


def test_the_kick_s_noise_and_the_lift_on_beat_one_come_from_their_own_folders() -> None:
    acoustic: dict[Body, float] = {"right_foot": 1.0, "left_foot": 0.5, "hand": 0.0, "rider": 0.5}
    electronic: dict[Body, float] = {
        "right_foot": 4.0,
        "left_foot": -1.0,
        "hand": 0.0,
        "rider": 2.0,
    }
    found = grooves()
    found[:60] = [limb_groove(g, electronic=False, kick=5.0, lifts=acoustic) for g in found[:60]]
    found[:0] = [
        limb_groove(velocity_groove(66 + step, "e/p"), electronic=True, kick=9.0, lifts=electronic)
        for step in range(MIN_GROOVES)
    ]

    fitted = fit([FileResult(path="a/x.mid", folder="a", grooves=found)])

    style = fitted.styles["tight"]
    energy_drift = drift_variance(2.0, (64.0,))
    assert style.kick_noise_sd == pytest.approx(math.sqrt(25 - energy_drift), abs=0.01)
    assert style.beat_one == {"right_foot": 4.0, "left_foot": 0.0, "hand": 0.0, "rider": 2.0}
    assert "beat_one.left_foot -1.00 held at 0, since a lift is never negative" in fitted.held
    assert fitted.kick_noise_beside == Measured(round(math.sqrt(81 - energy_drift), 2), 10)
    assert fitted.beat_one_beside["right_foot"] == Measured(1.0, 60)
    # The lift of a cymbal with a snare keeps the placeholder's, with the folders' printed beside.
    assert (style.with_snare, fitted.with_snare) == (4.0, Measured(0.5, 60))


def test_without_their_folders_the_kick_takes_the_shared_noise_and_beat_one_none(
    fitted: Fit,
) -> None:
    for style in fitted.styles.values():
        assert style.kick_noise_sd == style.noise_sd
        assert set(style.beat_one.values()) == {0.0}
    assert {"kick_noise_sd: the shared noise", "beat_one.rider: kept"} <= set(fitted.fallbacks)
