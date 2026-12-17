// The manual page's Guitar Pro tab, `site/components/manual/`, run as the page runs it, by the app's
// own React, with a stand-in for the engine's worker: its file is apart from the MIDI file, each call
// sends the file with every answer so far, a choice changed drops what came of the one before, and
// "Delete my file now" leaves nothing of either file (ADR 0189). The hook draws no page here, so React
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
const element = (selector) => ({ scrollIntoView() {}, focus: () => focused.push(selector) });
globalThis.window = globalThis;
globalThis.HTMLIFrameElement = class {};
globalThis.document = {
  nodeType: 9,
  addEventListener() {},
  body: { append() {} },
  querySelector: element,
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

const { SKIP, useManual } = await import("../../site/components/manual/useManual.ts");
const { GuitarPro } = await import("../../site/components/manual/Manual.tsx");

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
  [saved, focused].forEach((list) => list.splice(0));
  live.clear();
  let manual;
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
  assert.equal(new Set(radios).size, 2, "each track's radios are a group of their own");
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
