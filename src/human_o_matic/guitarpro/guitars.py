"""The guitars a track can be played by, each a file in `data/guitars/`: which notes it plays, at
which velocities, the keyswitches that choose a technique and what each is read back as, and its
tunings. And the tunings a bass row offers, in `data/guitarpro/bass.toml`."""

import tomllib
from functools import cache
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from human_o_matic.resources import data_dir

type Key = Annotated[int, Field(ge=0, le=127)]
type Velocity = Annotated[int, Field(ge=1, le=127)]
type Tuning = Annotated[tuple[Key, ...], Field(min_length=1, max_length=8)]
"""Each string's open pitch as Guitar Pro holds it, from the lowest string."""
type ReadAs = Literal[
    "plain",
    "stroke down",
    "stroke up",
    "palm mute",
    "palm mute up",
    "dead note",
    "dead note down",
    "dead note up",
    "slap",
    "pop",
    "pick scrape",
    "tremolo",
    "natural harmonic",
    "pinch harmonic",
    "hammer-on",
    "legato slide",
    "slide in from above",
    "slide in from below",
    "slide out down",
    "slide out up",
    "bend fast",
    "bend slow",
    "power chord",
]
"""The technique of Guitar Pro's that a keyswitch is read back as: its own, or the nearest."""


class Keys(BaseModel):
    """The note held for each technique. A slide has a slow one, then a fast one."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    stroke_down: Key
    stroke_up: Key
    palm_mute: Key
    palm_mute_up: Key
    dead_note: Key
    dead_note_down: Key
    dead_note_up: Key
    slap: Key
    pop: Key
    pick_scrape: Key
    tremolo: Key
    natural_harmonic: Key
    pinch_harmonic: Key
    feedback_harmonic: Key
    hammer_on: Key
    pull_off: Key
    legato_slide: Key
    slide_in_from_above: tuple[Key, Key]
    slide_in_from_below: tuple[Key, Key]
    slide_out_down: tuple[Key, Key]
    slide_out_up: tuple[Key, Key]


class Tunings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    tunings: dict[str, Tuning]
    """By the name the instrument gives each, in its order."""
    standard: str
    """The tuning a row takes until another is chosen, one of `tunings`."""


class Guitar(Tunings):
    id: str
    name: str
    guess_for: tuple[str, ...]
    """Guitar Pro's types of instrument that it is the first guess for."""
    transpose: int
    """What is added to the pitch that sounds."""
    lowest: Key
    highest: Key
    lowest_played: dict[int, Key]
    """The lowest note that sounds, by the number of strings of its tuning."""
    softest: Velocity
    loudest: Velocity
    dead: Velocity
    """The loudest velocity that plays a dead note. A louder one under `softest` plays a palm mute,
    and one over `loudest` a pinch harmonic."""
    natural_harmonic_above: int
    """How far above its note a natural harmonic sounds."""
    strings: tuple[Key, ...]
    """The key that chooses each string, from the highest string to the lowest."""
    keys: Keys
    read: dict[Key, ReadAs]
    """What each keyswitch, from 0 to under `lowest`, is read back as."""


@cache
def guitars() -> dict[str, Guitar]:
    """The built-in guitars, by their IDs."""
    files = sorted((data_dir() / "guitars").glob("*.toml"))
    found = [Guitar.model_validate(tomllib.loads(file.read_text("utf-8"))) for file in files]
    return {guitar.id: guitar for guitar in found}


@cache
def bass() -> Tunings:
    """The tunings a bass row offers."""
    path = data_dir() / "guitarpro" / "bass.toml"
    return Tunings.model_validate(tomllib.loads(path.read_text("utf-8")))
