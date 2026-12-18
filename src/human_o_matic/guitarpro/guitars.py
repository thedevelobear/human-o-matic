"""The guitars a track can be played by, each a file in `data/guitars/`: which notes it plays, at
which velocities, and the keyswitches that choose a technique."""

import tomllib
from functools import cache
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from human_o_matic.resources import data_dir

type Key = Annotated[int, Field(ge=0, le=127)]
type Velocity = Annotated[int, Field(ge=1, le=127)]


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


class Guitar(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    name: str
    guess_for: tuple[str, ...]
    """Guitar Pro's types of instrument that it is the first guess for."""
    transpose: int
    """What is added to the pitch that sounds."""
    lowest: Key
    highest: Key
    softest: Velocity
    loudest: Velocity
    natural_harmonic_above: int
    """How far above its note a natural harmonic sounds."""
    strings: tuple[Key, ...]
    """The key that chooses each string, from the highest string to the lowest."""
    keys: Keys


@cache
def guitars() -> dict[str, Guitar]:
    """The built-in guitars, by their IDs."""
    files = sorted((data_dir() / "guitars").glob("*.toml"))
    found = [Guitar.model_validate(tomllib.loads(file.read_text("utf-8"))) for file in files]
    return {guitar.id: guitar for guitar in found}
