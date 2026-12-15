"""The site's engine: Pyodide, the wheels and the app's source, as static files of the Next.js app,
in `site/public/engine/`, gitignored (ADRs 0100 and 0167).

`build` downloads Pyodide's core release and the wheels in `tools/build_site.toml` into
`build/site-downloads/`, both gitignored, and refuses any file whose SHA-256 isn't the one the
list gives. It then writes `site/public/engine/`, which the app serves at `/engine/` with the
headers of `site/next.config.ts`:
- `pyodide/<version>/`: the runtime's files, taken from the release, and numpy beside its
  `pyodide-lock.json`, where Pyodide loads it by name;
- `wheels/`: the other wheels;
- `app.zip`: `src/human_o_matic/`, `data/` and `skills/human-o-matic/references/vocabulary.md`
  at their repository paths, so `resources.data_dir()` and `resources.skill_dir()` find them;
- `worker.js` and `engine.js`, from `site/engine/`, as they are;
- `engine.json`, which tells the worker where each of these is and how big.
The build fails when a file is 10 MB or more (`check_sizes`). It also writes the song of
`tests/web/flow.json`, built in code by `built_song`, to `build/check-song.mid` for the Node tests,
and the chat's agent, `site/app/api/chat/agent.json`, gitignored, which its route imports: the
agent's instructions, from `preamble.md` beside it, `SKILL.md` and the vocabulary (ADR 0169), and
its tools' definitions, from the MCP server's own (ADR 0157).

Run from the repository root, before `pnpm run build` in `site/`:
    uv run python tools/build_site.py build
"""

import argparse
import asyncio
import hashlib
import io
import json
import re
import shutil
import sys
import tarfile
import tempfile
import tomllib
import urllib.request
import zipfile
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import mido
from pydantic import BaseModel, ConfigDict

from human_o_matic.mcp_server import build_server
from human_o_matic.session import SessionStore

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / "tools" / "build_site.toml"
DOWNLOADS = ROOT / "build" / "site-downloads"
PUBLIC = ROOT / "site" / "public"
"""The Next.js app's static files, all written by the build: `next build` runs after it."""
WORKER = ROOT / "site" / "engine"
"""The engine's worker and its loader, which the app serves unbundled."""
SOURCE = "src/human_o_matic"
APP = (SOURCE, "data", "skills/human-o-matic/references/vocabulary.md")
"""What the app's zip holds, at these repository paths: of `SOURCE`, its Python modules alone, so
no other file left in the source tree ships inside it."""
FLOW = ROOT / "tests" / "web" / "flow.json"
SONG = ROOT / "build" / "check-song.mid"
SKILL = ROOT / "skills" / "human-o-matic" / "SKILL.md"
VOCABULARY = ROOT / "skills" / "human-o-matic" / "references" / "vocabulary.md"
CHAT = ROOT / "site" / "app" / "api" / "chat"
PREAMBLE = CHAT / "preamble.md"
AGENT = CHAT / "agent.json"
"""The chat's agent, written by the build: what its route gives the model."""
SKILL_SECTIONS = (
    "Always",
    "Question policy",
    "Workflow",
    "Remap only",
    "Turning answers into controls",
    "Ramps",
    "Added notes",
)
"""The sections of `SKILL.md` the chat's agent takes, by their headings: all but the server's
registration, above the first, and the table of tools, which the agent gets as its tools."""
AGENT_TOOLS = (
    "open_session",
    "get_sections",
    "update_sections",
    "set_hit_types",
    "set_style",
    "set_section_controls",
    "render",
    "remap",
)
"""The MCP server's tools the agent gets. `export` is never its own, and `find_kits` stands for
`list_maps` (ADR 0170)."""
PAGE_ARGUMENTS = ("session_id", "midi_path", "output_path", "overwrite", "instrument")
"""The arguments the agent never sees: the page puts in the session and the file itself, writes no
file, and opens every song as drums."""
ZIP_TIME = (1980, 1, 1, 0, 0, 0)
"""Every entry of the app's zip is dated the same, so the same source gives the same zip."""
MAX_FILE_BYTES = 10_000_000
"""A built file must stay under this: the 10 MB a file Netlify is said to take (the website
plan's section 10)."""


class Pin(BaseModel):
    """A file to download, at an exact version, and its SHA-256."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = "pyodide"
    version: str
    url: str
    sha256: str

    @property
    def file_name(self) -> str:
        return self.url.rsplit("/", 1)[1]


class Runtime(Pin):
    files: tuple[str, ...]
    """The runtime's files, taken from the release."""


class Pins(BaseModel):
    """`tools/build_site.toml`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pyodide: Runtime
    packages: tuple[Pin, ...]
    """Pyodide's own packages, loaded by name beside its lock file."""
    wheels: tuple[Pin, ...]


def read_pins(path: Path = PINS) -> Pins:
    with path.open("rb") as file:
        return Pins.model_validate(tomllib.load(file))


class HashMismatchError(ValueError):
    """A downloaded file whose SHA-256 isn't the one pinned."""


def fetched(pin: Pin, folder: Path = DOWNLOADS) -> Path:
    """The pinned file, downloaded into `folder` unless it is there already, and checked by its
    SHA-256 either way. Raises `HashMismatchError`, and keeps no file that fails."""
    path = folder / pin.file_name
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(path.suffix + ".part")
        with urllib.request.urlopen(pin.url, timeout=120) as response, part.open("wb") as out:
            shutil.copyfileobj(response, out)
        part.replace(path)
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != pin.sha256:
        path.unlink()
        raise HashMismatchError(f"{pin.file_name}: SHA-256 {found}, where {pin.sha256} is pinned")
    return path


def app_zip(root: Path = ROOT) -> bytes:
    """The app's source, data and vocabulary at their repository paths, with fixed dates, in
    name order, so the same files give the same bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(_app_files(root)):
            entry = zipfile.ZipInfo(path.relative_to(root).as_posix(), ZIP_TIME)
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, path.read_bytes())
    return out.getvalue()


def _app_files(root: Path) -> Iterator[Path]:
    for name in APP:
        path = root / name
        if path.is_file():
            yield path
            continue
        for found in path.rglob("*"):
            parts = found.relative_to(path).parts
            source = name != SOURCE or found.suffix == ".py"
            if found.is_file() and source and "__pycache__" not in parts:
                yield found


def build(public: Path = PUBLIC, downloads: Path = DOWNLOADS, pins: Pins | None = None) -> Path:
    """Write the engine into `public`, the app's static files, replacing what it held, and return
    the engine's folder."""
    pins = pins or read_pins()
    shutil.rmtree(public, ignore_errors=True)
    engine = public / "engine"
    runtime = engine / "pyodide" / pins.pyodide.version
    runtime.mkdir(parents=True)
    with tarfile.open(fetched(pins.pyodide, downloads), "r:bz2") as release:
        for name in pins.pyodide.files:
            member = release.extractfile(f"pyodide/{name}")
            if member is None:
                raise ValueError(f"the release has no file {name}")
            (runtime / name).write_bytes(member.read())
    for pin in pins.packages:
        shutil.copyfile(fetched(pin, downloads), runtime / pin.file_name)
    wheels = engine / "wheels"
    wheels.mkdir()
    for pin in pins.wheels:
        shutil.copyfile(fetched(pin, downloads), wheels / pin.file_name)
    (engine / "app.zip").write_bytes(app_zip())
    for path in WORKER.iterdir():
        shutil.copyfile(path, engine / path.name)
    manifest = {
        "pyodide": f"pyodide/{pins.pyodide.version}/",
        "packages": [pin.name for pin in pins.packages],
        "wheels": [f"wheels/{pin.file_name}" for pin in pins.wheels],
        "app": "app.zip",
        "bytes": {
            "runtime": sum((runtime / name).stat().st_size for name in pins.pyodide.files),
            "packages": sum((runtime / pin.file_name).stat().st_size for pin in pins.packages),
            "wheels": sum((wheels / pin.file_name).stat().st_size for pin in pins.wheels),
            "app": (engine / "app.zip").stat().st_size,
        },
    }
    (engine / "engine.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    check_sizes(engine)
    return engine


def check_sizes(engine: Path) -> None:
    """Raise `ValueError` when the engine's largest file is `MAX_FILE_BYTES` or more."""
    largest = max(
        (path for path in engine.rglob("*") if path.is_file()), key=lambda path: path.stat().st_size
    )
    size = largest.stat().st_size
    if size >= MAX_FILE_BYTES:
        raise ValueError(
            f"{largest.relative_to(engine).as_posix()} is {size:,} bytes, where a file must stay "
            f"under {MAX_FILE_BYTES:,}: see the website plan's section 10"
        )


def agent_instructions(preamble: str, skill: str, vocabulary: str) -> str:
    """What the chat's agent is told: the chat's own preamble, the named sections of the skill and
    the whole vocabulary. Raises `ValueError` for a section the skill no longer has."""
    _, *parts = re.split(r"^## (.+)\n", skill, flags=re.MULTILINE)
    sections = dict(zip(parts[::2], parts[1::2], strict=True))
    missing = [title for title in SKILL_SECTIONS if title not in sections]
    if missing:
        raise ValueError(f"SKILL.md has no section {', '.join(missing)}, which the chat takes")
    taken = [f"## {title}\n{sections[title]}" for title in SKILL_SECTIONS]
    return "\n\n".join(text.strip() for text in (preamble, *taken, vocabulary)) + "\n"


def agent_tools() -> list[dict[str, Any]]:
    """The definitions of the agent's tools that are the MCP server's, as it gives them but for the
    arguments the page puts in itself."""
    with tempfile.TemporaryDirectory() as folder:
        served = asyncio.run(build_server(SessionStore(Path(folder))).list_tools())
    tools = {tool.name: tool for tool in served}
    found: list[dict[str, Any]] = []
    for name in AGENT_TOOLS:
        schema = json.loads(json.dumps(tools[name].input_schema))
        for argument in PAGE_ARGUMENTS:
            schema["properties"].pop(argument, None)
        schema["required"] = [
            argument for argument in schema.get("required", []) if argument in schema["properties"]
        ]
        found.append({"name": name, "description": tools[name].description, "schema": schema})
    return found


def agent() -> dict[str, Any]:
    """`agent.json`: the agent's instructions and its tools' definitions."""
    texts = [path.read_text(encoding="utf-8") for path in (PREAMBLE, SKILL, VOCABULARY)]
    return {"instructions": agent_instructions(*texts), "tools": agent_tools()}


# The check's song: General MIDI, 4/4 at 140 BPM and 480 PPQ, a form of intro, verse, chorus, verse,
# chorus and breakdown, 76 bars, repeated. Its timing is pushed off the grid by a fixed pattern,
# so it needs no randomness and every build writes the same bytes.
KICK, SNARE, HAT, RIDE, CRASH = 36, 38, 42, 51, 49
TOMS = (50, 48, 47)
SONG_PPQ = 480
SONG_BPM = 140
FORM = (("intro", 4), ("verse", 16), ("chorus", 16), ("verse", 16), ("chorus", 16), ("drop", 8))
SOFT, NORMAL, ACCENT = 35, 96, 120


def _bar_hits(kind: str, bar: int, last: bool) -> list[tuple[int, int, int]]:
    """One bar's `(tick in the bar, pitch, velocity)`: its groove, and a tom fill over its last
    two beats when it ends a section."""
    beat, sixteenth = SONG_PPQ, SONG_PPQ // 4
    hits: list[tuple[int, int, int]] = []
    if kind == "chorus":
        hits += [(n * beat, RIDE, NORMAL) for n in range(4)]
        hits += [(n * sixteenth, KICK, NORMAL - 6 * (n % 2)) for n in range(16)]
        hits += [(beat, SNARE, ACCENT), (3 * beat, SNARE, ACCENT)]
    elif kind == "drop":
        hits += [(n * beat, RIDE, NORMAL) for n in range(4)]
        hits += [(0, KICK, ACCENT), (2 * beat, SNARE, ACCENT)]
    else:
        hits += [(n * beat // 2, HAT, NORMAL - 8 * (n % 2)) for n in range(8)]
        hits += [(0, KICK, NORMAL), (2 * beat, KICK, NORMAL)]
        hits += [(beat, SNARE, NORMAL), (3 * beat, SNARE, NORMAL)]
        if kind == "verse":
            hits.append((beat + 3 * sixteenth, SNARE, SOFT))
    if bar % 4 == 0 and kind != "intro":
        hits.append((0, CRASH, ACCENT))
    if last:
        hits = [hit for hit in hits if hit[0] < 2 * beat]
        hits += [(2 * beat + n * sixteenth, TOMS[n // 3 % 3], NORMAL) for n in range(8)]
    return hits


def built_song(repeats: int = 4) -> bytes:
    """The check's song as a MIDI file: the form `repeats` times, 304 bars by default."""
    bar_ticks = 4 * SONG_PPQ
    notes: list[tuple[int, int, int]] = []
    bar = 0
    for _ in range(repeats):
        for kind, bars in FORM:
            for number in range(bars):
                start = (bar + number) * bar_ticks
                hits = _bar_hits(kind, number, number == bars - 1)
                notes += [(start + tick, pitch, velocity) for tick, pitch, velocity in hits]
            bar += bars
    events: list[tuple[int, int, mido.Message]] = []
    for index, (tick, pitch, velocity) in enumerate(sorted(notes)):
        at = max(0, tick + (index * 7) % 9 - 4)
        events.append((at, 1, mido.Message("note_on", note=pitch, velocity=velocity, channel=9)))
        events.append((at + 30, 0, mido.Message("note_off", note=pitch, channel=9)))
    events.sort(key=lambda event: (event[0], event[1]))
    track = mido.MidiTrack(
        [
            mido.MetaMessage("track_name", name="Drums"),
            mido.MetaMessage("set_tempo", tempo=round(60_000_000 / SONG_BPM)),
            mido.MetaMessage("time_signature", numerator=4, denominator=4),
        ]
    )
    now = 0
    for tick, _, message in events:
        message.time = tick - now
        track.append(message)
        now = tick
    midi = mido.MidiFile(type=0, ticks_per_beat=SONG_PPQ)
    midi.tracks.append(track)
    out = io.BytesIO()
    midi.save(file=out)
    return out.getvalue()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the engine the site's app serves.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "build", help="download and check Pyodide and the wheels, write the engine and the agent"
    )
    parser.parse_args(argv)
    try:
        engine = build()
        SONG.write_bytes(built_song())
        AGENT.write_text(json.dumps(agent(), indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(json.loads((engine / "engine.json").read_text(encoding="utf-8"))["bytes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
