// The manual page's Guitar Pro tab, `site/components/manual/`, run as the page runs it, by the app's
// own React, with a stand-in for the engine's worker: its file is apart from the MIDI file, each call
// sends the file with every answer so far, a choice changed drops what came of the one before, and
// "Delete my file now" leaves nothing of either file (ADR 0189). Its other form, a switch away, sends
// every row's file one after another with every answer so far, shows what is asked or refused under
// its row, and a row changed drops what came of it (ADR 0194). The hook draws no page here, so React
// needs of the DOM only what is here, and the tab's markup is drawn from what the hook holds.

import "./tsx.mjs";

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { afterEach, mock, test } from "node:test";
import { setImmediate as turn } from "node:timers/promises";

// Loaded before there is a document, since React looks one over as it loads.
const app = createRequire(new URL("../../site/package.json", import.meta.url));
const { createElement } = app("react");
const { createRoot } = app("react-dom/client");
const { renderToStaticMarkup } = app("react-dom/server");

/** The file pickers of the page, each showing the file it was given last. */
const pickers = Object.fromEntries(["midi", "remap-midi", "gp-score"].map((id) => [id, { id, value: "" }]));
const saved = [];
const focused = [];
/** Where the page scrolled to, and how, a focus that scrolls among them. */
const scrolled = [];
const element = (selector) => ({
  scrollIntoView: ({ behavior }) => scrolled.push([selector, behavior]),
  focus(options) {
    focused.push(selector);
    if (!options?.preventScroll) {
      scrolled.push([selector, "focus"]);
    }
  },
});
/** Whether the reader asked for less motion. */
let still = false;
globalThis.matchMedia = (query) => ({ matches: query === "(prefers-reduced-motion: no-preference)" && !still });
/** What the hook returned as React last drew it. */
let current = () => undefined;
/** Whether the browser finds `selector`: the tab's own elements, `#gp-` and `#to-gp-`, once React has
 * drawn them, and the rest of the page, which isn't drawn here, always. */
const found = (selector) =>
  !/^#(?:to-)?gp-/.test(selector) ||
  renderToStaticMarkup(createElement(GuitarPro, { manual: current() })).includes(`id="${selector.slice(1)}"`);
globalThis.window = globalThis;
globalThis.HTMLIFrameElement = class {};
globalThis.document = {
  nodeType: 9,
  addEventListener() {},
  body: { append() {} },
  querySelector: (selector) => (found(selector) ? element(selector) : null),
  querySelectorAll: (selector) =>
    Object.values(pickers).filter(({ id }) => selector === 'input[type="file"]' || selector.split(", ").includes(`#${id}`)),
  createElement: () => ({
    click() {
      saved.push(this.download);
    },
    remove() {},
  }),
};
/** The Blob URLs that still open. */
const live = new Set();
URL.createObjectURL = (blob) => {
  const url = `blob:${blob.type}:${saved.length}`;
  live.add(url);
  return url;
};
URL.revokeObjectURL = (url) => live.delete(url);
globalThis.fetch = () => assert.fail("the page sent a request");
mock.timers.enable({ apis: ["setTimeout"] });

const { DRUMS, SKIP, useManual } = await import("../../site/components/manual/useManual.ts");
const { GuitarPro } = await import("../../site/components/manual/Manual.tsx");
const { WorkButton } = await import("../../site/components/WorkButton.tsx");

const TRACKS = [
  { name: "Lead", drums: false, guess: "odin-iii" },
  { name: "Kit", drums: true, guess: null },
  { name: "Kit", drums: true, guess: null },
  { name: "", drums: false, guess: "plain" },
];
const GM = { id: "gm", name: "General MIDI", kits: [{ map: "gm/default", name: "Default", articulations: 1, low_confidence: 0 }] };
const unnamed = { kind: "unmapped_notes", message: "What is it?", answer_with: ["unmapped"], options: [], details: { kit: "guitar-pro/default", notes: [{ pitch: 30, count: 2, positions: [[0, 0]] }] } };
const choke = {
  kind: "conversion",
  message: "What should it play?",
  answer_with: ["substitutions"],
  options: [{ value: "crash.1.hit", label: "The crash" }, { value: "drop", label: "Leave it out" }],
  details: { source: "crash.1.choke", count: 1 },
};
const CHANGES = [{ track: 1, what: "<b>A wah</b> isn't played", bars: [[0, 1]], more: 0 }];
const loose = {
  kind: "ambiguous_bars",
  message: "Which grid is it on?",
  answer_with: ["grids"],
  options: [],
  details: { bars: [{ bar: 0, beats: [{ beat: 1, grid: "16th", alternatives: ["8th_triplet"], largest_offset_ms: 20 }] }] },
};
const INSTRUMENTS = {
  guitars: [{ id: "odin-iii", name: "Odin III", tunings: ["8str F# Standard", "6str E Standard"], standard: "6str E Standard" }],
  bass: { tunings: ["4str E Standard", "5str B Standard"], standard: "4str E Standard" },
};

/** The engine's stand-in. Track 1's guitar can't play it, and each drum track asks until answered. */
const ANSWERS = {
  list_maps: () => ({ libraries: [GM] }),
  kit_articulations: () => ({ articulations: ["kick.hit"] }),
  gp_tracks: ({ name }) =>
    name === "broken.gp" ? { error: "broken.gp: not a file saved by Guitar Pro 7 or later" } : { tracks: TRACKS, guitars: [{ id: "odin-iii", name: "Odin III" }] },
  gp_to_midi: ({ choices, download }) => {
    const refused = choices[0]?.instrument === "odin-iii" ? [{ track: 0, why: "Odin III can't play a note in bar 2 of Lead" }] : [];
    const decisions = [1, 2]
      .filter((track) => choices[track] && !choices[track].unmapped)
      .map((track) => ({ track, requests: [unnamed, choke] }));
    if (download && !refused.length && !decisions.length) {
      return new Uint8Array(1);
    }
    return { files: Object.keys(choices).length, decisions, refused, changes: CHANGES, count: 1 };
  },
  gp_instruments: () => INSTRUMENTS,
  reset: () => ({}),
  open_session: ({ name }) =>
    name === "broken.mid"
      ? { error: "broken.mid: not a MIDI file" }
      : { session_id: "0123456789ab", to_kit: "gm/default", summary: { bars: 4 }, sections: [], decisions: [] },
  set_style: () => ({ error: "the engine failed; start over" }),
  remap: () => ({ decisions: [], summary: { written: 1, dropped: 0, to_kit: "gm/default" } }),
  // A guitar in 6str E Standard, or an Other row of the track Deep, can't play its row, each drum row
  // asks until answered, as a remap asks, and then the Kit track's unclear beats are asked on its
  // first row.
  midi_to_gp: ({ rows, download }) => {
    const refused = rows.flatMap(({ tuning, track, instrument }, row) =>
      tuning === "6str E Standard" || (instrument === "other" && track === "Deep")
        ? [{ row, why: `a note in bar 2 is out of reach of every string of ${track}` }]
        : [],
    );
    const remapped = { ...unnamed, answer_with: ["unmapped", "from_map"] };
    const drums = rows.flatMap(({ instrument, unmapped }, row) => (instrument.includes("/") && !unmapped ? [{ row, requests: [remapped] }] : []));
    const first = rows.findIndex(({ track }) => track === "Kit");
    const beats = !drums.length && first >= 0 && !rows[first].grids ? [{ row: first, requests: [loose] }] : [];
    const decisions = [...drums, ...beats];
    if (download && !refused.length && !decisions.length) {
      return new Uint8Array(3);
    }
    const changes = [{ row: 2, what: "Drum sound 30 is left out", bars: [[0, 1]], more: 0 }];
    return { tracks: new Set(rows.map(({ track }) => track)).size, decisions, refused, changes, count: 1 };
  },
};
const engine = { asked: [], held: false, waiting: [], ended: 0 };
const release = () => engine.waiting.splice(0).forEach((answer) => answer());
globalThis.Worker = class {
  postMessage({ id, request: { call, args }, file }) {
    const reply = ANSWERS[call](args);
    const data = { id, out: reply instanceof Uint8Array ? reply : JSON.stringify(reply), error: reply.error };
    engine.asked.push({ call, args, file });
    engine.waiting.push(() => this.onmessage({ data }));
    if (!engine.held) {
      queueMicrotask(release);
    }
  }
  terminate() {
    engine.ended += 1;
  }
};

let root;
afterEach(() => root.unmount());

/** The hook as the page holds it: `manual()` is what it last returned. */
async function opened() {
  Object.assign(engine, { asked: [], held: false, waiting: [], ended: 0 });
  Object.values(pickers).forEach((picker) => Object.assign(picker, { value: "" }));
  still = false;
  [saved, focused, scrolled].forEach((list) => list.splice(0));
  live.clear();
  let manual;
  current = () => manual;
  root = createRoot({ nodeType: 1, tagName: "DIV", ownerDocument: document, addEventListener() {} });
  root.render(createElement(() => ((manual = useManual()), null)));
  await settled();
  return () => manual;
}

async function settled() {
  for (let left = 50; left; left--) {
    await turn();
  }
}

/** Choose a file by the picker `id`, as the browser has it. */
async function pick(manual, id, name) {
  pickers[id].value = name;
  const choose = id === "gp-score" ? manual().chooseGp : manual().choose;
  choose(new File([name], name), pickers[id]);
  await settled();
}

async function convert(manual) {
  manual().convertGp({ preventDefault() {} });
  await settled();
}

const draw = (manual) => renderToStaticMarkup(createElement(GuitarPro, { manual: manual() }));
const sent = () => engine.asked.filter(({ call }) => call === "gp_to_midi").map(({ args }) => args.choices);

test("a file's tracks show their first guesses, and a drum track takes the last kit chosen", async () => {
  const manual = await opened();
  await pick(manual, "gp-score", "song.gp");
  const first = draw(manual);

  assert.deepEqual(manual().page.gp.choices, ["odin-iii", "", "", "plain"]);
  assert.deepEqual([...first.matchAll(/<label for="gp-track-\d">([^<]*)/g)].map(([, name]) => name), ["1. Lead", "2. Kit", "3. Kit", "4. No name"]);
  assert.equal(first.match(/<select[^>]* required=""/g).length, 4);
  assert.equal(first.match(/<option value=""/g).length, 2);

  manual().chooseInstrument(1, SKIP);
  await settled();
  assert.deepEqual(manual().page.gp.choices, ["odin-iii", SKIP, "", "plain"]);
  manual().chooseInstrument(2, "gm/default");
  await settled();
  assert.deepEqual(manual().page.gp.choices, ["odin-iii", SKIP, "gm/default", "plain"]);
  await pick(manual, "gp-score", "other.gp");
  assert.deepEqual(manual().page.gp.choices, ["odin-iii", "gm/default", "gm/default", "plain"]);
});

test("from a file to the zip, with only the questions that came up, each track's answers its own", async () => {
  const manual = await opened();
  await pick(manual, "gp-score", "My Song.gp");
  manual().chooseInstrument(1, "gm/default");
  await settled();
  await convert(manual);

  // A guitar that can't play its track offers another for it, and the other tracks' questions stay.
  assert.equal(manual().page.problem.text, "1 track can't be played as chosen: choose another instrument below.");
  assert.equal(focused.at(-1), "#gp-track-0");
  assert.match(draw(manual), /aria-invalid="true" aria-describedby="gp-track-0-refused".*?<p id="gp-track-0-refused"[^>]*>Odin III can&#x27;t play/s);
  manual().chooseInstrument(0, "plain");
  manual().answerGp(1, "unmapped.30", "kick.hit");
  manual().answerGp(2, "unmapped.30", "drop");
  manual().answerGp(2, "substitutions.crash.1.choke", "drop");
  await settled();
  const asking = draw(manual);
  const radios = [...asking.matchAll(/type="radio"[^>]*? name="([^"]*)"/g)].map(([, name]) => name);
  // The switch between the tab's forms aside.
  assert.equal(new Set(radios).size, 3, "each track's radios are a group of their own");
  // The two tracks ask the same, so each one's questions are in a group with the track's name.
  const groups = [...asking.matchAll(/<div role="group" aria-labelledby="([^"]*)"><h3 id="([^"]*)"[^>]*>([^<]*)<\/h3>(.*?)<\/fieldset>/gs)];
  assert.deepEqual(groups.map(([, by, id, name]) => [by === id, name]), [[true, "2. Kit"], [true, "3. Kit"]]);
  assert.ok(groups.every(([, , , , asks]) => /Note 30/.test(asks) && /crash\.1\.choke/.test(asks)));
  assert.doesNotMatch(asking, /another kit/);
  assert.match(asking, /id="gp-get"[^>]* hidden=""/);
  await convert(manual);

  const last = {
    0: { instrument: "plain" },
    1: { instrument: "gm/default", unmapped: { 30: "kick.hit" }, substitutions: { "crash.1.choke": "crash.1.hit" } },
    2: { instrument: "gm/default", unmapped: { 30: "drop" }, substitutions: { "crash.1.choke": "drop" } },
    3: { instrument: "plain" },
  };
  const done = draw(manual);
  assert.deepEqual(sent().at(-1), last);
  assert.equal(manual().page.status.text, "Converted: 4 MIDI files.");
  assert.equal(focused.at(-1), "#gp-get");
  assert.match(done, /<li>2\. Kit, bar 1: &lt;b&gt;A wah&lt;\/b&gt; isn&#x27;t played<\/li>/);
  assert.match(done, /id="gp-run"[^>]* hidden=""/);
  assert.doesNotMatch(done, /id="gp-(?:done|get)"[^>]* hidden=""/);

  manual().downloadGp();
  await settled();
  assert.deepEqual(saved, ["My Song-converted-1.zip"]);
  assert.deepEqual([...live], ["blob:application/zip:0"]);
  assert.equal(manual().page.gp.saved, "Saved as My Song-converted-1.zip.");
  assert.deepEqual(engine.asked.at(-1).args, { name: "My Song.gp", choices: last, download: true });
  assert.ok(engine.asked.filter(({ call }) => call.startsWith("gp_")).every(({ file }) => file.length > 0));
});

test("while only questions are open there is no result and no download, and they can be sent", async () => {
  const manual = await opened();
  await pick(manual, "gp-score", "song.gp");
  manual().chooseInstrument(0, "plain");
  manual().chooseInstrument(1, "gm/default");
  await settled();
  await convert(manual);

  const asking = draw(manual);
  assert.deepEqual(manual().page.gp.refused, {});
  assert.equal(manual().page.status.text, "4 questions came up: answer below, then convert.");
  assert.equal(manual().page.gp.made, null);
  assert.match(asking, /id="gp-done"[^>]* hidden=""/);
  assert.match(asking, /id="gp-get"[^>]* hidden=""/);
  assert.doesNotMatch(asking, /id="gp-run"[^>]* (?:hidden|disabled)=""/);
});

test("an instrument chosen drops its own track's answers, the list and a reply under way, and a skipped track isn't sent", async () => {
  const manual = await opened();
  await pick(manual, "gp-score", "song.gp");
  manual().chooseInstrument(0, "plain");
  manual().chooseInstrument(1, "gm/default");
  await settled();
  await convert(manual);
  manual().answerGp(1, "unmapped.30", "kick.hit");
  manual().answerGp(2, "unmapped.30", "kick.hit");
  await settled();
  await convert(manual);
  assert.ok(manual().page.gp.made);

  manual().chooseInstrument(1, "gm/other");
  await settled();
  assert.deepEqual([manual().page.gp.made, Object.keys(manual().page.gp.answers)], [null, ["2"]]);
  engine.held = true;
  await convert(manual);
  manual().chooseInstrument(1, SKIP);
  release();
  await settled();
  assert.deepEqual([manual().page.gp.made, manual().page.gp.asked, manual().page.status.text], [null, {}, ""]);
  engine.held = false;
  await convert(manual);
  assert.deepEqual(Object.keys(sent().at(-1)), ["0", "2", "3"]);
  assert.ok(manual().page.gp.made);
});

test("the two tabs' files are apart, and a conversion goes on as a MIDI file is chosen", async () => {
  const manual = await opened();
  await pick(manual, "midi", "drums.mid");
  await pick(manual, "gp-score", "song.gp");
  assert.equal(manual().page.file.name, "drums.mid");
  assert.equal(pickers.midi.value, "drums.mid");
  [0, 1, 2].forEach((track) => manual().chooseInstrument(track, SKIP));
  await settled();

  engine.held = true;
  await convert(manual);
  await pick(manual, "remap-midi", "other.mid");
  release();
  await settled();
  assert.deepEqual([manual().page.file.name, manual().page.gp.file.name], ["other.mid", "song.gp"]);
  assert.deepEqual(Object.values(pickers).map(({ value }) => value), ["", "other.mid", "song.gp"]);
  assert.ok(manual().page.gp.made);
});

test("Delete my file now leaves nothing of either file, and ends the worker that held them", async () => {
  const manual = await opened();
  await pick(manual, "midi", "drums.mid");
  await pick(manual, "gp-score", "song.gp");
  [0, 1, 2].forEach((track) => manual().chooseInstrument(track, SKIP));
  await settled();
  await convert(manual);
  manual().downloadGp();
  await settled();
  // A MIDI file chosen since doesn't lose track of the zip's URL.
  await pick(manual, "midi", "other.mid");
  assert.equal(live.size, 1);
  const ended = engine.ended;

  manual().deleteFile();
  await settled();
  const { file, gp, urls } = manual().page;
  assert.deepEqual([file, gp.file, gp.tracks, gp.made, gp.saved, urls], [null, null, [], null, "", []]);
  assert.equal(live.size, 0);
  assert.equal(engine.ended, ended + 1);
  assert.deepEqual(Object.values(pickers).map(({ value }) => value), ["", "", ""]);
  assert.equal(manual().page.deleted, "Your files are deleted: the engine that held them has ended, and starts again.");

  await pick(manual, "gp-score", "song.gp");
  manual().deleteFile();
  await settled();
  assert.equal(manual().page.deleted, "Your file is deleted: the engine that held it has ended, and starts again.");
});

test("a file that isn't a .gp, or can't be read, says why, and nothing can be converted", async () => {
  const manual = await opened();
  await pick(manual, "gp-score", "old.gp5");
  assert.equal(manual().page.problem.text, "old.gp5 isn't a .gp file: save it as one in Guitar Pro 7 or later");
  assert.equal(manual().page.gp.file, null);

  await pick(manual, "gp-score", "broken.gp");
  assert.equal(manual().page.problem.text, "broken.gp: not a file saved by Guitar Pro 7 or later");
  assert.match(draw(manual), /id="gp-run"[^>]* disabled=""/);
});

// MIDI to Guitar Pro, the tab's other form.

const toGp = (manual) => manual().page.toGp;
const keys = (manual) => toGp(manual).rows.map(({ key }) => key);
const midiSent = () => engine.asked.filter(({ call }) => call === "midi_to_gp");

/** Add a row, choose its file and what played it. */
async function addRow(manual, name, type, kit) {
  manual().addRow();
  await settled();
  const key = keys(manual).at(-1);
  manual().chooseRowFile(key, new File([name.repeat(2)], name));
  await settled();
  manual().chooseRowType(key, type);
  if (kit) {
    manual().chooseRowKit(key, kit);
  }
  await settled();
  return key;
}

async function convertRows(manual) {
  manual().convertToGp({ preventDefault() {} });
  await settled();
}

/** A band of four rows: a guitar, two drum rows of one track, and a bass, at 120 BPM. */
async function band(manual) {
  manual().showGpForm("toGp");
  await settled();
  manual().setBpm("120");
  await addRow(manual, "Lead.mid", "odin-iii");
  await addRow(manual, "kit-a.mid", DRUMS, "gm/default");
  await addRow(manual, "kit-b.mid", DRUMS);
  await addRow(manual, "low.midi", "bass");
  const [, a, b] = keys(manual);
  manual().nameRow(a, "Kit");
  manual().nameRow(b, "Kit");
  await settled();
}

test("the switch shows one form at a time, and each keeps what it holds while the other is shown", async () => {
  const manual = await opened();
  await pick(manual, "gp-score", "song.gp");
  manual().chooseInstrument(1, "gm/default");
  await settled();
  const first = draw(manual);
  assert.match(first, /<legend>Convert<\/legend>/);
  const forms = [...first.matchAll(/type="radio" id="gp-direction-\d" name="gp-direction"( checked="")? value="(\w+)"/g)];
  assert.deepEqual(forms.map(([, on, value]) => [value, Boolean(on)]), [
    ["toMidi", true],
    ["toGp", false],
  ]);
  assert.match(first, /<div id="to-gp" hidden="">/);
  assert.doesNotMatch(first, /<div id="to-midi" hidden="">/);

  manual().showGpForm("toGp");
  await settled();
  await addRow(manual, "drums.mid", DRUMS);
  manual().showGpForm("toMidi");
  manual().showGpForm("toGp");
  await settled();
  assert.match(draw(manual), /<div id="to-midi" hidden="">/);
  assert.deepEqual([manual().page.gp.file.name, manual().page.gp.choices[1], toGp(manual).rows[0].file.name], ["song.gp", "gm/default", "drums.mid"]);
  // A drum row takes the last kit chosen on the tab, in either form.
  assert.equal(toGp(manual).rows[0].kit, "gm/default");
  assert.equal(engine.asked.filter(({ call }) => call === "gp_instruments").length, 1);
});

test("from MIDI files to the .gp, with only the questions that came up, each under its row", async () => {
  const manual = await opened();
  await band(manual);
  const [lead, a, b, low] = keys(manual);
  const rows = toGp(manual).rows;
  // A file names its track until it is named, a kit chosen fills the drum rows with none, and a
  // guitar and the bass take their standard tunings.
  assert.deepEqual(rows.map(({ track, kit, tuning }) => [track, kit, tuning]), [
    ["Lead", "", "6str E Standard"],
    ["Kit", "gm/default", ""],
    ["Kit", "gm/default", ""],
    ["low", "", "4str E Standard"],
  ]);
  const drawn = draw(manual);
  assert.deepEqual([...drawn.matchAll(/<legend>([^<]*)<\/legend>/g)].map(([, name]) => name).slice(1), ["1. Lead", "2. Kit", "3. Kit", "4. low"]);
  assert.deepEqual([...drawn.matchAll(/<select id="to-gp-0-tuning"[^>]*>(.*?)<\/select>/g)][0][1].match(/value="[^"]*"/g), ['value="8str F# Standard"', 'value="6str E Standard"']);
  assert.match(drawn, /<input id="to-gp-bpm" type="number" required="" min="3.577" max="1000" step="any" value="120"\/>/);
  await convertRows(manual);

  // Odin III can't play its row in that tuning, which is marked; the drum rows ask under each.
  assert.equal(manual().page.problem.text, "1 row can't be played as chosen: choose another tuning or type below.");
  assert.equal(focused.at(-1), `#to-gp-${lead}-tuning`);
  const asking = draw(manual);
  assert.match(asking, /<select id="to-gp-0-tuning" aria-invalid="true" aria-describedby="to-gp-0-refused">.*?<p id="to-gp-0-refused"[^>]*>a note in bar 2 is out of reach/s);
  // A MIDI file doesn't name its drums, so each drum row's question offers its own kit again.
  for (const key of [a, b]) {
    assert.match(asking, new RegExp(`<fieldset id="to-gp-${key}-row">.*?Note 30.*?Read the file with another kit.*?</fieldset>`, "s"));
  }
  assert.match(asking, /id="to-gp-get"[^>]* hidden=""/);
  manual().chooseTuning(lead, "8str F# Standard");
  manual().answerRow(a, "unmapped.30", "kick.hit");
  manual().answerRow(b, "unmapped.30", "drop");
  await settled();
  await convertRows(manual);
  assert.equal(manual().page.status.text, "1 question came up: answer below, then convert.");
  assert.deepEqual(toGp(manual).rows.map(({ asked }) => asked?.forms.length ?? 0), [0, 1, 0, 0]);
  manual().answerRow(a, "grids.0,1", "8th_triplet");
  await settled();
  await convertRows(manual);

  const done = draw(manual);
  const { args, file } = midiSent().at(-1);
  assert.deepEqual(args, {
    bpm: 120,
    rows: [
      { name: "Lead.mid", size: 16, track: "Lead", instrument: "odin-iii", tuning: "8str F# Standard" },
      { name: "kit-a.mid", size: 18, track: "Kit", instrument: "gm/default", unmapped: { 30: "kick.hit" }, grids: { "0,1": "8th_triplet" } },
      { name: "kit-b.mid", size: 18, track: "Kit", instrument: "gm/default", unmapped: { 30: "drop" } },
      { name: "low.midi", size: 16, track: "low", instrument: "bass", tuning: "4str E Standard" },
    ],
  });
  // Every row's file, one after another.
  assert.equal(new TextDecoder().decode(file), "Lead.midLead.midkit-a.midkit-a.midkit-b.midkit-b.midlow.midilow.midi");
  assert.equal(manual().page.status.text, "Converted: 3 tracks in one Guitar Pro file.");
  assert.equal(focused.at(-1), "#to-gp-get");
  assert.match(done, /<li>3\. Kit, bar 1: Drum sound 30 is left out<\/li>/);
  assert.match(done, /id="to-gp-run"[^>]* hidden=""/);
  assert.doesNotMatch(done, /id="to-gp-(?:done|get)"[^>]* hidden=""/);

  manual().downloadToGp();
  await settled();
  assert.deepEqual(saved, ["Lead-converted-1.gp"]);
  assert.deepEqual([...live], ["blob:application/octet-stream:0"]);
  assert.equal(toGp(manual).saved, "Saved as Lead-converted-1.gp.");
  assert.deepEqual(midiSent().at(-1).args, { ...args, download: true });
  // The visit's downloads are counted from every tab.
  await pick(manual, "gp-score", "song.gp");
  [0, 1, 2].forEach((track) => manual().chooseInstrument(track, SKIP));
  await settled();
  await convert(manual);
  manual().downloadGp();
  await settled();
  assert.deepEqual(saved, ["Lead-converted-1.gp", "song-converted-2.zip"]);
});

test("a changed row drops its answers, its track's unclear beats' and the result, and keeps the other rows' answers", async () => {
  const manual = await opened();
  await band(manual);
  const [lead, a, b, low] = keys(manual);
  manual().chooseTuning(lead, "8str F# Standard");
  await settled();
  await convertRows(manual);
  manual().answerRow(a, "unmapped.30", "kick.hit");
  manual().answerRow(b, "unmapped.30", "kick.hit");
  await settled();
  await convertRows(manual);
  await convertRows(manual);
  assert.ok(toGp(manual).made);
  const answers = () => toGp(manual).rows.map(({ answers }) => Object.keys(answers).join());

  // Another tempo or tuning drops the result alone, since no answer is of them.
  manual().setBpm("90");
  manual().chooseTuning(low, "5str B Standard");
  await settled();
  assert.deepEqual([toGp(manual).made, answers()], [null, ["", "unmapped,grids", "unmapped", ""]]);
  // A kit changed drops its row's answers and its track's unclear beats', but no other answer.
  manual().chooseRowKit(b, "gm/other");
  await settled();
  assert.deepEqual(answers(), ["", "unmapped", "", ""]);
  assert.equal(manual().page.drumKit, "gm/other");
  // A row removed is a row its track no longer holds.
  await convertRows(manual);
  manual().answerRow(b, "unmapped.30", "drop");
  await settled();
  await convertRows(manual);
  manual().answerRow(a, "grids.0,1", "16th");
  await settled();
  await convertRows(manual);
  assert.ok(toGp(manual).made);
  manual().removeRow(b);
  await settled();
  assert.deepEqual([toGp(manual).made, answers(), keys(manual)], [null, ["", "unmapped", ""], [lead, a, low]]);

  // A reply that comes back after a row changed is dropped.
  engine.held = true;
  await convertRows(manual);
  manual().nameRow(low, "Bass");
  release();
  await settled();
  assert.deepEqual([toGp(manual).made, manual().page.status.text], [null, ""]);
  engine.held = false;
  await convertRows(manual);
  assert.deepEqual(midiSent().at(-1).args.rows.map(({ track }) => track), ["Lead", "Kit", "Bass"]);
});

/** The band converted once Kit's rows have their notes' answers, and its first row its beats'. */
async function answered(manual) {
  await band(manual);
  const [lead, a, b] = keys(manual);
  manual().chooseTuning(lead, "8str F# Standard");
  await settled();
  await convertRows(manual);
  manual().answerRow(a, "unmapped.30", "kick.hit");
  manual().answerRow(b, "unmapped.30", "drop");
  await settled();
  await convertRows(manual);
  manual().answerRow(a, "grids.0,1", "16th");
  await settled();
  await convertRows(manual);
  assert.ok(toGp(manual).made);
  return () => toGp(manual).rows.map(({ answers }) => Object.keys(answers).join());
}

const named = (manual) => toGp(manual).rows.map(({ named }) => named);

test("a name typed through another track's keeps that track's answers, and settles when sent or with its row", async () => {
  const manual = await opened();
  const answers = await answered(manual);
  const [, , , low] = keys(manual);

  // "Kit 2" passes through "Kit" as it is typed.
  for (const typed of ["K", "Ki", "Kit", "Kit ", "Kit 2"]) {
    manual().nameRow(low, typed);
  }
  await settled();
  assert.deepEqual([toGp(manual).made, answers(), named(manual)], [null, ["", "unmapped,grids", "unmapped", ""], ["Lead", "Kit", "Kit", "low"]]);
  // Sent, it settles, and Kit, which never held the row, keeps its answers.
  await convertRows(manual);
  assert.deepEqual([answers(), named(manual)], [["", "unmapped,grids", "unmapped", ""], ["Lead", "Kit", "Kit", "Kit 2"]]);
  assert.deepEqual(midiSent().at(-1).args.rows.map(({ track }) => track), ["Lead", "Kit", "Kit", "Kit 2"]);

  // The row's other change settles it too: typed into Kit, a tuning changed asks Kit's beats again.
  manual().nameRow(low, "Kit");
  await settled();
  assert.deepEqual(answers(), ["", "unmapped,grids", "unmapped", ""]);
  manual().chooseTuning(low, "5str B Standard");
  await settled();
  assert.deepEqual([answers(), named(manual)], [["", "unmapped", "unmapped", ""], ["Lead", "Kit", "Kit", "Kit"]]);
});

test("a name settled by sending drops the beats' answers of the track it joins and of the one it leaves", async () => {
  const manual = await opened();
  const answers = await answered(manual);
  const [, a, b, low] = keys(manual);

  manual().nameRow(low, "Kit");
  await convertRows(manual);
  assert.deepEqual(answers(), ["", "unmapped", "unmapped", ""]);
  manual().answerRow(a, "grids.0,1", "16th");
  await settled();
  await convertRows(manual);
  assert.ok(toGp(manual).made);

  manual().nameRow(b, "Snare");
  await convertRows(manual);
  assert.deepEqual([answers(), named(manual)], [["", "unmapped", "", ""], ["Lead", "Kit", "Snare", "Kit"]]);
});

/** The IDs of the questions drawn that the browser won't send the form without. */
const required = (manual) => [...draw(manual).matchAll(/<select [^>]*>/g)].map(([tag]) => tag).filter((tag) => /required/.test(tag) && /-request/.test(tag)).map((tag) => tag.match(/id="([^"]+)"/)[1]);

test("Convert's click settles a name before the fields are checked, so a question it drops goes unanswered", async () => {
  const manual = await opened();
  await band(manual);
  const [lead, a, b] = keys(manual);
  manual().chooseTuning(lead, "8str F# Standard");
  await settled();
  await convertRows(manual);
  manual().nameRow(a, "Toms");
  await settled();
  assert.ok(required(manual).some((id) => id.startsWith(`to-gp-${a}-`)));
  assert.ok(required(manual).some((id) => id.startsWith(`to-gp-${b}-`)));

  // Toms takes the row from Kit: both rows' questions go, and nothing is left to answer.
  manual().settleNames();
  await settled();
  assert.deepEqual(required(manual), []);
  await convertRows(manual);
  const sent = midiSent().at(-1).args.rows;
  assert.deepEqual(sent.map(({ track, unmapped }) => [track, unmapped]), [["Lead", undefined], ["Toms", undefined], ["Kit", undefined], ["low", undefined]]);
});

test("a row removed with a name typed but not settled leaves only its settled track", async () => {
  const manual = await opened();
  await band(manual);
  await convertRows(manual);
  const [lead, a, b, low] = keys(manual);
  const asking = () => toGp(manual).rows.map(({ asked }) => asked !== null);
  assert.deepEqual(asking(), [false, true, true, false]);

  // Typed into Kit but never sent, the row was never Kit's, whose questions stay.
  manual().nameRow(low, "Kit");
  manual().removeRow(low);
  await settled();
  assert.deepEqual([asking(), keys(manual)], [[false, true, true], [lead, a, b]]);
  // Typed out of Kit, it still was: Kit holds a row fewer, and its questions go.
  manual().nameRow(b, "Snare");
  manual().removeRow(b);
  await settled();
  assert.deepEqual([asking(), keys(manual)], [[false, false], [lead, a]]);
});

test("a row's file chosen or a row removed drops every track's beats' answers, since its time signature may be theirs", async () => {
  const manual = await opened();
  const answers = await answered(manual);
  const [, a] = keys(manual);
  const again = async () => {
    await convertRows(manual);
    assert.deepEqual(toGp(manual).rows[1].decisions.map(({ kind }) => kind), ["ambiguous_bars"]);
    manual().answerRow(a, "grids.0,1", "16th");
    await settled();
  };

  // A row added has no file yet, so it moves no bar line; its file may.
  manual().addRow();
  await settled();
  const waltz = keys(manual).at(-1);
  assert.deepEqual(answers(), ["", "unmapped,grids", "unmapped", "", ""]);
  manual().chooseRowFile(waltz, new File(["waltz"], "Waltz.mid"));
  await settled();
  assert.deepEqual(answers(), ["", "unmapped", "unmapped", "", ""]);
  manual().chooseRowType(waltz, "other");
  await again();
  await convertRows(manual);
  assert.deepEqual(answers(), ["", "unmapped,grids", "unmapped", "", ""]);
  manual().removeRow(waltz);
  await settled();
  assert.deepEqual(answers(), ["", "unmapped", "unmapped", ""]);

  // An answer chosen but not sent goes with its question, which names its beats by the old bars.
  await again();
  manual().chooseRowFile(keys(manual).at(-1), new File(["low"], "low.mid"));
  await settled();
  await convertRows(manual);
  assert.ok(midiSent().at(-1).args.rows.every(({ grids }) => !grids));
});

test("a row's file chosen keeps another track's questions about its kit, and what is chosen there", async () => {
  const manual = await opened();
  await band(manual);
  await convertRows(manual);
  const [lead, a] = keys(manual);
  manual().answerRow(a, "unmapped.30", "drop");
  manual().chooseRowFile(lead, new File(["lead"], "Lead.mid"));
  await settled();
  const { decisions, asked } = toGp(manual).rows[1];
  assert.deepEqual([decisions.map(({ kind }) => kind), asked.values["unmapped.30"]], [["unmapped_notes"], "drop"]);
});

/** Add a change of the song's of `kind` from `bar`, and give it `value`: its key. */
async function addChange(manual, bar, kind, value) {
  manual().addChange();
  const { key } = toGp(manual).changes.at(-1);
  manual().changeChange(key, { kind });
  manual().changeChange(key, { bar });
  manual().changeChange(key, { value });
  await settled();
  return key;
}

test("the song's changes go by their bars from 0, a time signature drops every track's beats' answers, and a tempo the result alone", async () => {
  const manual = await opened();
  const answers = await answered(manual);
  const [, a] = keys(manual);
  const kept = ["", "unmapped,grids", "unmapped", ""];
  const dropped = ["", "unmapped", "unmapped", ""];

  // A change added drops the result, and its bar takes the focus.
  manual().addChange();
  const time = toGp(manual).changes[0].key;
  assert.equal(focused.at(-1), `#to-gp-change-${time}-bar`);
  assert.deepEqual([toGp(manual).made, answers()], [null, kept]);
  assert.match(
    draw(manual),
    new RegExp(
      `<fieldset id="to-gp-change-${time}"><legend>Change 1</legend>.*?<label for="to-gp-change-${time}-bar">From bar</label>` +
        `.*?<label for="to-gp-change-${time}-value">Time signature, such as 5/4</label><input id="to-gp-change-${time}-value" type="text" required="" value=""/>` +
        `.*?id="to-gp-change-${time}-remove"[^>]*>Remove this change</button></fieldset></div><button type="button" id="to-gp-add-change"[^>]*>\\+ Add a change</button>`,
      "s",
    ),
  );
  // A time signature with no value yet, or turned into a tempo and back, moves no bar line.
  manual().changeChange(time, { bar: "9" });
  manual().changeChange(time, { kind: "tempo" });
  manual().changeChange(time, { kind: "time" });
  await settled();
  assert.deepEqual(answers(), kept);
  // One given moves them, so every track's unclear beats are asked again.
  manual().changeChange(time, { value: " 5 / 4 " });
  await settled();
  assert.deepEqual(answers(), dropped);
  await convertRows(manual);
  manual().answerRow(a, "grids.0,1", "16th");
  await settled();
  await convertRows(manual);
  assert.ok(toGp(manual).made);

  // A tempo drops the result alone, as the BPM does.
  const tempo = await addChange(manual, "17", "tempo", "150.5");
  assert.deepEqual([toGp(manual).made, answers()], [null, kept]);
  assert.match(draw(manual), new RegExp(`<input id="to-gp-change-${tempo}-value" type="number" required="" min="3.577" max="1000" step="any" value="150.5"/>`));
  await convertRows(manual);
  const { args } = midiSent().at(-1);
  assert.deepEqual([args.bpm, args.times, args.bpms], [120, { 8: [5, 4] }, { 16: 150.5 }]);
  assert.ok(toGp(manual).made);
  manual().removeChange(tempo);
  await settled();
  assert.deepEqual([toGp(manual).made, answers()], [null, kept]);
  manual().removeChange(time);
  await settled();
  assert.deepEqual([toGp(manual).changes, answers()], [[], dropped]);
  await convertRows(manual);
  assert.deepEqual(Object.keys(midiSent().at(-1).args), ["bpm", "rows"]);
});

test("the BPM or a tempo changed clears what was said of the result, or of a reply still to come", async () => {
  const manual = await opened();
  await answered(manual);
  const said = () => [manual().page.status.text, manual().page.problem.text];
  assert.deepEqual(said(), ["Converted: 3 tracks in one Guitar Pro file.", ""]);
  manual().setBpm("121");
  await settled();
  assert.deepEqual([toGp(manual).made, said()], [null, ["", ""]]);

  // A tempo given as the files convert drops the reply, and they are no longer converting.
  engine.held = true;
  await convertRows(manual);
  assert.deepEqual(said(), ["Converting the files", ""]);
  await addChange(manual, "17", "tempo", "150");
  assert.deepEqual(said(), ["", ""]);
  release();
  await settled();
  assert.deepEqual([toGp(manual).made, said()], [null, ["", ""]]);
});

test("a change that can't be made is marked under it and takes the focus, and nothing is sent", async () => {
  const manual = await opened();
  await band(manual);
  await addChange(manual, "9", "time", "5/4");
  const again = await addChange(manual, "9", "time", "3/4");
  const sent = midiSent().length;
  await convertRows(manual);

  assert.equal(midiSent().length, sent);
  assert.equal(manual().page.problem.text, "1 change can't be made as given: see below.");
  assert.equal(focused.at(-1), `#to-gp-change-${again}-bar`);
  const id = `to-gp-change-${again}`;
  assert.match(
    draw(manual),
    new RegExp(
      `<input id="${id}-bar" type="number" required="" min="1" max="10000" step="1" aria-invalid="true" aria-describedby="${id}-problem" value="9"/>` +
        `.*?<p id="${id}-problem"[^>]*>Another change gives bar 9&#x27;s time signature already.</p>`,
      "s",
    ),
  );
  // A change clears the marks, which the next Convert gives again.
  manual().changeChange(again, { value: "33/4" });
  manual().changeChange(again, { bar: "10" });
  await settled();
  assert.deepEqual(toGp(manual).changes.map(({ problem }) => problem), [null, null]);
  await convertRows(manual);
  assert.equal(focused.at(-1), `#${id}-value`);
  assert.match(draw(manual), new RegExp(`<input id="${id}-value" type="text" required="" aria-invalid="true" aria-describedby="${id}-problem" value="33/4"/>`));
  assert.equal(toGp(manual).changes[1].problem.text, "A time signature is 1 to 32 beats, /, then 1, 2, 4, 8, 16 or 32, such as 5/4.");
  // Bar 1's tempo is the BPM's, but a tempo can share a bar with a time signature.
  manual().changeChange(again, { kind: "tempo" });
  manual().changeChange(again, { bar: "1" });
  manual().changeChange(again, { value: "90" });
  await settled();
  await convertRows(manual);
  assert.equal(toGp(manual).changes[1].problem.text, "Bar 1's tempo is the BPM above: change it there.");
  // A tempo moves no bar line, but its change clears what was said of the marks too.
  manual().changeChange(again, { bar: "9" });
  await settled();
  assert.deepEqual([toGp(manual).changes[1].problem, manual().page.problem.text], [null, ""]);
  await convertRows(manual);
  assert.equal(midiSent().length, sent + 1);
  assert.deepEqual([midiSent().at(-1).args.times, midiSent().at(-1).args.bpms], [{ 8: [5, 4] }, { 8: 90 }]);
});

test("a refused Other row asks for another type, which has its mark until a time signature moves its bar", async () => {
  const manual = await opened();
  manual().showGpForm("toGp");
  await settled();
  manual().setBpm("120");
  const key = await addRow(manual, "Deep.mid", "other");
  await convertRows(manual);

  assert.equal(manual().page.problem.text, "1 row can't be played as chosen: choose another type below.");
  assert.equal(focused.at(-1), `#to-gp-${key}-type`);
  const drawn = draw(manual);
  assert.match(drawn, new RegExp(`<select id="to-gp-${key}-type" required="" aria-invalid="true" aria-describedby="to-gp-${key}-refused">`));
  assert.doesNotMatch(drawn, /-tuning"/);
  // A refusal names a bar as the bar lines counted it, so one moved drops it.
  await addChange(manual, "1", "time", "2/4");
  assert.equal(toGp(manual).rows[0].refused, "");
  assert.doesNotMatch(draw(manual), /aria-invalid|-refused"/);
});

test("a row needs its MIDI file, and a file that isn't one says why", async () => {
  const manual = await opened();
  manual().showGpForm("toGp");
  await settled();
  assert.match(draw(manual), /id="to-gp-run"[^>]* disabled=""/);
  manual().addRow();
  await settled();
  const [key] = keys(manual);
  assert.equal(focused.at(-1), `#to-gp-${key}-clip`);

  await convertRows(manual);
  assert.equal(manual().page.problem.text, "Choose a MIDI file for row 1.");
  const id = `to-gp-${key}-clip`;
  assert.match(draw(manual), new RegExp(`aria-invalid="true" aria-describedby="${id}-problem".*?<p id="${id}-problem"[^>]*>Choose this row&#x27;s MIDI file.</p>`, "s"));
  assert.deepEqual([focused.at(-1), scrolled.at(-1)], [`#${id}`, [`#${id}-problem`, "smooth"]]);
  assert.equal(midiSent().length, 0);
  manual().chooseRowFile(key, new File(["x"], "song.gp"));
  await settled();
  assert.equal(manual().page.problem.text, "song.gp isn't a .mid or .midi file");
  assert.equal(toGp(manual).rows[0].file, null);
  manual().chooseRowFile(key, new File(["x"], "song.mid"));
  await settled();
  assert.doesNotMatch(draw(manual), /aria-invalid/);
});

test("Delete my file now leaves nothing of the rows' files either", async () => {
  const manual = await opened();
  await pick(manual, "midi", "drums.mid");
  await band(manual);
  manual().chooseTuning(keys(manual)[0], "8str F# Standard");
  manual().removeRow(keys(manual)[2]);
  manual().removeRow(keys(manual)[1]);
  await settled();
  await convertRows(manual);
  manual().downloadToGp();
  await settled();
  assert.equal(live.size, 1);

  manual().deleteFile();
  await settled();
  const { file, toGp: rows, urls } = manual().page;
  assert.deepEqual([file, rows.rows, rows.made, rows.bpm, urls], [null, [], null, "", []]);
  assert.equal(live.size, 0);
  assert.equal(manual().page.deleted, "Your files are deleted: the engine that held them has ended, and starts again.");
});

// The buttons that work (ADR 0209).

const EVENT = { preventDefault() {} };
/** The IDs of the tab's buttons that show they work, each with its ring. */
const working = (manual) => [...draw(manual).matchAll(/<button id="([^"]*)"[^>]*aria-busy="true" aria-disabled="true"[^>]*>[^<]*<svg[^>]*animate-spin/g)].map(([, id]) => id);
const asked = (name) => engine.asked.filter(({ call }) => call === name).length;

async function letGo() {
  engine.held = false;
  release();
  await settled();
}

test("Convert and Download show that they work until the engine answers, and start nothing twice", async () => {
  const manual = await opened();
  engine.held = true;
  await pick(manual, "gp-score", "song.gp");
  assert.match(draw(manual), /<p id="gp-chosen"[^>]*>Chosen: song\.gp<svg[^>]*animate-spin/);
  await letGo();
  assert.doesNotMatch(draw(manual), /animate-spin/);
  [0, 1, 2].forEach((track) => manual().chooseInstrument(track, SKIP));
  await settled();

  engine.held = true;
  await convert(manual);
  await convert(manual);
  assert.deepEqual([working(manual), sent().length], [["gp-run"], 1]);
  await letGo();
  assert.deepEqual(working(manual), []);

  engine.held = true;
  manual().downloadGp();
  manual().downloadGp();
  await settled();
  assert.doesNotMatch(draw(manual), /id="gp-get"[^>]* disabled=""/);
  assert.match(draw(manual), /id="gp-get"[^>]*aria-busy="true"/);
  await letGo();
  assert.deepEqual([saved.length, manual().works("gp-get")], [1, false]);
});

test("a choice changed as Convert works stops it showing so, and the next one is not ended by the one before", async () => {
  const manual = await opened();
  await band(manual);
  engine.held = true;
  await convertRows(manual);
  assert.deepEqual(working(manual), ["to-gp-run"]);
  manual().setBpm("90");
  await settled();
  assert.deepEqual(working(manual), []);

  // The first reply, dropped, comes while the second conversion works.
  await convertRows(manual);
  assert.equal(midiSent().length, 2);
  engine.waiting.shift()();
  await settled();
  assert.deepEqual(working(manual), ["to-gp-run"]);
  await letGo();
  assert.deepEqual(working(manual), []);
});

test("a song's opening, a step being drawn and a remap show that they work, and end with an error too", async () => {
  const manual = await opened();
  await pick(manual, "midi", "broken.mid");
  engine.held = true;
  manual().openSong(EVENT);
  manual().openSong(EVENT);
  await settled();
  assert.deepEqual([manual().works("open"), asked("reset")], [true, 1]);
  await letGo();
  assert.deepEqual([manual().works("open"), manual().page.problem.text], [false, "broken.mid: not a MIDI file"]);

  // Another file, whose choice drops the opening under way.
  engine.held = true;
  manual().openSong(EVENT);
  await settled();
  await pick(manual, "midi", "drums.mid");
  assert.equal(manual().works("open"), false);
  await letGo();
  manual().openSong(EVENT);
  await settled();
  assert.equal(manual().page.step, "check");

  engine.held = true;
  manual().confirmCheck(EVENT);
  await settled();
  assert.deepEqual(["confirm", "enter-drummer"].map(manual().works), [true, true]);
  await letGo();
  assert.deepEqual(["confirm", "enter-drummer"].map(manual().works), [false, false]);
  assert.equal(manual().page.problem.text, "the engine failed; start over");

  engine.held = true;
  manual().remapSong(EVENT);
  await settled();
  assert.equal(manual().works("remap-run"), true);
  manual().chooseKit("remap", "to", "gm/default");
  await settled();
  assert.equal(manual().works("remap-run"), false);
  await letGo();
});

test("a button that works keeps the focus and takes no click, nor the Enter that sends its form", () => {
  const events = [];
  const event = { preventDefault: () => events.push("prevented") };
  const button = (working) => WorkButton({ working, onClick: () => events.push("clicked"), children: "Convert" }).props;

  button(false).onClick(event);
  button(true).onClick(event);
  assert.deepEqual(events, ["clicked", "prevented"]);
  assert.deepEqual([button(true).disabled, button(true)["aria-disabled"], button(false)["aria-busy"]], [undefined, true, undefined]);
});

// The errors scrolled to (ADR 0210).

test("an error scrolls smoothly to the alert line, the same one again too, and at once for less motion", async () => {
  const manual = await opened();
  const all = () => scrolled.splice(0);
  await pick(manual, "gp-score", "old.gp5");
  await pick(manual, "gp-score", "old.gp5");
  assert.deepEqual(all(), Array(2).fill(["#problem", "smooth"]));

  // From the engine, with nothing left above it that would go once it is scrolled to.
  await pick(manual, "gp-score", "broken.gp");
  assert.deepEqual([all(), manual().page.status.text], [[["#problem", "smooth"]], ""]);
  still = true;
  await pick(manual, "gp-score", "broken.gp");
  assert.deepEqual(all(), [["#problem", "instant"]]);

  // An error taken away moves nothing.
  manual().showGpForm("toGp");
  await settled();
  assert.deepEqual(all(), []);
});

test("an error marked at a field scrolls to the first mark, with the focus on its field, which doesn't jump there", async () => {
  const manual = await opened();
  await pick(manual, "gp-score", "song.gp");
  [1, 2].forEach((track) => manual().chooseInstrument(track, SKIP));
  await settled();
  for (const _ of [1, 2]) {
    scrolled.length = 0;
    await convert(manual);
    assert.deepEqual([focused.at(-1), scrolled], ["#gp-track-0", [["#gp-track-0-refused", "smooth"]]]);
  }

  await band(manual);
  const lead = keys(manual)[0];
  scrolled.length = 0;
  await convertRows(manual);
  assert.deepEqual([focused.at(-1), scrolled], [`#to-gp-${lead}-tuning`, [[`#to-gp-${lead}-refused`, "smooth"]]]);

  const [first] = [await addChange(manual, "3", "time", "5/7"), await addChange(manual, "4", "time", "5/7")];
  scrolled.length = 0;
  await convertRows(manual);
  assert.deepEqual([focused.at(-1), scrolled], [`#to-gp-change-${first}-value`, [[`#to-gp-change-${first}-problem`, "smooth"]]]);
});
