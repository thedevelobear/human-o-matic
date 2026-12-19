"""The Guitar Pro tab's calls, run natively on songs built in code: the tracks with their first
guesses, the questions and refusals by track, a list of changes that stays short, and a zip of the
converter's own files with clean, numbered names (ADRs 0189 to 0191), and for its other form, what
plays a row in which tunings, and MIDI files as the converter's own `.gp`, asked about and refused
by row, each file within the browser's limits."""

import json
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest

from gp_files import bar, beat, drum, note, song, techniques_song, track
from human_o_matic.guitarpro.from_midi import MAX_ROWS, Row, Strings, from_midi
from human_o_matic.guitarpro.gpif import SCORE, ZIP_TIME, Song, read_gp, write_gp
from human_o_matic.guitarpro.guitars import bass, guitars
from human_o_matic.guitarpro.to_midi import Drums, to_midi
from human_o_matic.maps.loader import find_kit
from human_o_matic.midi.io import parse_midi
from human_o_matic.web.guitar_pro import MAX_LISTED, MAX_RUNS, MAX_STEM, MAX_WHAT
from human_o_matic.web.worker import MAX_BYTES, Worker
from midi_files import build, off, on, signature
from midi_files import track as midi_track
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


# The other form: MIDI files to one `.gp`.

KICK, SNARE, HAT = 36, 38, 42


def midi_file(*notes: tuple[int, float, float], channel: int = 0, ppq: int = 480) -> bytes:
    """A file of one track in 4/4: each note's pitch, and its start and end in quarter notes."""
    items: list[tuple[int, int, Any]] = [(0, 0, signature(4, 4))]
    for pitch, start, end in notes:
        items.append((round(start * ppq), 2, on(pitch, 89, channel)))
        items.append((round(end * ppq), 1, off(pitch, channel)))
    items.sort(key=lambda item: item[:2])
    return build(midi_track(*((tick, message) for tick, _, message in items)), ppq=ppq)


DRUMS = midi_file(
    *((KICK if at % 2 == 0 else SNARE, at, at + 0.1) for at in range(8)),
    *((HAT, at / 2, at / 2 + 0.1) for at in range(16)),
    channel=9,
)
LEAD = midi_file(*((52 + at, at, at + 1) for at in range(8)))
LOW = midi_file(*((28 + at, at, at + 1) for at in range(8)))


def row(name: str, data: bytes, track: str, instrument: str, **more: Any) -> dict[str, Any]:
    return {"name": name, "size": len(data), "track": track, "instrument": instrument, **more}


BAND = [
    row("drums.mid", DRUMS, "Drums", "gm"),
    row("lead.mid", LEAD, "Lead", "odin-iii", tuning="7str B Standard"),
    row("low.mid", LOW, "Bass", "bass"),
    row("keys.mid", LEAD, "Keys", "other"),
]
SENT = DRUMS + LEAD + LOW + LEAD


def written(worker: Worker, rows: list[dict[str, Any]], data: bytes, bpm: float = 120) -> bytes:
    args = {"bpm": bpm, "rows": rows, "download": True}
    out = worker.handle(json.dumps({"call": "midi_to_gp", "args": args}), data)
    assert isinstance(out, bytes), out
    return out


def test_a_row_is_played_by_a_guitar_or_the_bass_in_its_tunings_each_with_one_first(
    worker: Worker,
) -> None:
    reply = ask(worker, "gp_instruments")

    odin = guitars()["odin-iii"]
    (guitar,) = reply["guitars"]
    assert guitar == {"id": "odin-iii", "name": "Odin III", "tunings": [*odin.tunings]} | {
        "standard": odin.standard
    }
    assert reply["bass"] == {"tunings": [*bass().tunings], "standard": "4str E Standard"}
    assert odin.standard == "6str E Standard"
    assert all(each.standard in each.tunings for each in (*guitars().values(), bass()))


def test_the_gp_is_the_converter_s_own_and_the_same_each_time(worker: Worker) -> None:
    reply = ask(worker, "midi_to_gp", SENT, bpm=120, rows=BAND)
    data = written(worker, BAND, SENT)

    odin = guitars()["odin-iii"]
    made = from_midi(
        [
            Row(name="Drums", song=parse_midi(DRUMS), played=Drums(kit=find_kit("gm"))),
            Row(
                name="Lead",
                song=parse_midi(LEAD),
                played=Strings(tuning=odin.tunings["7str B Standard"], guitar=odin),
            ),
            Row(
                name="Bass",
                song=parse_midi(LOW),
                played=Strings(tuning=bass().tunings["4str E Standard"]),
            ),
            Row(name="Keys", song=parse_midi(LEAD), played="other"),
        ],
        120,
    )
    assert (reply["tracks"], reply["decisions"], reply["refused"]) == (4, [], [])
    assert made.song is not None
    assert data == write_gp(made.song)
    assert [each.name for each in read_gp(data)[0].tracks] == ["Drums", "Lead", "Bass", "Keys"]
    assert data == written(worker, BAND, SENT)
    assert files_in(worker) == []


def test_the_song_s_time_signatures_and_tempos_are_given_by_the_bar_they_are_from(
    worker: Worker,
) -> None:
    rows = [row("lead.mid", LEAD, "Lead", "other")]
    changes = {"times": {"1": [3, 4], "9": [7, 8]}, "bpms": {"2": 90.5, "9": 60}}

    reply = ask(worker, "midi_to_gp", LEAD, bpm=120, rows=rows, **changes)
    args = {"bpm": 120, "rows": rows, **changes, "download": True}
    data = worker.handle(json.dumps({"call": "midi_to_gp", "args": args}), LEAD)

    assert isinstance(data, bytes)
    song, _ = read_gp(data)
    assert [each.time for each in song.master_bars] == [(4, 4), (3, 4), (3, 4)]
    assert [(each.bar, each.bpm) for each in song.tempos] == [(0, 120), (2, 90.5)]
    # Those from after the last bar are left out, and listed for the whole song.
    assert reply["changes"] == [
        {"row": None, "what": what, "bars": [[9, 1]], "more": 0}
        for what in (
            "A tempo after the song's last bar is left out",
            "A time signature after the song's last bar is left out",
        )
    ]


def test_rows_of_one_name_are_one_track(worker: Worker) -> None:
    rows = [row("a.mid", LEAD, "Lead", "odin-iii"), row("b.mid", LOW, "Lead", "other")]

    reply = ask(worker, "midi_to_gp", LEAD + LOW, bpm=120, rows=rows)
    two = [rows[0], {**rows[0], "name": "c.mid"}]
    alike = ask(worker, "midi_to_gp", LEAD + LEAD, bpm=120, rows=two)

    assert reply == {"error": "the rows of Lead are played by different instruments or tunings"}
    assert alike["tracks"] == 1


def test_questions_and_refusals_come_by_row_and_hold_the_gp_back_until_answered(
    worker: Worker,
) -> None:
    odd = midi_file((20, 0, 0.1), (KICK, 1, 1.1), channel=9)
    loose = midi_file((SNARE, 0, 0.1), (SNARE, 0.3, 0.4), channel=9)
    deep = midi_file((40, 0, 1))
    rows = [
        row("lead.mid", LEAD, "Lead", "odin-iii"),
        row("odd.mid", odd, "Kit", "gm"),
        row("loose.mid", loose, "Loose", "gm"),
        row("deep.mid", deep, "Deep", "odin-iii"),
    ]
    data = LEAD + odd + loose + deep
    args = {"bpm": 120, "rows": rows, "download": True}

    asked = ask(worker, "midi_to_gp", data, bpm=120, rows=rows)
    waiting = worker.handle(json.dumps({"call": "midi_to_gp", "args": args}), data)
    rows[1] |= {"unmapped": {"20": "drop"}}
    rows[2] |= {"grids": {"0,0": "16th"}}
    rows[3] |= {"tuning": "8str Double Drop E"}
    done = ask(worker, "midi_to_gp", data, bpm=120, rows=rows)

    kinds = [(each["row"], [r["kind"] for r in each["requests"]]) for each in asked["decisions"]]
    assert kinds == [(1, ["unmapped_notes"]), (2, ["ambiguous_bars"])]
    (refused,) = asked["refused"]
    assert refused["row"] == 3
    assert refused["why"] == "a note in bar 1 is out of reach of every string of Deep"
    assert asked["tracks"] == 0
    assert isinstance(waiting, str)
    assert json.loads(waiting)["decisions"] == asked["decisions"]
    assert (done["decisions"], done["refused"], done["tracks"]) == ([], [], 4)
    assert {"row": 1, "what": "Drum sound 20 is left out", "bars": [[0, 1]], "more": 0} in done[
        "changes"
    ]
    assert written(worker, rows, data) == written(worker, rows, data)


def test_each_file_keeps_the_browser_s_limits_and_is_named_when_it_can_t_be_read(
    worker: Worker,
) -> None:
    big = DRUMS + bytes(MAX_BYTES)
    for name, data, message in [
        ("big.mid", big, "big.mid is 512 KB; the page reads MIDI files up to 512 KB"),
        ("text.mid", b"hello", "text.mid isn't a MIDI file"),
    ]:
        rows = [row("lead.mid", LEAD, "Lead", "other"), row(name, data, "Two", "other")]
        reply = ask(worker, "midi_to_gp", LEAD + data, bpm=120, rows=rows)
        assert reply["error"].startswith(message)
    assert files_in(worker) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"size": len(LEAD) + 1}, "rows: their sizes don't add up to the files sent"),
        ({"instrument": "nope"}, "row 1's instrument: no library 'nope'"),
        ({"tuning": "12str"}, "row 1's tuning: Odin III has no tuning '12str'"),
        ({"instrument": "bass", "tuning": "6str E Standard"}, "the bass has no tuning"),
        ({"track": " "}, "row 1 has no track name"),
        ({"name": ""}, "rows.0.name"),
        ({"grids": {"0": "16th"}}, "rows.0.grids"),
        ({"from_map": "gm"}, "Extra inputs"),
    ],
)
def test_a_row_it_can_t_take_is_an_error(
    worker: Worker, change: dict[str, Any], message: str
) -> None:
    rows = [{**row("lead.mid", LEAD, "Lead", "odin-iii"), **change}]
    reply = ask(worker, "midi_to_gp", LEAD, bpm=120, rows=rows)
    assert list(reply) == ["error"]
    assert message in reply["error"]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"bpm": 120, "rows": []}, "rows: List should have at least 1 item"),
        ({"bpm": 120, "rows": [row("a", b"", "A", "other")] * (MAX_ROWS + 1)}, "at most 32"),
        ({"bpm": 2, "rows": [row("a", LEAD, "A", "other")]}, "the tempo is 2 BPM"),
        ({"rows": [row("a", LEAD, "A", "other")]}, "bpm: Missing required argument"),
        ({"times": {"1": [33, 4]}}, "bar 2's time signature, 33/4, isn't one Guitar Pro takes"),
        ({"times": {"1": [4, 3]}}, "bar 2's time signature, 4/3, isn't one Guitar Pro takes"),
        ({"times": {"1": [4]}}, "times.1.1: Field required"),
        ({"times": {"one": [4, 4]}}, "times.one: Input should be a valid integer"),
        ({"times": {"-1": [4, 4]}}, "a change from bar 0 is outside bars 1 to 10,000"),
        (
            {"times": {str(bar): [4, 4] for bar in range(65)}},
            "times: Dictionary should have at most 64",
        ),
        ({"bpms": {"0": 90}}, "bar 1's tempo is the song's BPM"),
        ({"bpms": {"1": 1001}}, "bar 2's tempo is 1001 BPM, outside 3.577 to 1000"),
        ({"bpms": {"1": "fast"}}, "bpms.1: Input should be a valid number"),
        ({"bpms": {"10000": 90}}, "a change from bar 10,001 is outside bars 1 to 10,000"),
        (
            {
                "times": {str(bar): [4, 4] for bar in range(40)},
                "bpms": {str(bar): 90 for bar in range(1, 26)},
            },
            "a song takes up to 64 time signature and tempo changes",
        ),
    ],
)
def test_a_song_it_can_t_take_is_an_error(
    worker: Worker, args: dict[str, Any], message: str
) -> None:
    if "times" in args or "bpms" in args:
        args = {"bpm": 120, "rows": [row("a", LEAD, "A", "other")], **args}
    reply = ask(worker, "midi_to_gp", LEAD if args.get("rows") else b"", **args)
    assert list(reply) == ["error"]
    assert message in reply["error"]
