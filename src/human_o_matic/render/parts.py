"""What each note plays in the performance: its role, its limb, and what its role draws on.

An instrument gives every note of the score a `Part` (`instruments/drums.py`, or one role for all
in `generic`). The role picks the velocity row of the style, the limb the timing offset, and the
body the dynamics of the limb that plays it: its noise (ADR 0152) and its lift on the bar's first
beat (ADR 0155). The other fields are set only for the roles that use them.
"""

from dataclasses import dataclass
from typing import Literal

from human_o_matic.normalize.score import ScoreNote

type Role = Literal[
    "kick", "double_kick", "backbeat", "snare", "rider", "accent_cymbal", "fill", "other"
]
"""`snare` is a snare that is no backbeat and in no fill. `other` is anything without a role of
its own: toms outside fills, the hat pedal, percussion and sample layers."""
type Limb = Literal["snare", "rider", "other"]
"""Which timing offset a note takes: the snare's, the riders', or none."""
type Body = Literal["right_foot", "left_foot", "hand", "rider"]
"""Which limb plays a note, for its dynamics (ADR 0152): the right foot plays the kick and a double
kick's right foot, the left foot the hat pedal and a double kick's left foot, and the hands the
rest, a hand riding a cymbal apart, with its own noise (ADR 0076) and lift."""
type RiderShape = Literal["center", "alternate", "weak"]
"""A rider hit's place in its run: `center` alone, `alternate` on its arm's grid, where hits
alternate strong and weak, or `weak` off it (ADR 0153)."""

ROLES: tuple[Role, ...] = (
    "kick",
    "double_kick",
    "backbeat",
    "snare",
    "rider",
    "accent_cymbal",
    "fill",
    "other",
)
LIMBS: tuple[Limb, ...] = ("snare", "rider", "other")
BODIES: tuple[Body, ...] = ("right_foot", "left_foot", "hand", "rider")
METRIC_LEVELS = 4
"""A note is on a quarter note (0), an 8th (1), a 16th (2) or none of them (3)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Part:
    """What one note plays."""

    role: Role
    limb: Limb
    body: Body = "hand"
    rider: RiderShape = "center"
    strong: bool = False
    """For an `alternate` rider hit, whether it lands where its arm's strong hits are."""
    arm: int = 0
    """For a rider hit in a run faster than 8ths, which arm plays it: 0 on the 8th notes and 1
    between them (ADR 0153)."""
    fixed: bool = False
    """For a rider hit, whether it is strong and never swapped: it shares its grid point with a
    snare hit not typed soft, or with another cymbal (ADR 0153)."""
    with_snare: bool = False
    """For a cymbal hit, a rider or an accent, whether it shares its grid point with a snare hit
    not typed soft, which lifts it (ADR 0154)."""
    beat_one: bool = False
    """Whether it is on the bar's first beat, which its body's lift raises (ADR 0155)."""
    foot: int = 0
    """For double kick, +1 for the right foot and -1 for the left."""
    metric: int = 0
    """Its metric level, counted from the bar: 0 on a quarter note, 1 on an 8th, 2 on a 16th and
    3 elsewhere. A fill's notes take the style's fill accents by it, and the others its metric
    velocity."""
    hand: int = 0
    """For a fill note, +1 and -1 by turns."""
    crescendo: float = 0.0
    """For a fill note, how far it is into the fill's crescendo, from 0 to 1."""


def play_key(note: ScoreNote) -> tuple[int, str, int, str, int, int]:
    """The order the engine takes notes in: by tick, then by drum, name, channel and pitch. The
    score orders notes on one grid point by when they were played, and this never depends on
    it, so input timing can't change a render through the order of its draws."""
    source = note.source
    return note.tick, note.family, note.piece, note.articulation, source.channel, source.pitch
