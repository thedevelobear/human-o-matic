"""The engine's build without the network and its file sizes, and the fixed hashes: the calls of
`tests/web/flow.json` on the check song, built in code, download the file whose SHA-256 the flow
holds, its remap's calls the file the remap tool writes, and the Guitar Pro tab's calls their zips
and, from rows of the check song, a `.gp`, as they must under Pyodide in Node (ADRs 0100, 0131 and
0190). The headers each file is served with
are tested by `tests/web/app.test.mjs`."""

import hashlib
import io
import json
import tarfile
import tomllib
import zipfile
from pathlib import Path
from typing import Any

import pytest

from build_site import (
    FLOW,
    MAX_FILE_BYTES,
    ROOT,
    SONG,
    HashMismatchError,
    Pin,
    Pins,
    app_zip,
    build,
    built_song,
    check_sizes,
    fetched,
    read_pins,
)
from human_o_matic.midi.io import parse_midi
from human_o_matic.service import Tools
from human_o_matic.session import SessionStore
from human_o_matic.web.worker import Worker

WITH_A_FILE = ("open_session", "remap", "gp_tracks", "gp_to_midi")


def run_flow(worker: Worker, flow: dict[str, Any], song: bytes) -> bytes:
    """The download the flow's calls give, each other reply checked for an error. A `midi_to_gp`
    sends the song once for each row, whose `$size` is the song's."""
    session: str | None = None
    for step in flow["calls"]:
        given = json.dumps(step["args"]).replace('"$session"', json.dumps(session))
        args = json.loads(given.replace('"$size"', str(len(song))))
        request = json.dumps({"call": step["call"], "args": args})
        rows = len(args.get("rows", ()))
        data = song * rows if rows else song if step["call"] in WITH_A_FILE else None
        out = worker.handle(request, data)
        if isinstance(out, bytes):
            return out
        reply = json.loads(out)
        assert "error" not in reply, (step["call"], reply)
        session = reply.get("session_id", session)
    raise AssertionError("the flow downloads nothing")


def test_the_flow_downloads_the_file_of_the_fixed_sha256(tmp_path: Path) -> None:
    flow = json.loads(FLOW.read_text(encoding="utf-8"))

    data = run_flow(Worker(tmp_path), flow, built_song())

    assert hashlib.sha256(data).hexdigest() == flow["sha256"]


def test_the_remap_flow_downloads_the_remap_tool_s_file_of_the_fixed_sha256(
    tmp_path: Path,
) -> None:
    remap = json.loads(FLOW.read_text(encoding="utf-8"))["remap"]
    *_, last = remap["calls"]
    args = {key: value for key, value in last["args"].items() if key not in ("name", "download")}
    song = tmp_path / SONG.name
    song.write_bytes(built_song())
    output = tmp_path / "remapped.mid"

    data = run_flow(Worker(tmp_path / "worker"), remap, built_song())
    Tools(SessionStore(tmp_path / "sessions")).remap(str(song), output_path=str(output), **args)

    assert hashlib.sha256(data).hexdigest() == remap["sha256"]
    assert output.read_bytes() == data


def test_the_guitar_pro_flows_download_the_zips_of_the_fixed_sha256(tmp_path: Path) -> None:
    gp = json.loads(FLOW.read_text(encoding="utf-8"))["gp"]
    song = (ROOT / gp["song"]).read_bytes()

    for flow in gp["flows"]:
        data = run_flow(Worker(tmp_path), flow, song)
        assert hashlib.sha256(data).hexdigest() == flow["sha256"]


def test_the_midi_to_gp_flow_downloads_the_gp_of_the_fixed_sha256(tmp_path: Path) -> None:
    flow = json.loads(FLOW.read_text(encoding="utf-8"))["to_gp"]

    data = run_flow(Worker(tmp_path), flow, built_song())

    assert hashlib.sha256(data).hexdigest() == flow["sha256"]


def test_the_check_song_is_304_bars_built_the_same_every_time() -> None:
    song = built_song()

    assert song == built_song()
    assert len(parse_midi(song).notes) == 4956
    assert len(parse_midi(built_song(1)).notes) * 4 == 4956


def test_every_pinned_wheel_but_pyodide_s_own_is_at_uv_lock_s_version() -> None:
    with (ROOT / "uv.lock").open("rb") as file:
        locked = {package["name"]: package["version"] for package in tomllib.load(file)["package"]}
    pins = read_pins()

    assert {pin.name: pin.version for pin in pins.wheels} == {
        name: locked[name]
        for name in (
            "pydantic-core",
            "pydantic",
            "annotated-types",
            "typing-extensions",
            "typing-inspection",
            "mido",
            "packaging",
        )
    }
    assert [pin.name for pin in pins.packages] == ["numpy"]
    assert all(
        pin.url.startswith("https://") for pin in (pins.pyodide, *pins.packages, *pins.wheels)
    )
    assert all(len(pin.sha256) == 64 for pin in (pins.pyodide, *pins.packages, *pins.wheels))


def test_a_download_is_kept_only_when_its_sha256_is_the_one_pinned(tmp_path: Path) -> None:
    source = tmp_path / "wheel.whl"
    source.write_bytes(b"the wheel")
    good = Pin(
        name="wheel",
        version="1",
        url=source.as_uri(),
        sha256=hashlib.sha256(b"the wheel").hexdigest(),
    )
    bad = good.model_copy(update={"sha256": "0" * 64})

    assert fetched(good, tmp_path / "downloads").read_bytes() == b"the wheel"
    (tmp_path / "downloads" / "wheel.whl").unlink()
    with pytest.raises(HashMismatchError, match="where 0000"):
        fetched(bad, tmp_path / "downloads")
    assert list((tmp_path / "downloads").iterdir()) == []


def test_the_app_zip_holds_the_source_data_and_vocabulary_at_their_paths() -> None:
    data = app_zip()
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()

    assert data == app_zip()
    assert "src/human_o_matic/web/worker.py" in names
    assert "src/human_o_matic/service.py" in names
    assert "data/vocabulary.toml" in names
    assert "data/styles/tight.toml" in names
    # drumverter's licence notice ships with the maps built from its (ADR 0137).
    assert "data/maps/NOTICE.md" in names
    # The Groove MIDI Dataset's credit ships with the styles fitted on it (ADR 0147).
    assert "data/styles/NOTICE.md" in names
    assert "skills/human-o-matic/references/vocabulary.md" in names
    assert not [name for name in names if "__pycache__" in name or "/static/" in name]
    assert not [name for name in names if name.startswith(("private", "tests", "tools"))]
    assert not [name for name in names if name.endswith(".html")]
    source = [name for name in names if name.startswith("src/")]
    assert source == [name for name in source if name.endswith(".py")]


def test_the_app_zip_takes_only_python_from_the_source_tree(tmp_path: Path) -> None:
    # A page, a design file or any other file left beside the source never ships in the zip.
    package = tmp_path / "src" / "human_o_matic"
    for name in ("service.py", "web/worker.py", "web/example.html", "web/pages/page.html"):
        (package / name).parent.mkdir(parents=True, exist_ok=True)
        (package / name).write_text("", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "vocabulary.toml").write_text("", encoding="utf-8")

    names = zipfile.ZipFile(io.BytesIO(app_zip(tmp_path))).namelist()

    assert names == [
        "data/vocabulary.toml",
        "src/human_o_matic/service.py",
        "src/human_o_matic/web/worker.py",
    ]


@pytest.fixture(scope="module")
def engine(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The engine built without the network, from small stand-ins of the pinned downloads under
    their own names."""
    folder = tmp_path_factory.mktemp("build")
    (folder / "sources").mkdir()
    pins = read_pins()

    def stand_in[P: Pin](pin: P, data: bytes) -> P:
        path = folder / "sources" / pin.file_name
        path.write_bytes(data)
        sha256 = hashlib.sha256(data).hexdigest()
        return pin.model_copy(update={"url": path.as_uri(), "sha256": sha256})

    release = io.BytesIO()
    with tarfile.open(fileobj=release, mode="w:bz2") as archive:
        for name in pins.pyodide.files:
            entry = tarfile.TarInfo(f"pyodide/{name}")
            entry.size = len(name)
            archive.addfile(entry, io.BytesIO(name.encode()))
    stand_ins = Pins(
        pyodide=stand_in(pins.pyodide, release.getvalue()),
        packages=tuple(stand_in(pin, pin.name.encode()) for pin in pins.packages),
        wheels=tuple(stand_in(pin, pin.name.encode()) for pin in pins.wheels),
    )
    old = folder / "public" / "manual" / "index.html"
    old.parent.mkdir(parents=True)
    old.write_text("what an earlier build wrote", encoding="utf-8")
    return build(folder / "public", folder / "downloads", stand_ins)


def test_the_build_writes_the_engine_alone_where_the_app_serves_it(engine: Path) -> None:
    # `site/public/` holds nothing else, whatever it held before, and the worker and its loader are
    # the repository's own, unbundled (ADR 0167).
    built = {path.relative_to(engine).as_posix() for path in engine.rglob("*") if path.is_file()}
    pins = read_pins()
    runtime = f"pyodide/{pins.pyodide.version}"

    assert [path.name for path in engine.parent.iterdir()] == ["engine"]
    assert built == {
        "app.zip",
        "engine.js",
        "engine.json",
        "worker.js",
        *(f"{runtime}/{name}" for name in pins.pyodide.files),
        *(f"{runtime}/{pin.file_name}" for pin in pins.packages),
        *(f"wheels/{pin.file_name}" for pin in pins.wheels),
    }
    for name in ("engine.js", "worker.js"):
        assert (engine / name).read_bytes() == (ROOT / "site" / "engine" / name).read_bytes()


def test_engine_json_names_each_file_the_worker_loads_and_their_sizes(engine: Path) -> None:
    manifest = json.loads((engine / "engine.json").read_text(encoding="utf-8"))
    pins = read_pins()
    runtime = engine / manifest["pyodide"]

    assert manifest["packages"] == ["numpy"]
    assert all((engine / path).is_file() for path in [*manifest["wheels"], manifest["app"]])
    assert manifest["bytes"] == {
        "runtime": sum((runtime / name).stat().st_size for name in pins.pyodide.files),
        "packages": sum((runtime / pin.file_name).stat().st_size for pin in pins.packages),
        "wheels": sum((engine / path).stat().st_size for path in manifest["wheels"]),
        "app": (engine / "app.zip").stat().st_size,
    }


def test_the_build_fails_on_a_file_of_10_mb_or_more(tmp_path: Path) -> None:
    (tmp_path / "js").mkdir()
    (tmp_path / "js" / "page.js").write_text("")
    with (tmp_path / "js" / "big.wasm").open("wb") as file:
        file.truncate(MAX_FILE_BYTES - 1)

    check_sizes(tmp_path)
    with (tmp_path / "js" / "big.wasm").open("wb") as file:
        file.truncate(MAX_FILE_BYTES)
    with pytest.raises(ValueError, match=r"js/big.wasm is 10,000,000 bytes, where a file must"):
        check_sizes(tmp_path)
