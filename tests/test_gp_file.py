"""Reading and writing `.gp` files: what is kept, what is reported, what is refused, and what is
written. The songs are built in code, and the reader is also given XML written by hand, since a
file this app both writes and reads proves only that the two halves agree."""

import contextlib
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.etree import ElementTree
from xml.etree.ElementTree import Element

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import BaseModel

from gp_files import (
    BASS,
    DRUM_KIT,
    DRUM_TECHNIQUES,
    GUITAR,
    bar,
    beat,
    blank_song,
    drum,
    note,
    song,
    techniques_song,
    track,
    what_it_says,
)
from human_o_matic.guitarpro import gpif
from human_o_matic.guitarpro.gpif import (
    MAX_EVENTS,
    MAX_TRACKS,
    MAX_UNZIPPED,
    MAX_X_PROPERTIES,
    MAX_ZIPPED,
    SCORE,
    Bar,
    Beat,
    Curve,
    Fermata,
    GpFileError,
    MasterBar,
    Note,
    Rhythm,
    Section,
    Song,
    Staff,
    Tempo,
    Track,
    Unread,
    read_gp,
    write_gp,
)
from human_o_matic.maps.loader import built_in_maps

# A score written by hand: a guitar with one note and a rest, in one bar.
NOTE = """<Note id="0"><Properties>
  <Property name="String"><String>0</String></Property>
  <Property name="Fret"><Fret>3</Fret></Property>
  <Property name="Midi"><Number>43</Number></Property>
</Properties></Note>"""
BEATS = """<Beat id="0"><Dynamic>MF</Dynamic><Rhythm ref="0" /><Notes>0</Notes></Beat>
<Beat id="1"><Dynamic>MF</Dynamic><Rhythm ref="0" /></Beat>"""
BAR = '<Bar id="0"><Clef>G2</Clef><Voices>0 -1 -1 -1</Voices></Bar>'
MASTER_BAR = "<MasterBar><Time>4/4</Time><Bars>0</Bars></MasterBar>"


def score(
    *,
    top: str = "",
    tempo: str = "<Value>120 2</Value>",
    track: str = "",
    staff: str = "",
    master_bars: str = MASTER_BAR,
    bars: str = BAR,
    voices: str = '<Voice id="0"><Beats>0 1</Beats></Voice>',
    beats: str = BEATS,
    notes: str = NOTE,
    rhythms: str = '<Rhythm id="0"><NoteValue>Half</NoteValue></Rhythm>',
) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<GPIF><GPVersion>7</GPVersion>{top}
<MasterTrack><Tracks>0</Tracks><Automations><Automation>
  <Type>Tempo</Type><Linear>false</Linear><Bar>0</Bar><Position>0</Position>
  <Visible>true</Visible>{tempo}
</Automation></Automations></MasterTrack>
<Tracks><Track id="0"><Name><![CDATA[Lead]]></Name>{track}
  <InstrumentSet><Type>electricGuitar</Type></InstrumentSet>
  <Transpose><Chromatic>0</Chromatic><Octave>-1</Octave></Transpose>
  <Staves><Staff><Properties>
    <Property name="Tuning"><Pitches>40 45 50 55 59 64</Pitches></Property>{staff}
  </Properties></Staff></Staves>
</Track></Tracks>
<MasterBars>{master_bars}</MasterBars><Bars>{bars}</Bars><Voices>{voices}</Voices>
<Beats>{beats}</Beats><Notes>{notes}</Notes><Rhythms>{rhythms}</Rhythms></GPIF>"""


def zipped(
    xml: str | bytes, *others: str, method: int = zipfile.ZIP_DEFLATED, name: str = SCORE
) -> bytes:
    out = BytesIO()
    with zipfile.ZipFile(out, "w", method) as archive:
        archive.writestr(name, xml)
        for other in others:
            archive.writestr(other, b"0")
    return out.getvalue()


def written_score(data: bytes) -> Element:
    with zipfile.ZipFile(BytesIO(data)) as archive:
        return ElementTree.fromstring(archive.read(SCORE))


def only_track(read: Song) -> Track:
    (found,) = read.tracks
    return found


# What a read keeps


def test_a_score_written_by_hand_is_read() -> None:
    read, unread = read_gp(zipped(score()))
    g = Note(midi=43, string=0, fret=3)
    half = Rhythm(note_value="Half")
    beats = Beat(rhythm=half, notes=(g,), dynamic="MF"), Beat(rhythm=half, dynamic="MF")
    assert read == Song(
        tracks=(
            Track(
                name="Lead",
                instrument="electricGuitar",
                octave=-1,
                staves=(Staff(tuning=GUITAR, bars=(Bar(voices=(beats, None, None, None)),)),),
            ),
        ),
        master_bars=(MasterBar(),),
        tempos=(Tempo(bar=0, position=0, bpm=120),),
    )
    assert unread == ()


def test_tracks_are_in_the_master_track_s_order_and_staves_are_kept_apart() -> None:
    piano = track("Keys", "acousticPiano", GUITAR, (bar(beat("Whole", note(0, 3))),))
    low = Staff(tuning=BASS, bars=(bar(beat("Whole", note(1, 2, BASS)), clef="F4"),))
    piano = piano.model_copy(update={"staves": (*piano.staves, low)})
    lead = track("Lead", "electricGuitar", GUITAR, (bar(),), octave=-1)
    data = write_gp(song(lead, piano))
    assert read_gp(data)[0] == song(lead, piano)
    # Guitar Pro lists the bars in this order too, so only the names change places.
    with zipfile.ZipFile(BytesIO(data)) as archive:
        xml = archive.read(SCORE).decode()
    swapped = xml.replace('<Track id="0">', '<Track id="x">').replace(
        '<Track id="1">', '<Track id="0">'
    )
    swapped = swapped.replace('<Track id="x">', '<Track id="1">')
    with pytest.raises(GpFileError, match="staff"):
        # The keyboard's two staves now come first, and the bars still add up: three.
        read_gp(zipped(swapped.replace("<Bars>0 1 2</Bars>", "<Bars>0 1</Bars>")))
    assert [t.name for t in read_gp(zipped(swapped))[0].tracks] == ["Keys", "Lead"]


def test_a_tempo_with_no_unit_is_in_quarters() -> None:
    read, _ = read_gp(zipped(score(tempo="<Value>92.5</Value>")))
    assert read.tempos == (Tempo(bar=0, position=0, bpm=92.5, unit=2),)


def test_a_negative_fret_is_kept() -> None:
    """A real file has one, on a track tuned up after it was written."""
    xml = score(notes=NOTE.replace("<Fret>3<", "<Fret>-4<"))
    voice = only_track(read_gp(zipped(xml))[0]).staves[0].bars[0].voices[0]
    assert voice is not None
    assert voice[0].notes[0].fret == -4


def test_an_empty_text_is_kept() -> None:
    read, _ = read_gp(zipped(score(tempo="<Value>120 2</Value><Text></Text>")))
    assert read.tempos[0].text == ""
    xml = score(beats=BEATS.replace("<Notes>", "<FreeText><![CDATA[]]></FreeText><Notes>"))
    voice = only_track(read_gp(zipped(xml))[0]).staves[0].bars[0].voices[0]
    assert voice is not None
    assert voice[0].free_text == ""


def test_swing_a_pickup_bar_a_section_and_fermatas_are_read() -> None:
    """In the form alphaTab's source gives them. No file Guitar Pro saved has one."""
    marks = """<Section><Letter><![CDATA[A]]></Letter><Text><![CDATA[Verse]]></Text></Section>
    <TripletFeel>Triplet8th</TripletFeel>
    <Fermatas><Fermata><Type>Medium</Type><Length>0.5</Length><Offset>1/4</Offset></Fermata>
    </Fermatas><Bars>"""
    xml = score(master_bars=MASTER_BAR.replace("<Bars>", marks))
    read, unread = read_gp(zipped(xml.replace("<MasterTrack>", "<MasterTrack><Anacrusis />")))
    assert read.anacrusis
    assert read.master_bars == (
        MasterBar(
            section=Section(letter="A", text="Verse"),
            triplet_feel="Triplet8th",
            fermatas=(Fermata(type="Medium", length=0.5, offset="1/4"),),
        ),
    )
    assert unread == ()
    assert not read_gp(zipped(score()))[0].anacrusis


# What a read reports


@pytest.mark.parametrize(
    ("xml", "expected"),
    [
        pytest.param(score(top="<BackingTrack />"), Unread(what="BackingTrack"), id="file"),
        pytest.param(score(track="<Capo />"), Unread(what="Capo", track=0), id="track"),
        pytest.param(
            score(track="<Lyrics><Line><Text>la</Text></Line></Lyrics>"),
            Unread(what="Lyrics", track=0),
            id="lyrics",
        ),
        pytest.param(
            score(staff='<Property name="PartialCapoFret"><Fret>2</Fret></Property>'),
            Unread(what="PartialCapoFret", track=0),
            id="staff",
        ),
        pytest.param(
            score(
                track="<Automations><Automation><Type>SustainPedal</Type><Bar>3</Bar>"
                "</Automation></Automations>"
            ),
            Unread(what="Automation SustainPedal", track=0, bars=(3,)),
            id="automation",
        ),
        pytest.param(
            score(master_bars=MASTER_BAR.replace("<Bars>", "<FreeTime /><Bars>")),
            Unread(what="FreeTime", bars=(0,)),
            id="master bar",
        ),
        pytest.param(
            score(master_bars=MASTER_BAR.replace("<Bars>", "<TripletFeel>New</TripletFeel><Bars>")),
            Unread(what="TripletFeel New", bars=(0,)),
            id="new swing",
        ),
        pytest.param(
            score(bars=BAR.replace("<Voices>", "<Ottavia>8va</Ottavia><Voices>")),
            Unread(what="Ottavia", track=0, bars=(0,)),
            id="bar",
        ),
        pytest.param(
            score(voices='<Voice id="0"><Beats>0 1</Beats><Feathered /></Voice>'),
            Unread(what="Feathered", track=0, bars=(0,)),
            id="voice",
        ),
        pytest.param(
            score(
                tempo="<Value>120 2</Value></Automation><Automation><Type>Tempo</Type>"
                "<Bar>7</Bar><Position>0</Position><Value>90 2</Value>"
            ),
            Unread(what="Automation Tempo", bars=(7,)),
            id="tempo after the last bar",
        ),
        pytest.param(
            score(notes=NOTE.replace("<Properties>", "<Accent>32</Accent><Properties>")),
            Unread(what="Accent 32", track=0, bars=(0,)),
            id="new flag",
        ),
        pytest.param(
            score(beats=BEATS.replace("<Notes>", "<DeadSlapped /><Notes>")),
            Unread(what="DeadSlapped", track=0, bars=(0,)),
            id="beat",
        ),
        pytest.param(
            score(notes=NOTE.replace("<Properties>", "<Ornament>Turn</Ornament><Properties>")),
            Unread(what="Ornament", track=0, bars=(0,)),
            id="note",
        ),
        pytest.param(
            score(
                notes=NOTE.replace(
                    "</Properties>", '<Property name="New"><Enable /></Property></Properties>'
                )
            ),
            Unread(what="New", track=0, bars=(0,)),
            id="property",
        ),
        pytest.param(
            score(rhythms='<Rhythm id="0"><NoteValue>Half</NoteValue><SecondaryTuplet /></Rhythm>'),
            Unread(what="SecondaryTuplet", track=0, bars=(0,)),
            id="rhythm",
        ),
        pytest.param(
            score(beats=BEATS.replace("<Notes>", "<Tremolo>1/64</Tremolo><Notes>")),
            Unread(what="Tremolo 1/64", track=0, bars=(0,)),
            id="new word",
        ),
    ],
)
def test_what_the_song_does_not_hold_is_reported(xml: str, expected: Unread) -> None:
    read, unread = read_gp(zipped(xml))
    assert unread == (expected,)
    assert read.model_copy(update={"tempos": ()}) == read_gp(zipped(score()))[0].model_copy(
        update={"tempos": ()}
    )


def test_every_bar_with_the_same_beat_is_reported_once() -> None:
    xml = score(master_bars=MASTER_BAR * 3, beats=BEATS.replace("<Notes>", "<Slashed /><Notes>"))
    assert read_gp(zipped(xml))[1] == (Unread(what="Slashed", track=0, bars=(0, 1, 2)),)


def test_what_is_in_no_bar_is_reported_once() -> None:
    xml = score(top="<New />" * 3, track="<Automations>" + "<Automation />" * 3 + "</Automations>")
    unread = Unread(what="New"), Unread(what="Automation ", track=0)
    assert read_gp(zipped(xml))[1] == unread


def test_a_file_in_the_zip_the_app_does_not_know_is_reported() -> None:
    _, unread = read_gp(zipped(score(), "VERSION", "meta.json", "Content/Assets/song.mp3"))
    assert unread == (Unread(what="Content/Assets/song.mp3"),)


# What a read refuses


@pytest.mark.parametrize(
    ("xml", "what"),
    [
        (MASTER_BAR.replace("<Bars>", '<Repeat start="true" end="false" /><Bars>'), "a repeat"),
        (MASTER_BAR.replace("<Bars>", '<Repeat start="false" end="true" /><Bars>'), "a repeat"),
        (
            MASTER_BAR.replace("<Bars>", "<AlternateEndings>1</AlternateEndings><Bars>"),
            "an alternate ending",
        ),
        (
            MASTER_BAR.replace("<Bars>", "<Directions><Jump>DaCapo</Jump></Directions><Bars>"),
            "a jump",
        ),
    ],
)
def test_bars_played_out_of_order_are_refused_by_bar(xml: str, what: str) -> None:
    with pytest.raises(GpFileError, match=f"bar 2 has {what}"):
        read_gp(zipped(score(master_bars=MASTER_BAR + xml)))


def test_a_bar_that_repeats_the_one_before_it_is_refused() -> None:
    simile = BAR.replace('id="0"', 'id="1"').replace(
        "<Voices>", "<SimileMark>Simple</SimileMark><Voices>"
    )
    bars = MASTER_BAR + MASTER_BAR.replace("<Bars>0<", "<Bars>1<")
    with pytest.raises(GpFileError, match="bar 2 has a sign"):
        read_gp(zipped(score(master_bars=bars, bars=BAR + simile)))


LAUGHS = '<!DOCTYPE GPIF [<!ENTITY a "ha"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'


@pytest.mark.parametrize(
    ("data", "message"),
    [
        pytest.param(b"", "Guitar Pro 7 or later", id="empty"),
        pytest.param(b"FICHIER GUITAR PRO v5.10", "Guitar Pro 7 or later", id="gp5"),
        pytest.param(zipped(score())[:-40], "Guitar Pro 7 or later", id="cut short"),
        pytest.param(zipped(score(), name="score.gpif"), "holds no score", id="no score"),
        pytest.param(zipped("<html></html>"), "no Guitar Pro score", id="other XML"),
        pytest.param(zipped("<GPIF>"), "readable XML", id="broken XML"),
        pytest.param(zipped("<GPIF></GPIF>"), "no MasterTrack", id="empty score"),
        pytest.param(zipped(LAUGHS + "<GPIF>&b;</GPIF>"), "document type", id="entities"),
        pytest.param(
            zipped('<!DOCTYPE GPIF SYSTEM "file:///etc/passwd"><GPIF />'),
            "document type",
            id="outside entity",
        ),
        pytest.param(
            zipped('<?xml version="1.0" encoding="zzz"?><GPIF />'), "encoding", id="encoding"
        ),
        pytest.param(zipped("<a>" * 100_000), "elements deep", id="deep and broken"),
        pytest.param(zipped("<a>" * 65 + "</a>" * 65), "over 64 elements deep", id="deep"),
        pytest.param(b" " * (MAX_ZIPPED + 1), "over 2 MB", id="too big"),
        pytest.param(zipped(b" " * (MAX_UNZIPPED + 1)), "over 32 MB", id="zip bomb"),
        pytest.param(zipped(score(), method=zipfile.ZIP_LZMA), "compressed", id="LZMA"),
        pytest.param(zipped(score(notes="")), "Note '0'", id="no such note"),
        pytest.param(zipped(score(rhythms="")), "Rhythm '0'", id="no such rhythm"),
        pytest.param(zipped(score(notes=NOTE * 2)), "two Notes", id="one ID twice"),
        pytest.param(
            zipped(score().replace("<Tracks><Track", '<Tracks><Track id="0" /><Track')),
            "two Tracks",
            id="one track's ID twice",
        ),
        pytest.param(zipped(score(master_bars="")), "no bars", id="no bars"),
        pytest.param(
            zipped(score(master_bars=MASTER_BAR.replace(">0<", ">0 0<"))), "staff", id="bars"
        ),
        pytest.param(
            zipped(score(master_bars=MASTER_BAR.replace("4/4", "4"))), "bad Time", id="time"
        ),
        pytest.param(zipped(score(bars=BAR.replace(" -1", ""))), "4 voices", id="voices"),
        pytest.param(
            zipped(score(notes=NOTE.replace(">43<", ">143<"))), "bad Midi", id="pitch too high"
        ),
        pytest.param(zipped(score(notes=NOTE.replace(">43<", "><"))), "bad Midi", id="no pitch"),
        pytest.param(
            zipped(score(tempo="<Value>inf 2</Value>")), "tempo has a bad", id="endless tempo"
        ),
        pytest.param(
            zipped(score(master_bars=MASTER_BAR.replace("4/4", f"{10**22}/4"))),
            "bad Time",
            id="long bar",
        ),
        pytest.param(
            zipped(
                score(
                    rhythms='<Rhythm id="0"><NoteValue>Half</NoteValue>'
                    f'<PrimaryTuplet num="{10**21}" den="2" /></Rhythm>'
                )
            ),
            "bad PrimaryTuplet",
            id="tuplet",
        ),
        pytest.param(zipped(score(tempo="<Value>1e308 2</Value>")), "bad Bpm", id="fast tempo"),
        pytest.param(zipped(score(tempo="<Value>1e-320 2</Value>")), "bad Bpm", id="slow tempo"),
        pytest.param(zipped(score(tempo="<Value>120 7</Value>")), "bad Unit", id="tempo's unit"),
        pytest.param(
            zipped(score().replace("<Position>0<", "<Position>5<")), "bad Position", id="position"
        ),
        pytest.param(
            zipped(score(notes=NOTE.replace("<String>0<", "<String>999<"))),
            "bad String",
            id="string",
        ),
        pytest.param(
            zipped(score().replace("40 45", "40 " * 20)), "bad Tuning", id="too many strings"
        ),
        pytest.param(
            zipped(score(notes=NOTE.replace("<Fret>3<", "<Fret>999<"))), "bad Fret", id="fret"
        ),
    ],
)
def test_a_file_that_is_not_a_whole_score_is_refused(data: bytes, message: str) -> None:
    with pytest.raises(GpFileError, match=message):
        read_gp(data)


def test_the_size_is_counted_and_not_taken_from_the_zip() -> None:
    """A zip that says its score is small doesn't get a large one read."""
    size = MAX_UNZIPPED + 1
    data = zipped(b" " * size)
    lying = data.replace(size.to_bytes(4, "little"), (100).to_bytes(4, "little"))
    assert lying != data
    with pytest.raises(GpFileError):
        read_gp(lying)


TOO_MANY = "over 100,000 bars, beats and notes"
HALF = MAX_EVENTS // 2 + 1


def test_a_small_file_that_plays_too_many_notes_is_refused() -> None:
    """Each bar refers to the same long voice, so the file stays small."""
    beats = 2_000
    bars = MAX_EVENTS // beats + 1
    xml = score(
        master_bars=MASTER_BAR * bars,
        voices=f'<Voice id="0"><Beats>{"1 " * beats}</Beats></Voice>',
    )
    with pytest.raises(GpFileError, match=TOO_MANY):
        read_gp(zipped(xml))


def test_too_many_tracks_are_refused() -> None:
    lead = track("Lead", "electricGuitar", GUITAR, (bar(),))
    assert len(read_gp(write_gp(song(*[lead] * MAX_TRACKS)))[0].tracks) == MAX_TRACKS
    with pytest.raises(GpFileError, match="over 64 tracks"):
        read_gp(write_gp(song(*[lead] * (MAX_TRACKS + 1))))


def test_a_beat_with_too_many_extended_properties_is_refused() -> None:
    more = '<XProperty id="687935489"><Int>60</Int></XProperty>' * (MAX_X_PROPERTIES + 1)
    beats = BEATS.replace("<Notes>", f"<XProperties>{more}</XProperties><Notes>")
    with pytest.raises(GpFileError, match="XProperties"):
        read_gp(zipped(score(beats=beats)))


def test_too_many_empty_bars_are_refused() -> None:
    """The song's bar counts, and each staff's, though nothing is played in either."""
    empty = BAR.replace("<Voices>0", "<Voices>-1")
    with pytest.raises(GpFileError, match=TOO_MANY):
        read_gp(zipped(score(master_bars=MASTER_BAR * HALF, bars=empty)))


@pytest.mark.parametrize("beats", [["9 " * 2 * HALF], ["0 " * HALF, "9 " * HALF]])
def test_too_many_references_are_refused_before_they_are_followed(beats: list[str]) -> None:
    """In one beat or over two. Note 9 isn't in the file, which is what following it would say."""
    xml = score(
        voices=f'<Voice id="0"><Beats>{" ".join(map(str, range(len(beats))))}</Beats></Voice>',
        beats="".join(
            f'<Beat id="{i}"><Rhythm ref="0" /><Notes>{notes}</Notes></Beat>'
            for i, notes in enumerate(beats)
        ),
    )
    with pytest.raises(GpFileError, match=TOO_MANY):
        read_gp(zipped(xml))


def test_names_left_unread_in_many_beats_count_too() -> None:
    """A thousand beats share a rhythm with a thousand unknown names, which each beat takes on."""
    names = "".join(f"<New{i} />" for i in range(1_001))
    xml = score(
        voices=f'<Voice id="0"><Beats>{" ".join(map(str, range(1_000)))}</Beats></Voice>',
        beats="".join(f'<Beat id="{i}"><Rhythm ref="0" /></Beat>' for i in range(1_000)),
        rhythms=f'<Rhythm id="0"><NoteValue>Half</NoteValue>{names}</Rhythm>',
    )
    with pytest.raises(GpFileError, match=TOO_MANY):
        read_gp(zipped(xml))


def test_each_item_is_read_once_however_often_it_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    """Otherwise a small file with one large bar, used by every bar, takes minutes."""
    xml = score(
        master_bars=MASTER_BAR * 3,
        voices='<Voice id="0"><Beats>0 1 0 1</Beats></Voice>',
        beats=BEATS.replace("<Notes>0<", "<Notes>0 0<"),
    )
    get = gpif._Items.get
    read: list[tuple[str, str]] = []

    def counted(items: gpif._Items, item: str) -> Element:
        read.append((items.kind, item))
        return get(items, item)

    monkeypatch.setattr(gpif._Items, "get", counted)
    read_gp(zipped(xml))
    once = [("Track", "0"), ("Bar", "0"), ("Voice", "0"), ("Beat", "0"), ("Beat", "1")]
    assert sorted(read) == sorted([*once, ("Note", "0"), ("Rhythm", "0")])


@given(data=st.data())
def test_a_damaged_file_is_read_or_refused_and_never_fails_otherwise(data: st.DataObject) -> None:
    xml = bytearray(score().encode())
    for _ in range(data.draw(st.integers(1, 4))):
        place = data.draw(st.integers(0, len(xml) - 1))
        xml[place : place + data.draw(st.integers(0, 8))] = data.draw(st.binary(max_size=8))
    whole = bytearray(zipped(bytes(xml)))
    if data.draw(st.booleans()):
        whole[data.draw(st.integers(0, len(whole) - 1))] ^= data.draw(st.integers(1, 255))
    with contextlib.suppress(GpFileError):
        read_gp(bytes(whole))


# What a write keeps


def test_a_song_is_the_same_once_written_and_read() -> None:
    written = write_gp(blank_song())
    assert read_gp(written) == (blank_song(), ())
    assert write_gp(blank_song()) == written


def test_the_file_guitar_pro_saved_again_holds_every_technique() -> None:
    """Guitar Pro 8.1.5 opened the techniques' song and wrote this copy in its own words. Every
    name it kept is right, and what this app writes says the same to a reading of the XML that
    shares nothing with the app's."""
    saved = (Path(__file__).parent / "guitarpro" / "techniques.gp").read_bytes()
    assert read_gp(saved) == (techniques_song(), ())
    assert list(what_it_says(saved)) == list(what_it_says(write_gp(techniques_song())))


def test_the_drum_bars_play_guitar_pro_s_own_sounds() -> None:
    hits = {
        name: [DRUM_KIT[n.instrument_articulation] for b in voice for n in b.notes]
        for name, voice in DRUM_TECHNIQUES.items()
    }
    assert hits == {
        "ghost, accent, heavy accent": [38, 38, 38],
        "flam": [38, 38],
        "rimshot, side stick": [91, 37],
        "closed, half-open, open hi-hat": [42, 92, 46],
        "choked crash": [97],
        "tremolo": [38],
    }


def test_the_blank_kit_has_every_note_the_guitar_pro_map_writes() -> None:
    kit = built_in_maps().kit("guitar-pro")
    notes = {binding.note for part in kit.articulations for binding in part.bindings}
    assert notes
    assert notes <= set(DRUM_KIT)


def test_a_drum_sound_is_written_by_its_number_whatever_its_place() -> None:
    """Another version of Guitar Pro can list its kit's sounds in another order."""
    hit = beat("Whole", Note(midi=42, string=0, fret=42, instrument_articulation=1))
    drums = track("Drums", "drumKit", (0,) * 6, (bar(hit, clef="Neutral"),))
    other = drums.model_copy(update={"articulations": (36, 42)})
    assert read_gp(write_gp(song(other)))[0] == song(
        track("Drums", "drumKit", (0,) * 6, (bar(beat("Whole", drum(42)), clef="Neutral"),))
    )
    with pytest.raises(GpFileError, match="doesn't have"):
        write_gp(song(drums.model_copy(update={"articulations": (36, 1)})))


def test_a_note_is_spelled_as_it_is_written() -> None:
    bars = [bar(beat("Whole", note(0, 2)))]
    written = written_score(
        write_gp(song(track("Guitar", "electricGuitar", GUITAR, bars, octave=-1)))
    )

    def spelled(name: str) -> str:
        pitch = written.find(f"Notes/Note/Properties/Property[@name='{name}']/Pitch")
        assert pitch is not None
        return "".join(part.text or "" for part in pitch)

    assert (spelled("ConcertPitch"), spelled("TransposedPitch")) == ("F#3", "F#4")


@pytest.mark.parametrize(
    ("instrument", "name", "sound", "channel"),
    [
        ("electricGuitar", "Electric Guitar", "Distortion Guitar", "0"),
        ("steelGuitar", "Steel Guitar", "Distortion Guitar", "0"),
        ("synthBass", "Synth Bass", "Clean Bass", "0"),
        ("drumKit", "Drums", "Drumkit", "9"),
        ("padSynthesizer", "Pad Synthesizer", "Acoustic Piano", "0"),
    ],
)
def test_a_track_keeps_its_instrument_and_gets_its_family_s_sound(
    instrument: str, name: str, sound: str, channel: str
) -> None:
    written = written_score(write_gp(song(track("T", instrument, GUITAR, (bar(),)))))
    found = [
        written.findtext(f"Tracks/Track/{path}")
        for path in (
            "InstrumentSet/Type",
            "InstrumentSet/Name",
            "Sounds/Sound/Name",
            "MidiConnection/PrimaryChannel",
        )
    ]
    assert found == [instrument, name, sound, channel]


def test_names_are_cdata_and_paths_are_text() -> None:
    """Guitar Pro reads each only that way."""
    with zipfile.ZipFile(BytesIO(write_gp(blank_song()))) as archive:
        xml = archive.read(SCORE).decode()
    assert "<Name><![CDATA[Guitar]]></Name>" in xml
    assert "<Path>Drums/Drums/Drumkit</Path>" in xml
    assert "<![CDATA[Drums/Drums/Drumkit;Drumkit;User]]>" in xml


def test_the_zip_says_how_each_track_is_shown() -> None:
    """The formats of these two are alphaTab's description of them."""
    with zipfile.ZipFile(BytesIO(write_gp(blank_song()))) as archive:
        views = archive.read("Content/PartConfiguration")
        layout = archive.read("Content/LayoutConfiguration")
        times = {entry.date_time for entry in archive.infolist()}
    every = bytes.fromhex("00 00000004 03030101")
    alone = bytes.fromhex("00 00000001 03" * 2 + "00 00000001 01" * 2)
    assert views == bytes.fromhex("00000005") + every + alone + bytes.fromhex("00000001")
    assert layout == bytes.fromhex("00000004 00 00") + b"\xff" * 8 + bytes(4)
    assert times == {(1980, 1, 1, 0, 0, 0)}


# Any song


def _made[T: BaseModel](model: type[T], **fields: st.SearchStrategy[Any]) -> st.SearchStrategy[T]:
    """`st.builds` would also fill in each field under its alias."""
    return st.fixed_dictionaries(fields).map(lambda values: model(**values))


def _maybe(strategy: st.SearchStrategy[Any]) -> st.SearchStrategy[Any]:
    return st.none() | strategy


TEXT = st.text(st.characters(exclude_categories=("Cs", "Cc"), exclude_characters="\ufffe\uffff"))
STRENGTH = _maybe(st.sampled_from(("Slight", "Wide")))
DIRECTION = _maybe(st.sampled_from(("Up", "Down")))
POINT = _maybe(st.integers(-1200, 1200).map(lambda value: value / 4))
CURVES = _made(
    Curve,
    origin_value=st.integers(0, 400),
    origin_offset=POINT,
    middle_value=POINT,
    middle_offset1=POINT,
    middle_offset2=POINT,
    destination_value=POINT,
    destination_offset=POINT,
)
NOTES = _made(
    Note,
    midi=st.integers(0, 127),
    string=_maybe(st.integers(0, 7)),
    fret=_maybe(st.integers(-5, 24)),
    tie_origin=st.booleans(),
    tie_destination=st.booleans(),
    accent=st.integers(0, 31),
    anti_accent=_maybe(st.just("Normal")),
    let_ring=st.booleans(),
    palm_muted=st.booleans(),
    muted=st.booleans(),
    hopo_origin=st.booleans(),
    hopo_destination=st.booleans(),
    tapped=st.booleans(),
    left_hand_tapped=st.booleans(),
    slide=st.integers(0, 255),
    harmonic=st.booleans(),
    harmonic_type=_maybe(st.sampled_from(("Natural", "Pinch", "Feedback"))),
    harmonic_fret=POINT,
    bended=st.booleans(),
    bend=_maybe(CURVES),
    vibrato=STRENGTH,
    trill=_maybe(st.integers(0, 127)),
    x_properties=st.sampled_from(((), (("688062467", "Int", "120"),))),
)
BEATS_ = _made(
    Beat,
    rhythm=_made(
        Rhythm,
        note_value=st.sampled_from(("Whole", "Half", "Quarter", "Eighth", "16th", "64th")),
        augmentation_dot=st.integers(0, 2),
        primary_tuplet=_maybe(st.tuples(st.integers(1, 13), st.integers(1, 13))),
    ),
    notes=st.lists(NOTES, max_size=3).map(tuple),
    dynamic=_maybe(st.sampled_from(("PPP", "MF", "FFF"))),
    grace_notes=_maybe(st.sampled_from(("OnBeat", "BeforeBeat"))),
    whammy_bar=st.booleans(),
    whammy=_maybe(CURVES),
    vibrato_w_trem_bar=STRENGTH,
    tremolo=_maybe(st.sampled_from(("1/2", "1/4", "1/8"))),
    fadding=_maybe(st.sampled_from(("FadeIn", "FadeOut", "VolumeSwell"))),
    hairpin=_maybe(st.sampled_from(("Crescendo", "Decrescendo"))),
    arpeggio=DIRECTION,
    brush=DIRECTION,
    rasgueado=_maybe(st.sampled_from(("ii_1", "peami_1"))),
    pick_stroke=DIRECTION,
    slapped=st.booleans(),
    popped=st.booleans(),
    wah=_maybe(st.sampled_from(("Open", "Closed"))),
    golpe=_maybe(st.sampled_from(("Finger", "Thumb"))),
    free_text=_maybe(TEXT | st.just("]]> & <b>")),
    x_properties=st.sampled_from(((), (("687935489", "Int", "112"), ("687935490", "Float", "1")))),
)


@st.composite
def songs(draw: st.DrawFn) -> Song:
    count = draw(st.integers(1, 3))
    voices = _maybe(st.lists(BEATS_, min_size=1, max_size=3).map(tuple))
    bars = _made(
        Bar,
        clef=st.sampled_from(("G2", "F4", "Neutral")),
        voices=st.tuples(voices, voices, voices, voices),
    )
    staves = _made(
        Staff,
        tuning=st.sampled_from((GUITAR, BASS)),
        capo_fret=st.integers(0, 5),
        bars=st.lists(bars, min_size=count, max_size=count).map(tuple),
    )
    tracks = _made(
        Track,
        name=TEXT,
        instrument=st.sampled_from(("electricGuitar", "electricBass", "acousticPiano")),
        chromatic=st.integers(-2, 2),
        octave=st.integers(-1, 1),
        staves=st.lists(staves, min_size=1, max_size=2).map(tuple),
    )
    master_bars = _made(
        MasterBar,
        time=st.sampled_from(((4, 4), (7, 8), (3, 4))),
        accidental_count=st.integers(-7, 7),
        mode=st.sampled_from(("Major", "Minor")),
        transpose_as=_maybe(st.just("Sharps")),
        section=_maybe(_made(Section, letter=TEXT, text=TEXT)),
        triplet_feel=_maybe(st.sampled_from(("NoTripletFeel", "Triplet8th", "Scottish16th"))),
        fermatas=st.lists(
            _made(
                Fermata,
                type=_maybe(st.sampled_from(("Short", "Medium", "Long"))),
                length=POINT,
                offset=st.sampled_from(("", "0/1", "3/4")),
            ),
            max_size=2,
        ).map(tuple),
    )
    tempos = _made(
        Tempo,
        bar=st.integers(0, count - 1),
        position=st.floats(0, 1),
        bpm=st.floats(1, 1000),
        unit=st.integers(1, 5),
        linear=st.booleans(),
        visible=st.booleans(),
        text=_maybe(TEXT),
    )
    return Song(
        tracks=tuple(draw(st.lists(tracks, min_size=1, max_size=3))),
        master_bars=tuple(draw(st.lists(master_bars, min_size=count, max_size=count))),
        tempos=tuple(draw(st.lists(tempos, max_size=2))),
        anacrusis=draw(st.booleans()),
    )


@given(song=songs())
def test_any_song_is_the_same_once_written_and_read(song: Song) -> None:
    written = write_gp(song)
    read, unread = read_gp(written)
    assert read == song
    assert unread == ()
    assert write_gp(read) == written
