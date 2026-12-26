"""The site's own sources, the React page of the manual mode most of all (the website plan's PRs 3
and 4, ported by the M9 plan's PR 2): every decision request kind has a form, the page's code keeps
nothing in the browser's storage, sets no style, writes no HTML and no number of the vocabulary,
applies a round only as the page moves on, keeps its drafts until the song is opened again, and
sends nothing: every request is a GET of the site's own files, but the chat's, to the site's own
route; a change of the chat's agent runs only as the user applies it; nothing moves unless the
reader allows motion; and the favicon is the mascot without its arm (ADR 0141). What each page holds
as it is served, its labels, tabs, notice and size, is tested by `tests/web/app.test.mjs`."""

import re
from pathlib import Path
from typing import get_args
from xml.etree import ElementTree

from human_o_matic.controls import ControlVector
from human_o_matic.decisions import DecisionKind
from human_o_matic.presets import Span, read_vocabulary

SITE = Path(__file__).resolve().parents[1] / "site"
SOURCES = sorted(
    path
    for folder in ("app", "components", "engine", "lib")
    for path in (SITE / folder).rglob("*")
    if path.suffix in (".js", ".ts", ".tsx")
)
"""The code the browser runs but React's and Next.js's, with the pages that render it."""
COMPONENTS = SITE / "components"
FLOW = COMPONENTS / "manual" / "useManual.ts"
"""The manual page's flow: the one module that calls the engine."""
MANUAL = COMPONENTS / "manual" / "Manual.tsx"
CHAT = COMPONENTS / "chat" / "useAgent.ts"
"""The chat's flow: the one module that calls the engine there, and the route."""
ROUTE = SITE / "app" / "api" / "chat" / "route.ts"
CSS = SITE / "styles" / "site.css"
COMMENT = re.compile(r"/\*.*?\*/|(?<!:)//[^\n]*", re.DOTALL)


def code(path: Path) -> str:
    """A source without its comments."""
    return COMMENT.sub("", path.read_text(encoding="utf-8"))


def test_the_sources_read_here_are_every_one_of_the_site_s() -> None:
    names = {path.relative_to(SITE).as_posix() for path in SOURCES}

    assert {
        "app/api/chat/route.ts",
        "app/api/chat/store.ts",
        "app/manual/page.tsx",
        "components/Page.tsx",
        "components/chat/Chat.tsx",
        "components/chat/Markdown.ts",
        "components/chat/Turn.tsx",
        "components/chat/useAgent.ts",
        "components/manual/Manual.tsx",
        "components/manual/RoundCard.tsx",
        "components/manual/useManual.ts",
        "components/ui/message-scroller.tsx",
        "engine/engine.js",
        "engine/worker.js",
        "lib/agentTools.ts",
        "lib/chat.ts",
        "lib/forms.js",
        "lib/limits.ts",
        "lib/questions.js",
        "lib/round.ts",
    } <= names


def requests_with_forms() -> list[str]:
    """The kinds `REQUESTS` in `lib/forms.js` gives a form, each a key at its first indent."""
    text = (SITE / "lib" / "forms.js").read_text(encoding="utf-8")
    block = re.search(r"^export const REQUESTS = \{\n(.*?)^\};", text, re.MULTILINE | re.DOTALL)
    assert block is not None
    return re.findall(r"^  (\w+): \{", block.group(1), re.MULTILINE)


def test_every_decision_request_kind_has_a_form_of_its_own() -> None:
    # A new kind fails this until forms.js gives it a form; until then the page shows its
    # message and options.
    assert sorted(requests_with_forms()) == sorted(get_args(DecisionKind.__value__))


FAVICON = SITE / "app" / "icon.svg"
ARM = (
    '<path d="M43 37C48 33 50 27 49 21"',
    '<rect x="41" y="6"',
    '<rect x="45" y="6"',
    '<rect x="44" y="14"',
    '<circle cx="48" cy="22"',
)
"""The start of the mascot's first five elements in `Mascot.tsx`: its arm, the floppy disk it holds
and the hand's circle, which the favicon leaves out (ADR 0141)."""


def test_the_favicon_is_the_mascot_without_its_arm_and_names_nothing_outside_itself() -> None:
    text = FAVICON.read_text(encoding="utf-8")
    mascot = (COMPONENTS / "Mascot.tsx").read_text(encoding="utf-8")
    root = ElementTree.fromstring(text)
    ids = {element.get("id") for element in root.iter()}

    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    assert all(part in mascot for part in ARM)
    assert [part for part in ARM if part in text] == []
    assert [name for element in root.iter() for name in element.attrib if "href" in name] == []
    # Its only references are to its own gradients.
    urls = re.findall(r"url\(([^)]*)\)", text)
    assert urls
    assert [url for url in urls if not url.startswith("#") or url[1:] not in ids] == []


def luminance(colour: str) -> float:
    channels = [int(colour[at : at + 2], 16) / 255 for at in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one: str, other: str) -> float:
    light, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def over(colour: str, under: str, alpha: float) -> str:
    mixed = [
        round(alpha * int(colour[at : at + 2], 16) + (1 - alpha) * int(under[at : at + 2], 16))
        for at in (1, 3, 5)
    ]
    return "#" + "".join(f"{channel:02x}" for channel in mixed)


def test_the_palette_s_text_is_at_least_4_5_to_1_and_its_focus_ring_3_to_1() -> None:
    # WCAG 2's contrast of each text colour on each surface it sits on, from the stylesheet's
    # tokens (ADRs 0125 and 0168).
    token = {
        name: value.lower()
        for name, value in re.findall(
            r"^ +--([\w-]+): (#[0-9a-f]{6});", CSS.read_text(encoding="utf-8"), re.MULTILINE
        )
    }
    ink = token["color-ink"]
    surfaces = ["color-parchment", "color-cream", "surface-well", "soft-1", "soft-2", "soft-3"]
    opacities = {
        int(found) for path in SOURCES for found in re.findall(r"text-ink/(\d+)", code(path))
    }

    for surface in (token[name] for name in surfaces):
        assert contrast(ink, surface) >= 4.5, surface
        assert contrast(token["ink-muted"], surface) >= 4.5, surface
        assert contrast(token["focus-violet"], surface) >= 3, surface
        for alpha in opacities:
            assert contrast(over(ink, surface, alpha / 100), surface) >= 4.5, (surface, alpha)
    for under in ("pill-start", "sunset-orange", "vibrant-magenta", "pill-end"):
        assert contrast(ink, token[under]) >= 4.5, under
    for surface in (token["color-cream"], token["color-parchment"], "#fde8ec"):
        assert contrast(token["error-red"], surface) >= 4.5, surface
    assert opacities
    assert min(opacities) >= 75


REDUCED = "@media (prefers-reduced-motion: no-preference) {"


def without_block(text: str, opening: str) -> str:
    """`text` without the block that `opening` starts, to its matching brace."""
    start = text.index(opening)
    depth = 0
    for end, char in enumerate(text[start:], start):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if char == "}" and depth == 0:
            return text[:start] + text[end + 1 :]
    raise ValueError(opening)


def test_nothing_moves_unless_the_reader_allows_motion() -> None:
    # Every animation and transition is inside `prefers-reduced-motion: no-preference`, in the
    # stylesheet, and the components use none of Tailwind's own (ADR 0125).
    css = CSS.read_text(encoding="utf-8")
    outside = without_block(css, REDUCED)
    tailwind = {
        found
        for path in SOURCES
        for found in re.findall(r"\b(?:animate|transition|duration)-[\w-]+", code(path))
    }

    assert css.count(REDUCED) == 1
    assert not re.search(r"\b(animation|transition)\s*:|@keyframes", COMMENT.sub("", outside))
    assert tailwind == {"animate-bob", "animate-sparkle", "animate-turn"}


def test_a_question_fits_a_phone_and_its_grid_scrolls_by_itself() -> None:
    # A fieldset is as wide as its widest part unless told otherwise, and a grid is wider than a
    # phone. Not every browser's Tab stops on a box that scrolls and has no tabindex.
    css = CSS.read_text(encoding="utf-8")
    roll = (COMPONENTS / "manual" / "Roll.tsx").read_text(encoding="utf-8")

    assert re.search(r"^body main fieldset \{[^}]*\bmin-width: 0;", css, re.MULTILINE)
    assert re.search(r"^\.roll \{[^}]*\boverflow-x: auto;", css, re.MULTILINE)
    assert "tabIndex={scrolls ? 0 : undefined}" in roll


STORAGE = re.compile(r"\b(localStorage|sessionStorage|indexedDB|caches)\b")
"""The browser's storage, which the page never uses (the website plan's section 8)."""


def test_the_page_s_code_keeps_nothing_in_the_browser_s_storage() -> None:
    for path in SOURCES:
        assert STORAGE.findall(path.read_text(encoding="utf-8")) == [], path.name
        assert "document.cookie" not in code(path), path.name


STYLED = re.compile(
    r"\.style\s*[.=[]|setAttribute\(.style.|\bstyle=|<style"
    r"|(?:inner|outer)HTML|insertAdjacentHTML|dangerouslySetInnerHTML"
)
"""A style set from script or on an element, which the CSP allows only from the stylesheet, or HTML
written as text, React's own way to write it included."""


def test_the_page_s_code_sets_no_style_and_writes_no_html() -> None:
    for path in SOURCES:
        assert STYLED.findall(code(path)) == [], path.name


DECIMAL = re.compile(r"(?<![\w.])\d*\.\d+")


def test_the_page_writes_no_number_of_the_vocabulary() -> None:
    # The rows' numbers reach the page through the worker's `presets` call alone (the website
    # plan's section 6). Whole numbers such as 0, 1 and a ramp's bars are too common to tell
    # apart, so the scan reads the numbers with a decimal point in each module's code.
    numbers = {
        number
        for row in read_vocabulary().rows
        for value in row.controls.values()
        if isinstance(value, Span)
        for number in (value.value, value.low, value.high)
        if not float(number).is_integer()
    }
    assert numbers
    for path in SOURCES:
        # But for what draws: an SVG's attributes, and the classes' sizes.
        text = re.sub(
            r"<(?:path|rect|circle|line|stop|svg)\b[^>]*>|[\w:]+-\d*\.\d+", "", code(path)
        )
        found = {float(text) for text in DECIMAL.findall(text)}
        assert found & {abs(number) for number in numbers} == set(), path.name


def test_a_round_sends_nothing_itself() -> None:
    # A round's answers are a draft it hands the page (ADR 0124): only the flow calls the engine,
    # and on the chat's page only the chat's.
    for path in SOURCES:
        if path not in (FLOW, CHAT) and "engine" not in path.parts:
            assert not re.search(r"\bask\(|postMessage|new Worker", code(path)), path.name
    assert "onChange" in (COMPONENTS / "manual" / "RoundCard.tsx").read_text(encoding="utf-8")


FUNCTION = re.compile(r"^  (?:async )?function (\w+)\(.*?^  \}", re.MULTILINE | re.DOTALL)
"""A function of the flow, declared in the hook, its body at one indent."""
CALL = re.compile(r"\bask\(\s*([^,)]+)")


def flow() -> tuple[dict[str, str], str]:
    """The flow's functions by name, and what is outside them all."""
    text = code(FLOW)
    return {found.group(1): found.group(0) for found in FUNCTION.finditer(text)}, FUNCTION.sub(
        "", text
    )


def test_the_page_applies_a_round_only_as_it_moves_on() -> None:
    # The rounds' controls go to the engine through songCalls and groupCalls, from sendSong and
    # sendGroup, which leave() alone gives applyRound as its `send`, and moveOn() alone calls
    # leave(); every handler of the markup that changes the step or the group goes through moveOn,
    # and none calls the engine itself (ADR 0124). The page's other calls read, edit sections, take
    # or check.
    text = code(FLOW)
    functions, top = flow()
    markup = code(MANUAL)
    calls = {name: CALL.findall(body) for name, body in functions.items()}

    def using(called: str) -> set[str]:
        return {name for name, body in functions.items() if f"{called}(" in body} - {called}

    assert "set_section_controls" not in text
    assert CALL.findall(top) == []
    assert {name for name, made in calls.items() if "call" in made} == {
        "confirmCheck",
        "sendSong",
        "sendGroup",
    }
    assert using("songCalls") == {"sendSong"}
    assert using("groupCalls") == {"sendGroup"}
    for called, users in {
        "sendSong": {"leave"},
        "sendGroup": {"leave"},
        "applyRound": {"leave"},
        "leave": {"moveOn"},
        "drawRound": {"drawDrummer", "drawGroup"},
    }.items():
        assert using(called) == users, called
        assert f"{called}(" not in top, called
    markup = re.sub(r"\s+", " ", markup)
    moves = re.findall(r"manual\.(?:go|pick|nextGroup)\b", markup)
    button = r"(?:\"[\w-]+\"|`[^`]+`)"
    then = r"(?:\(\) => )?manual\.(?:go|pick|nextGroup)\b"
    through = rf"manual\.moveOn\({button}, (?:true|false), {then}"
    assert len(moves) == len(re.findall(through, markup)) > 0
    assert functions["changeAnswers"].count("moveOn(`answers-${key}`, false, () => go(") == 2
    styled = [
        (name, re.search(r'ask\("set_style", \{([^}]*)\}', body))
        for name, body in functions.items()
        if '"set_style"' in body
    ]
    assert [(name, found and found.group(1).strip()) for name, found in styled] == [
        ("drawDrummer", "session_id: now.current.session"),
        ("songTake", "session_id: now.current.session, seed: now.current.seed + 1"),
    ]


def test_the_page_keeps_the_drafts_until_the_song_is_opened_again() -> None:
    # The rounds' drafts are dropped only when the song is opened again, or by another file or
    # "Delete my file now" through fresh(), and a section edit keeps them, and what a round set,
    # over the sections it leaves as they were, once the engine has taken it (ADRs 0122 and 0124).
    functions, top = flow()

    emptied = {name for name, body in functions.items() if "rounds: {}" in body}
    assert emptied == {"openSong"}
    assert top.count("rounds: {} as") == 1
    assert {name for name, body in functions.items() if "...fresh()" in body} == {"startOver"}
    starting = {name for name, body in functions.items() if "startOver({" in body}
    assert starting == {"choose", "deleteFile"}
    written = {name for name, body in functions.items() if re.search(r"\brounds: (?!\{\})", body)}
    assert written == {"keep", "edit"}
    edit = functions["edit"]
    sent = edit.find("sent: keptAfterEdit(now.current.sent, sections, reply.sections)")
    kept = edit.find("rounds: roundsAfterEdit(now.current.rounds, sections, reply.sections)")
    assert 0 <= edit.index('ask("update_sections"') < edit.index("if (failed(reply))") < sent < kept


def test_a_group_s_fine_tune_holds_every_control_of_controlvector() -> None:
    text = (SITE / "lib" / "forms.js").read_text(encoding="utf-8")
    block = re.search(
        r"^export const GROUP_CONTROLS = \[\n(.*?)^\];", text, re.MULTILINE | re.DOTALL
    )
    assert block is not None

    assert sorted(re.findall(r'"(\w+)"', block.group(1))) == sorted(ControlVector.model_fields)


def test_the_page_sends_nothing() -> None:
    # Every fetch of the page's code takes a URL alone, a GET of the site's own files, and nothing
    # else sends: no XMLHttpRequest, beacon, socket, or form submitted by script or to a URL.
    fetches = 0
    for path in SOURCES:
        text = code(path)
        every = len(re.findall(r"\bfetch\(", text))
        fetches += every

        assert every == len(re.findall(r"\bfetch\([\w.\"-]+\)", text)), path.name
        assert not re.search(r"XMLHttpRequest|sendBeacon|WebSocket|EventSource|\.submit\(", text)
        assert path == ROUTE or not re.search(r"POST|[\"']use server[\"']", text), path.name
        for form in re.findall(r"<form\b[^>]*", text):
            assert not re.search(r"\baction\b", form), path.name
            assert re.findall(r'method="(\w+)"', form) in ([], ["dialog"]), path.name
    assert fetches


def test_the_chat_alone_sends_to_the_site_s_own_route_and_without_the_file_s_name() -> None:
    # What leaves the page is what `outgoing` gives, which tests/web/agent.test.mjs tests.
    text = re.sub(r"\s+", " ", code(CHAT))
    senders = [path for path in SOURCES if re.search(r"ChatTransport|useChat\(", code(path))]

    assert senders == [CHAT]
    assert re.findall(r"\bapi: ([^,]*),", text) == ['"/api/chat/"']
    assert "{ body: { messages: outgoing(messages, now.current.names) } }" in text
    assert text.count("names: [...names, file.name]") == 1


def test_a_change_of_the_agent_s_runs_only_from_the_composer() -> None:
    # By itself the page runs only a call that waits for no one. What is proposed runs from `enter`
    # alone, which the composer's form alone calls, and no key held down submits that (ADR 0172).
    text = re.sub(r"\s+", " ", code(CHAT))
    page = re.sub(r"\s+", " ", code(COMPONENTS / "chat" / "Chat.tsx"))
    enter = text[text.index("function enter()") : text.index("function sendNext(")]

    assert "first && !changes(first) ? first : null" in text
    assert re.findall(r"(?<!function )\brun\((\w+)\)", text) == ["due"]
    assert text.count("forEach(run)") == enter.count("forEach(run)") == 1
    assert "if (replying || busy) { return null; }" in text
    assert "const does = next();" in enter
    # The button says what the same function gives, so it never says one thing and does another.
    assert "next: next()," in text
    assert "disabled={!agent.next}" in page
    assert '{idle && proposed.length > 0 && agent.next !== "send" ? "Apply" : "Send"}' in page
    assert sum(code(path).count("agent.enter(") for path in SOURCES) == 1
    assert page.count("onSubmit={submit}") == 1
    assert page.count("requestSubmit(") == 1
    assert "if (!event.repeat) { event.currentTarget.form!.requestSubmit(); }" in page


URL = re.compile(r"[a-z][a-z0-9+.-]*://[^/\s\"'`;)]*|[\"'`(]//\w", re.IGNORECASE)


def test_the_site_s_own_sources_name_no_other_origin() -> None:
    # An SVG file names its namespace, which is never fetched, and nothing else names a host: the
    # fonts are files of the site's, which next/font writes as the app is built (ADR 0166).
    for path in [*SOURCES, CSS]:
        assert URL.findall(path.read_text(encoding="utf-8")) == [], path.name
    for path in (*SITE.joinpath("styles").glob("*.svg"), FAVICON):
        text = path.read_text(encoding="utf-8")
        assert set(URL.findall(text)) == {"http://www.w3.org"}, path.name


def test_change_mode_asks_first_when_a_file_is_open() -> None:
    # Both its links go to the chooser (ADR 0158). The loading view's asks nothing: no file is open
    # while the engine loads. A file is the MIDI file, the Guitar Pro tab's own (ADR 0189) or a
    # row's of its other form, and any shows the footer that deletes them.
    markup = re.sub(r"\s+", " ", code(MANUAL))
    asks = re.search(
        r"if \(held\.length > 0\) \{ event\.preventDefault\(\); manual\.openDialog\(", markup
    )

    assert (
        "const held = [...new Set([song, gp.file?.name, ...toGp.rows.map((row) => row.file?.name)]"
        ".filter(Boolean))];"
    ) in markup
    assert re.search(r'id="delete-box"[^>]* hidden=\{held\.length === 0\}', markup)

    assert re.findall(r'id="([\w-]+-mode)" href="/"', markup) == ["loading-mode", "change-mode"]
    assert asks is not None
    link = markup.index('id="change-mode"')
    assert link < asks.start() < markup.index("</a>", link)
    assert '<a id="loading-mode" href="/" className={SMALL}>' in markup
    assert markup.count("location.replace") == 1
    assert 'onClose={(value) => value === "change" && location.replace("/")}' in markup


def test_the_delete_box_and_the_dialogs_speak_of_each_file_the_page_holds() -> None:
    # The MIDI file with its bars, the Guitar Pro tab's (ADR 0189) and its rows'. Only the button,
    # whose name is the page's promise, says "my file" whatever the page holds.
    markup = re.sub(r"\s+", " ", code(MANUAL))
    words = markup[markup.index('id="delete-box"') : markup.index('id="toast"')]
    words += markup[markup.index('id="delete" title=') : markup.index("function StepCard")]

    assert '`${file.name} (${count(page.bars, "bar")})`' in markup
    assert 'held.length > 1 ? ["files", "them"] : ["file", "it"]' in markup
    assert re.findall(r"\b(?:my|your) files?\b", words) == ["my file"]
    assert "<span>Delete my file now</span>" in words
    assert [words.count(each) for each in ("${files}", "${them}", "${yours}")] == [3, 2, 2]


def test_the_page_is_inert_until_the_engine_is_ready_and_leaving_it_ends_the_engine() -> None:
    markup = code(MANUAL)
    functions, top = flow()

    assert 'const ready = engine.phase === "ready";' in markup
    assert re.search(r'id="app"[^>]*hidden=\{!ready\} inert=\{!ready\}', markup)
    assert re.search(r'id="loading"[^>]*hidden=\{ready\}', markup)
    assert markup.count("inert") == 1
    # The worker starts with the page alone, or afresh in place of one it ends.
    assert "return () => worker.current?.terminate();" in top
    start = functions["startEngine"]
    assert start.index("worker.current?.terminate()") < start.index("new Worker(")
    assert code(FLOW).count("new Worker(") == 1


def test_the_page_shows_nothing_of_a_call_a_file_or_kit_chosen_since_has_left_behind() -> None:
    # A reply about a file changed since is dropped as it comes, but for the kits, which are of no
    # file. A remap keeps no session, and a kit chosen starts it afresh (ADR 0136), so after each
    # call remapSong and downloadRemap wait on they go on only while the remap they started is
    # still the page's.
    functions, top = flow()
    after = {
        name: re.findall(r"\bawait [^;]*;\s*(\S[^\n]*)", functions[name])
        for name in ("remapSong", "downloadRemap")
    }
    remap = functions["remapSong"]

    assert "const asked = about();" in functions["ask"]
    assert 'if (call === "list_maps" || about() === asked) {' in functions["ask"]
    assert "const theFile = (): unknown => now.current.file;" in top
    assert after["remapSong"] == ["if (now.current.remap.id !== remap.id) {"] * 2
    assert after["downloadRemap"] == ["if (now.current.remap.id !== remap.id) {"]
    assert "asked," not in remap[: remap.rindex("await ")]
    assert "remap: remapAfresh()" in functions["chooseKit"]


def test_a_guitar_pro_call_is_dropped_once_its_file_or_an_instrument_changes() -> None:
    # Its file is apart from the MIDI file, so choosing one leaves the other tab's calls be (ADR
    # 0189). What each call is about is an ID that a file or an instrument chosen renews, and in the
    # tab's other form, any change to a row, the tempo or the song's changes.
    functions, top = flow()
    calls = [
        found
        for name in ("chooseGp", "readTracks", "convertGp", "downloadGp")
        for found in re.findall(r"await \w+\(.*\);", functions[name])
        if "arrayBuffer" not in found
    ]

    rows = [
        found
        for name in ("convertToGp", "sendRows", "downloadToGp")
        for found in re.findall(r"await \w+\(.*\);", functions[name])
    ]

    assert "const theGp = (): unknown => now.current.gp.id;" in top
    assert "const theToGp = (): unknown => now.current.toGp.id;" in top
    assert len(calls) == 5
    assert [call for call in calls if not call.endswith("theGp);")] == []
    assert len(rows) == 4
    assert [call for call in rows if not call.endswith("theToGp);")] == []
    assert 'id: Symbol("to-gp"),' in functions["unmake"]
    changes = ("changeRows", "nameRow", "setBpm", "changeChanges")
    assert [name for name in changes if "unmake(" not in functions[name]] == []
    assert "undefined, about)" in functions["requestForms"]
    assert 'id: Symbol("gp"),' in functions["chooseInstrument"]
    assert {name for name, body in functions.items() if "gpAfresh()" in body} == {
        "chooseGp",
        "deleteFile",
    }
    assert "gp" not in re.findall(r"\w+", functions["choose"] + functions["startOver"])


def test_a_midi_row_s_question_of_another_kit_moves_to_its_own_kit() -> None:
    # A MIDI file doesn't name its drums, so its row's kit may be the mistake (ADR 0207).
    markup = re.sub(r"\s+", " ", code(MANUAL))
    row = markup[markup.index("function ToGp(") : markup.index("function RoundOf(")]

    assert "onKits={() => document.getElementById(`${id}-kit`)?.focus()}" in row
    assert "id={`${id}-kit`}" in row


def test_a_midi_row_s_name_settles_when_sent_and_not_when_its_field_is_left() -> None:
    # Left, the field would move the questions under the pointer, and a click there would miss
    # (ADR 0207). A row's other changes settle its own name in changeRow.
    functions, _ = flow()
    markup = re.sub(r"\s+", " ", code(MANUAL))
    row = markup[markup.index("function ToGp(") : markup.index("function RoundOf(")]
    sent = functions["convertToGp"]

    assert "onChange={(event) => manual.nameRow(row.key, event.target.value)} />" in row
    assert "onBlur" not in row
    assert sent.index("settleNames();") < sent.index("const { toGp } = now.current;")
    assert "named: after.track" in functions["changeRow"]


def test_convert_s_click_settles_the_names_before_the_browser_checks_the_fields() -> None:
    # The browser checks a form's fields after the click on its button, Enter in a field included,
    # and before its submit, so a question a rename drops is gone before it can be asked (ADR 0207).
    markup = re.sub(r"\s+", " ", code(MANUAL))
    run = markup[markup.index('id="to-gp-run"') : markup.index('id="to-gp-get"')]

    assert 'form="to-gp-form"' in run
    assert "onClick={manual.settleNames}" in run
    assert "settleNames: () => flushSync(settleNames)," in code(FLOW)
