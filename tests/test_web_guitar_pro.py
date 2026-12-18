"""The Guitar Pro tab's two calls, run natively on songs built in code: the tracks with their first
guesses, the questions and refusals by track, a list of changes that stays short, and a zip of the
converter's own files with clean, numbered names (ADRs 0189 to 0191)."""

import json
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

from gp_files import bar, beat, drum, note, song, techniques_song, track
from human_o_matic.guitarpro.gpif import SCORE, ZIP_TIME, Song, write_gp
from human_o_matic.guitarpro.guitars import guitars
from human_o_matic.guitarpro.to_midi import Drums, to_midi
from human_o_matic.maps.loader import find_kit
from human_o_matic.web.guitar_pro import MAX_LISTED, MAX_RUNS, MAX_STEM, MAX_WHAT
from human_o_matic.web.worker import Worker
from test_gp_file import score, zipped
from test_service import Json
from test_web_worker import ask, files_in

SONG = "My Song (v2).gp"
ODIN = {"instrument": "odin-iii"}
PLAIN = {"instrument": "plain"}
GM = {"instrument": "gm/default"}
GUITAR = (40, 45, 50, 55, 59, 64)


@pytest.fixture
def worker(tmp_path: Path) -> Worker:
    return Worker(tmp_path / "worker")


def converted(worker: Worker, read: Song | bytes, **choices: Any) -> Json:
    """The reply for `t<index>=choice`, by its track."""
    data = read if isinstance(read, bytes) else write_gp(read)
    return ask(worker, "gp_to_midi", data, name=SONG, choices=by_index(choices))


def by_index(choices: dict[str, Any]) -> dict[str, Any]:
    return {key.removeprefix("t"): choice for key, choice in choices.items()}


def zip_of(worker: Worker, read: Song, **choices: Any) -> bytes:
    args = {"name": SONG, "choices": by_index(choices), "download": True}
    out = worker.handle(json.dumps({"call": "gp_to_midi", "args": args}), write_gp(read))
    assert isinstance(out, bytes)
    return out


def named(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(BytesIO(data)) as archive:
        assert len(set(archive.namelist())) == len(archive.namelist())
        assert {(i.date_time, i.compress_type) for i in archive.infolist()} == {(ZIP_TIME, 0)}
        return {name: archive.read(name) for name in archive.namelist()}


def playing(*names: str, instrument: str = "electricGuitar", fret: int = 2) -> Song:
    tracks = (track(n, instrument, GUITAR, (bar(beat("Whole", note(2, fret))),)) for n in names)
    return song(*tracks)


def test_each_track_is_named_with_a_first_guess(worker: Worker) -> None:
    kinds = ("electricGuitar", "steelGuitar", "electricBass", "leadSynthesizer", "drumKit")
    data = write_gp(song(*(track(f"<b>{kind}", kind, GUITAR, (bar(),)) for kind in kinds)))

    reply = ask(worker, "gp_tracks", data, name=SONG)

    assert reply["file"] == SONG
    assert [each["name"] for each in reply["tracks"]] == [f"<b>{kind}" for kind in kinds]
    assert [each["guess"] for each in reply["tracks"]] == [
        *("odin-iii", "odin-iii", "plain", "plain"),
        None,
    ]
    assert [each["drums"] for each in reply["tracks"]] == [False] * 4 + [True]
    assert reply["guitars"] == [{"id": "odin-iii", "name": "Odin III"}]
    assert files_in(worker) == []


def test_the_zip_holds_the_converter_s_files_and_is_the_same_each_time(worker: Worker) -> None:
    read = techniques_song()
    choices = {"t0": ODIN, "t1": {"instrument": "guitar-pro"}}

    reply = converted(worker, read, **choices)
    data = zip_of(worker, read, **choices)

    assert (reply["files"], reply["decisions"], reply["refused"]) == (2, [], [])
    made = to_midi(read, {0: guitars()["odin-iii"], 1: Drums(kit=find_kit("guitar-pro"))})
    files = named(data)
    assert list(files.values()) == [made.files[0], made.files[1]]
    assert [name.rsplit("-", 1)[1] for name in files] == ["Odin III.mid", "Guitar Pro.mid"]
    assert data == zip_of(worker, read, **choices)
    assert files_in(worker) == []


def test_only_the_chosen_tracks_are_in_the_zip(worker: Worker) -> None:
    files = named(zip_of(worker, playing("One", "Two", "Three"), t2=ODIN, t0=PLAIN))
    assert list(files) == ["One-Plain MIDI.mid", "Three-Odin III.mid"]


def test_the_zip_s_names_are_clean_and_numbered_when_they_repeat(worker: Worker) -> None:
    names = ("../../Läd  <1>", "läd 1", "Läd 1", "/:*?", "x" * 300, "Läd 1-Plain MIDI 2")
    files = list(named(zip_of(worker, playing(*names), **{f"t{i}": PLAIN for i in range(6)})))
    assert files == [
        "Läd 1-Plain MIDI.mid",
        "läd 1-Plain MIDI 2.mid",
        "Läd 1-Plain MIDI 3.mid",
        "Track 4-Plain MIDI.mid",
        f"{'x' * MAX_STEM}-Plain MIDI.mid",
        "Läd 1-Plain MIDI 2-Plain MIDI.mid",
    ]


def test_a_kit_of_a_library_with_several_is_named_with_both(worker: Worker) -> None:
    read = song(track("Kit", "drumKit", (0,) * 6, (bar(beat("Whole", drum(36))),)))
    for ref in ("gm", "sleep-token-ii/default"):
        (name,) = named(zip_of(worker, read, t0={"instrument": ref}))
        kit = find_kit(ref)
        assert name.startswith(f"Kit-{kit.library.name}")
        assert (kit.spec.name in name) == (len(kit.library.kits) > 1)


def test_drum_questions_come_by_track_and_hold_the_zip_back_until_answered(worker: Worker) -> None:
    hits = beat("Half", drum(30)), beat("Half", drum(97))
    kit = track("Kit", "drumKit", (0,) * 6, (bar(*hits),))
    read = song(*playing("Lead").tracks, kit, kit)
    answers = {"unmapped": {"30": "drop"}, "substitutions": {"crash.1.choke": "crash.1.hit"}}

    asked = converted(worker, read, t0=PLAIN, t1=GM, t2={**GM, **answers})
    args = {"name": SONG, "choices": {"1": GM}, "download": True}
    waiting = worker.handle(json.dumps({"call": "gp_to_midi", "args": args}), write_gp(read))
    done = converted(worker, read, t0=PLAIN, t1={**GM, **answers}, t2={**GM, **answers})

    (one,) = asked["decisions"]
    assert one["track"] == 1
    assert [request["kind"] for request in one["requests"]] == ["unmapped_notes", "conversion"]
    assert one["requests"][0]["answer_with"] == ["unmapped"]
    assert isinstance(waiting, str)
    assert json.loads(waiting)["decisions"] == asked["decisions"]
    assert (done["decisions"], done["files"]) == ([], 3)
    assert {"track": 1, "what": "Drum sound 30 is left out", "bars": [[0, 1]], "more": 0} in done[
        "changes"
    ]


def test_a_note_out_of_a_guitar_s_range_names_its_track(worker: Worker) -> None:
    low = playing("Low", fret=0).tracks[0]
    deep = bar(beat("Whole", note(0, 0, (20,))))
    low = low.model_copy(update={"staves": (low.staves[0].model_copy(update={"bars": (deep,)}),)})
    read = song(*playing("Lead").tracks, low)

    reply = converted(worker, read, t0=ODIN, t1=ODIN)
    again = converted(worker, read, t0=ODIN, t1=PLAIN)

    (refused,) = reply["refused"]
    assert refused["track"] == 1
    assert refused["why"].startswith("Odin III can't play a note in bar 1 of Low")
    assert (again["refused"], again["files"]) == ([], 2)


@pytest.mark.parametrize("where", ["top", "track"])
def test_the_list_of_changes_stays_short_and_counts_them_all(worker: Worker, where: str) -> None:
    unknown = 500
    names = "".join(f"<New{i}{'x' * 200 * (i == 0)} />" for i in range(unknown))
    data = zipped(score(**{where: names}))

    reply = converted(worker, data, t0=PLAIN)

    assert reply["count"] == unknown
    assert len(reply["changes"]) == MAX_LISTED
    assert len(json.dumps(reply)) < 10_000
    assert len(reply["changes"][0]["what"]) == MAX_WHAT
    assert {each["track"] for each in reply["changes"]} == {None if where == "top" else 0}


def test_a_change_gives_its_first_runs_of_bars_and_counts_the_rest(worker: Worker) -> None:
    wah, rest = bar(beat("Whole", note(2, 2), wah="Open")), bar(beat("Whole"))
    bars = (wah, wah, rest) * (MAX_RUNS + 2)
    reply = converted(worker, song(track("Lead", "electricGuitar", GUITAR, bars)), t0=PLAIN)

    (change,) = reply["changes"]
    assert change["bars"] == [[3 * run, 2] for run in range(MAX_RUNS)]
    assert change["more"] == 4


def test_what_a_skipped_track_holds_is_not_listed(worker: Worker) -> None:
    wah = bar(beat("Whole", note(2, 2), wah="Open"))
    read = song(*(track(name, "electricGuitar", GUITAR, (wah,)) for name in ("One", "Two")))
    with zipfile.ZipFile(BytesIO(write_gp(read))) as archive:
        xml = archive.read(SCORE).replace(b"</Track>", b"<New /></Track>")

    reply = converted(worker, zipped(xml), t1=PLAIN)

    changes = [(each["track"], each["what"]) for each in reply["changes"]]
    assert changes == [(1, "A wah isn't played"), (1, "Not read from the file: New")]
    assert reply["count"] == 2


@pytest.mark.parametrize(
    ("choices", "message"),
    [
        ({}, "choose an instrument for at least one track"),
        ({"0": {"instrument": "nope"}}, "instrument: no library 'nope'"),
        ({"0": GM}, "aren't both drums"),
        ({"9": PLAIN}, "has no track 10"),
        ({"0": {**PLAIN, "from_map": "gm"}}, "Extra inputs"),
        ({"one": PLAIN}, "choices.one"),
    ],
)
def test_a_choice_it_can_t_take_is_an_error(worker: Worker, choices: Json, message: str) -> None:
    reply = ask(worker, "gp_to_midi", write_gp(playing("Lead")), name=SONG, choices=choices)
    assert list(reply) == ["error"]
    assert message in reply["error"]


@pytest.mark.parametrize("call", ["gp_tracks", "gp_to_midi"])
def test_a_file_that_isn_t_a_guitar_pro_song_is_refused_by_name(worker: Worker, call: str) -> None:
    args = {"choices": {"0": PLAIN}} if call == "gp_to_midi" else {}
    for data in (b"", b"MThd\x00\x00", zipped("<GPIF>")):
        reply = ask(worker, call, data, name=SONG, **args)
        assert reply["error"].startswith(f"{SONG}: ")
