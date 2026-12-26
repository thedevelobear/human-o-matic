// The chat's tool layer and its messages (ADRs 0144, 0157 and 0169 to 0172), on the pure modules the
// page runs them from: only the agent's tools run, with their own arguments and the page's session
// and file, a change waits for the user, its lines come from its arguments, the file's name never
// leaves the page, and the calls since the user's last act are counted. The tools' names and
// arguments are held to agent.json, which `build_site.py build` writes first.

import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import * as tools from "../../site/lib/agentTools.ts";
import * as chat from "../../site/lib/chat.ts";

const agent = JSON.parse(await readFile(new URL("../../site/app/api/chat/agent.json", import.meta.url), "utf8"));
const section = (start, bars, group) => ({ start, bars, group, label: "", name: "" });
const SONG = {
  ...tools.noSong,
  session: "0123456789ab",
  toKit: "gm/default",
  sections: [section(0, 8, "A"), section(8, 16, "B"), section(24, 8, "A"), section(32, 16, "B"), section(48, 1, "C")],
};
const MAPS = {
  libraries: [
    ["superior-drummer-3", "Superior Drummer 3"],
    ["superior-drummer-2", "Superior Drummer 2"],
    ["ezdrummer-3", "EZdrummer 3"],
    ["gm", "General MIDI"],
    ["korg-volca-beats", "Korg volca beats"],
  ].map(([id, name]) => ({ id, name, kits: [{ map: `${id}/default`, name: "Default map", articulations: 2, low_confidence: 0 }] })),
};

/** An engine that answers every call with `reply` and keeps what it was asked. */
function engineOf(reply = {}) {
  const asked = [];
  return { asked, engine: async (...call) => (asked.push(call), reply) };
}

test("the page runs the tools the build gives the agent, with their arguments, and no other", async () => {
  const given = Object.fromEntries(agent.tools.map(({ name, schema }) => [name, Object.keys(schema.properties).toSorted()]));
  const { kit_articulations: own, ...calls } = tools.CALLS;

  assert.deepEqual(own, ["map"]);
  assert.deepEqual(Object.fromEntries(Object.entries(calls).map(([name, names]) => [name, names.toSorted()])), given);
  for (const name of ["export", "reset", "presets", "download", "list_maps", "constructor"]) {
    const { engine, asked } = engineOf();
    const { output } = await tools.runTool(name, {}, { engine, song: SONG, hasFile: true });
    assert.deepEqual([output, asked], [{ error: `there is no tool ${name}` }, []]);
  }
});

test("the page puts in the session and the file, whatever the agent names", async () => {
  const { engine, asked } = engineOf({ decisions: [], sections: [], session_id: "aaaaaaaaaaaa", to_kit: "gm/default" });
  const run = (tool, input, has = { song: SONG, hasFile: true }) => tools.runTool(tool, input, { engine, ...has });

  await run("get_sections", { session_id: "ffffffffffff" });
  const opened = await run("open_session", { from_map: "gm", to_map: null, name: "x.mid", midi_path: "/etc/passwd" });
  await run("remap", { from_map: "gm", to_map: "gm", download: true, output_path: "/x.mid" });
  const missing = [
    await run("open_session", { from_map: "gm" }, { song: tools.noSong, hasFile: false }),
    await run("get_sections", {}, { song: tools.noSong, hasFile: true }),
  ];

  assert.deepEqual(asked, [
    ["get_sections", { session_id: SONG.session }, undefined],
    ["open_session", { from_map: "gm", name: "your file" }, true],
    ["remap", { from_map: "gm", to_map: "gm", name: "your file" }, true],
  ]);
  assert.equal(opened.song.session, "aaaaaaaaaaaa");
  assert.deepEqual(missing.map(({ output }) => /^no (MIDI file is attached|song is open)/.test(output.error)), [true, true]);
});

test("each change waits for the user, and nothing else does", () => {
  const changes = ["open_session", "update_sections", "set_hit_types", "set_style", "set_section_controls"];
  const free = ["find_kits", "get_sections", "render", "kit_articulations", "remap", "offer_download"];

  assert.deepEqual([...changes, ...free].filter((tool) => chat.needsApproval(tool, {})), changes);
  assert.equal(chat.needsApproval("render", { take: 0 }), true);
});

test("a change's lines say what its arguments do, each of them", () => {
  const says = (tool, input, song = SONG) => tools.proposal(tool, input, song, MAPS);

  assert.deepEqual(
    says("set_section_controls", { section_ids: [8, 32, 48, 5], controls: { energy: 0.95, groove: 0.2, dynamic_range: null } }),
    [
      "Set B, bars 9 to 24 and bars 33 to 48; C, bar 49; the section at bar 6: " +
        "energy 0.95, groove 0.20, dynamic range taken back",
    ],
  );
  assert.deepEqual(says("set_section_controls", { controls: { skip: true, creative: true, arc: "build", ramp: 2 }, note: "loud" }), [
    "Set the whole song: left as it came in, lets it add notes, arc build, ramp 2",
    'Keep the note "loud"',
  ]);
  assert.deepEqual(says("open_session", { from_map: "gm", to_map: "ezdrummer-3/default", bpm: 120, track: 2 }, tools.noSong), [
    "Open your file, made for General MIDI, to play through EZdrummer 3, at 120 BPM, the drums on track 2",
  ]);
  assert.match(says("open_session", { from_map: "nothing/here" })[1], /starts the song over/);
  assert.deepEqual(
    says("set_hit_types", {
      hit_types: { snare: { soft_below: 60, accent_from: 110 }, kick: {}, hat: null },
      grids: { "4,1": "8th_triplet" },
      unmapped: { 99: "tom.3.hit", 98: "drop" },
      substitutions: { "splash.1.hit": "crash.1.hit" },
    }),
    [
      "Snare: soft below velocity 60, accents from velocity 110",
      "Kick: every note normal",
      "Hat: answer taken back",
      "Bar 5, beat 2: read as 8th triplet",
      "Note 98: left out",
      "Note 99: played as tom.3.hit",
      "Splash.1.hit: played as crash.1.hit",
    ],
  );
  assert.deepEqual(
    says("update_sections", {
      ops: [
        { op: "split", at: 12 },
        { op: "merge", start: 24 },
        { op: "move", start: 8, to: 10 },
        { op: "rename", start: 8, name: "chorus", group: "B" },
      ],
    }),
    [
      "Start a section at bar 13",
      "Join the section at bar 25 to the one before it",
      "Move the start of the section at bar 9 to bar 11",
      'Name the section at bar 9: name "chorus", group "B"',
    ],
  );
  assert.deepEqual(says("set_style", { style: "loose", seed: 3, tightness: 0.5 }), [
    "Drummer: loose",
    "Set the whole song: tightness 0.50",
    "Play the whole song in another take, seed 3",
  ]);
  assert.deepEqual(says("render", { section_ids: [0], take: 2 }), ["Play A, bars 1 to 8 as take 2"]);
});

test("a change's lines say what an empty text, a 0, a false, an empty list and an empty set do, and leaves out only null", () => {
  const says = (tool, input) => tools.proposal(tool, input, SONG, MAPS);
  const controls = { energy: 0, skip: false, creative: false, ramp: 0 };

  assert.deepEqual(says("set_section_controls", { controls, note: "" }), [
    "Set the whole song: energy 0.00, no longer left as it came in, adds no notes, ramp 0",
    "Erase the note kept before",
  ]);
  assert.deepEqual(says("set_section_controls", { controls, note: null }).length, 1);
  assert.deepEqual(says("set_section_controls", { section_ids: [], controls: {} }), ["Set no section: no control"]);
  assert.deepEqual(says("set_style", { style: null, seed: 0, tightness: 0 }), [
    "Set the whole song: tightness 0.00",
    "Play the whole song in another take, seed 0",
  ]);
  assert.match(says("open_session", { from_map: "gm", bpm: 0, track: 0 })[0], /at 0 BPM, the drums on track 0$/);
  assert.deepEqual(says("set_hit_types", { hit_types: { snare: { soft_below: 0 } }, grids: { "0,0": null } }), [
    "Snare: soft below velocity 0",
    "Bar 1, beat 1: answer taken back",
  ]);
  assert.deepEqual(says("update_sections", { ops: [{ op: "rename", start: 0, name: "" }] }), ['Name the section at bar 1: name ""']);
  assert.deepEqual(says("render", { section_ids: [], take: 0 }), ["Play no section as take 0"]);
  for (const [tool, input] of [["set_style", {}], ["set_hit_types", { hit_types: {}, grids: null }], ["update_sections", { ops: [] }]]) {
    assert.deepEqual(says(tool, input), ["Change nothing"], tool);
  }
});

test("a change there are no words for has its arguments as they are for its line", () => {
  assert.deepEqual(tools.proposal("update_sections", { ops: "all" }, SONG, MAPS), ['update_sections: {"ops":"all"}']);
});

test("find_kits gives the closest kits, by a name, its spelling or its initials, and none unlike it", () => {
  const closest = (query) => tools.closestKits(MAPS, query).map(({ map }) => map.split("/")[0]);

  assert.deepEqual(closest("Superior Drummer 3").slice(0, 2), ["superior-drummer-3", "superior-drummer-2"]);
  assert.equal(closest("ez drummer 3")[0], "ezdrummer-3");
  assert.equal(closest("SD3")[0], "superior-drummer-3");
  assert.equal(closest("general midi")[0], "gm");
  assert.deepEqual(closest("my cat"), []);
  assert.deepEqual(closest(""), []);
});

test("a download is offered once nothing is open, with what to listen for", async () => {
  const request = { kind: "conversion", message: "", options: [], details: {} };
  const offer = async (kind, reply, song = SONG) =>
    (await tools.runTool("offer_download", { kind }, { engine: engineOf(reply).engine, song, hasFile: true })).output;
  const rendered = {
    decisions: [],
    summary: { conversion: { changed: [] }, creative: null, guards: {} },
    sections: [{ label: "bars 1 to 8", says: ["quiet"], stats: { many: 1 } }],
  };
  const remapped = (summary) => ({ ...SONG, remap: { args: {}, summary } });

  assert.deepEqual(await offer("humanized", rendered), {
    offered: "humanized",
    to_kit: "gm/default",
    summary: { conversion: { changed: [] }, creative: null },
    sections: [{ label: "bars 1 to 8", says: ["quiet"] }],
  });
  assert.deepEqual(await offer("humanized", { decisions: [request], sections: [] }), { decisions: [request] });
  assert.match((await offer("humanized", rendered, tools.noSong)).error, /no song is open/);
  assert.match((await offer("remapped", {})).error, /nothing is remapped/);
  assert.match((await offer("remapped", {}, remapped(null))).error, /waits for its requests/);
  assert.deepEqual(await offer("remapped", {}, remapped({ notes: 1 })), { offered: "remapped", summary: { notes: 1 } });
});

test("an offer holds until a call changes the file it was of, and no longer", () => {
  const reply = { decisions: [], sections: [], session_id: "aaaaaaaaaaaa", summary: {} };
  const after = (offered, call, args = {}) => tools.learned({ ...SONG, offered }, call, args, reply).offered;
  const changes = ["open_session", "update_sections", "set_hit_types", "set_style", "set_section_controls"];

  assert.deepEqual(changes.map((call) => after("humanized", call)), changes.map(() => null));
  assert.equal(after("humanized", "render", { take: 1 }), null);
  assert.equal(after("remapped", "remap"), null);
  assert.deepEqual(["render", "get_sections", "kit_articulations", "remap"].map((call) => after("humanized", call)), Array(4).fill("humanized"));
  assert.equal(after("remapped", "set_style"), "remapped");
});

test("a form answers the requests with a call of its own, and the agent is told what it set", () => {
  const unmapped = { kind: "unmapped_notes", message: "", options: [], details: { notes: [{ pitch: 98 }] } };
  const tempo = { kind: "tempo", message: "", options: [], details: {} };
  const opening = tools.learned(tools.noSong, "open_session", { from_map: "gm", name: "your file" }, { decisions: [tempo] });
  const remap = { from_map: "gm", to_map: "gm", unmapped: { 99: "drop" } };
  const remapping = tools.learned(SONG, "remap", remap, { decisions: [unmapped] });
  const answered = tools.formCall(remapping, { "unmapped.98": "tom.1.hit" });

  assert.equal(opening.session, null);
  assert.deepEqual(tools.formCall(opening, { bpm: "98" }), {
    tool: "open_session",
    input: { from_map: "gm", name: "your file", bpm: 98 },
  });
  assert.deepEqual(answered, { tool: "remap", input: { ...remap, unmapped: { 99: "drop", 98: "tom.1.hit" } } });
  assert.equal(
    tools.formMessage(tools.proposal(answered.tool, answered.input, remapping, MAPS), []),
    "From the form: Move your file from General MIDI to General MIDI. Note 98: played as tom.1.hit. " +
      "Note 99: left out. No request is left open.",
  );
});

test("a form's answers too long for a message are counted in it", () => {
  const said = tools.formMessage(Array.from({ length: 60 }, (_, at) => `Bar ${at + 1}, beat 1: read as 8th triplet`), []);

  assert.equal(said, "From the form: 60 answers set, too many to list. No request is left open.");
});

const text = (said) => ({ type: "text", text: said });
const call = (tool, state, more = {}) => ({ type: `tool-${tool}`, toolCallId: `${tool}-${state}`, state, input: {}, ...more });
const user = (...parts) => ({ id: "u", role: "user", parts });
const assistant = (...parts) => ({ id: "a", role: "assistant", parts });

test("the calls are counted since the user's last message, or the last change they applied", () => {
  const done = call("render", "output-available");
  const invalid = { type: "dynamic-tool", toolName: "nothing", toolCallId: "x", state: "output-error", input: {} };
  const counted = (...parts) => chat.callsSince([user(text("a")), assistant(done, done), user(text("b")), assistant(...parts)]);

  assert.equal(counted(), 0);
  assert.equal(counted(done, text("c"), invalid, done), 3);
  assert.equal(counted(done, done, call("set_style", "output-available"), done), 1);
  assert.equal(counted(done, call("render", "output-available", { input: { take: 1 } })), 0);
  // One that never ran, closed or refused, is no act of the user's.
  assert.equal(counted(done, call("set_style", "output-error"), call("set_style", "input-available")), 3);
});

test("a read of the sections is shown where their table isn't the one before it", () => {
  const read = (...sections) => call("get_sections", "output-available", { output: { sections } });
  const [verse, chorus] = [section(0, 8, "A"), section(8, 8, "B")];
  const reads = [
    read(verse, chorus),
    // Other facts of it, such as the controls set, are no news of the table.
    read({ ...verse, controls: { energy: 0.5 } }, chorus),
    read(verse, { ...chorus, name: "chorus" }),
    read(verse),
  ];
  const messages = [user(text("a")), assistant(...reads.slice(0, 2)), user(text("b")), assistant(...reads.slice(2))];

  assert.deepEqual(reads.map((each) => chat.newSections(messages, each)), [true, false, true, true]);
});

test("a call waits only in the last message, and leaves the page closed", () => {
  const pending = call("set_style", "input-available");
  const cut = call("render", "input-streaming");
  const messages = [user(text("a")), assistant(pending, cut)];
  const sent = chat.outgoing([...messages, user(text("b"))], []);

  assert.deepEqual(chat.waiting(messages), [pending]);
  assert.deepEqual(chat.waiting([...messages, user(text("b"))]), []);
  assert.equal(sent[1].parts.length, 1);
  assert.deepEqual([sent[1].parts[0].state, sent[1].parts[0].errorText], [
    "output-error",
    "not run: the user wrote the next message instead",
  ]);
});

test("the file's name never leaves the page, wherever the user typed it", () => {
  const name = "My Song (v2).mid";
  const noted = call("set_section_controls", "output-available", { input: { note: "for my song (V2).MID" }, output: { note: name } });
  const sent = JSON.stringify(chat.outgoing([user(text(`open ${name}, ${name}!`)), assistant(noted)], ["other.mid", name]));

  assert.doesNotMatch(sent, /my song/i);
  assert.equal(sent.split("your file").length - 1, 4);
});

test("no part of a name is left by another that it ends with, nor by its accents' other form", () => {
  const sent = (said, ...names) => chat.outgoing([user(text(said))], names)[0].parts[0].text;

  for (const names of [["beat.mid", "acme advert beat.mid"], ["acme advert beat.mid", "beat.mid"]]) {
    assert.equal(sent("use acme advert beat.mid, then beat.mid", ...names), "use your file, then your file");
  }
  const [composed, decomposed] = ["NFC", "NFD"].map((form) => "Café.mid".normalize(form));
  assert.notEqual(composed, decomposed);
  for (const [typed, name] of [[composed, decomposed], [decomposed, composed]]) {
    assert.equal(sent(`open ${typed}`, name), "open your file");
  }
});

test("a message that the file's name made longer is sent at the most the route takes", () => {
  const [sent] = chat.outgoing([user(text("a.mid ".repeat(83)))], ["a.mid"]);

  assert.equal(sent.parts[0].text.length, 500);
});

/** The calls' IDs in a reply's stream, once each is its own, with the parts between. */
async function renamed(messages, parts) {
  const out = [];
  for await (const part of ReadableStream.from(parts).pipeThrough(chat.ownIds(messages))) {
    out.push(part);
  }
  return out;
}

test("a call has an ID of its own, whatever its provider gave the one before it", async () => {
  const one = (id) => [{ type: "tool-input-start", toolCallId: id }, { type: "tool-input-delta", toolCallId: id }, { type: "tool-input-available", toolCallId: id }];
  const idsOf = (parts) => parts.filter(({ toolCallId }) => toolCallId).map(({ toolCallId }) => toolCallId);
  const held = [user(text("a")), assistant(call("render", "output-available", { toolCallId: "call_0" }))];

  // Alone, or unlike any before it, it keeps its own.
  const kept = [{ type: "start-step" }, ...one("call_0"), ...one("call_1")];
  assert.deepEqual(await renamed([user(text("a"))], kept), kept);

  // As the one before it in the conversation, in the step, and in the step before.
  const ids = idsOf(await renamed(held, [{ type: "start-step" }, ...one("call_0"), ...one("call_0"), { type: "start-step" }, one("call_0")[2]]));
  assert.deepEqual([ids.length, new Set(ids).size, ids.includes("call_0")], [7, 3, false]);
  assert.deepEqual([new Set(ids.slice(0, 3)).size, new Set(ids.slice(3, 6)).size], [1, 1]);
  assert.ok(ids.every((id) => /^[a-z0-9]{9}$/.test(id)));
});

test("only the last section table is sent whole", () => {
  const table = (at) => call("get_sections", "output-available", { toolCallId: at, output: { sections: [at] } });
  const [, first, , second] = chat.outgoing([user(text("a")), assistant(table("1")), user(text("b")), assistant(table("2"))], []);

  assert.deepEqual(Object.keys(first.parts[0].output), ["note"]);
  assert.deepEqual(second.parts[0].output, { sections: ["2"] });
});

test("of the replies that grow with the song, those of a tool's last step are sent whole, with their calls and errors", () => {
  const step = { type: "step-start" };
  const set = (at, more) => call("set_section_controls", "output-available", { toolCallId: at, input: { section_ids: [at] }, output: { sections: [at] }, ...more });
  const read = call("get_sections", "output-available", { output: { sections: [] } });
  const articulations = call("kit_articulations", "output-available", { output: { names: ["a"] } });
  const failed = set(9, { state: "output-error", output: undefined, errorText: "no section starts there" });
  const messages = [user(text("a")), assistant(step, articulations, set(1), failed), user(text("b")), assistant(step, set(2), set(3), step, read), user(text("c"))];
  const sent = chat.outgoing(messages, []).flatMap(({ parts }) => parts);
  const sets = sent.filter(({ type }) => type === "tool-set_section_controls");

  // Both of the last step, though the model read the sections since, and may not have told of them.
  assert.deepEqual(sets.map(({ output }) => output && Object.keys(output)[0]), ["note", undefined, "sections", "sections"]);
  assert.deepEqual(sets.map(({ input }) => input.section_ids[0]), [1, 9, 2, 3]);
  assert.equal(sets[1].errorText, "no section starts there");
  assert.deepEqual(sent.find(({ type }) => type === "tool-kit_articulations").output, { names: ["a"] });
});

test("the model's reasoning goes back only since the user's last message", () => {
  const thought = (said) => ({ type: "reasoning", text: said });
  const sent = chat.outgoing([user(text("a")), assistant(thought("old"), text("Hi.")), user(text("b")), assistant(thought("new"), call("render", "output-available", { output: {} }))], []);

  assert.deepEqual(sent.flatMap(({ parts }) => parts).filter(({ type }) => type === "reasoning"), [thought("new")]);
  assert.deepEqual(sent[1].parts, [text("Hi.")]);
});

test("a long reply is sent whole until the user's next message, whatever step came after it, but for a section table", () => {
  const step = { type: "step-start" };
  const set = (at) => call("set_section_controls", "output-available", { toolCallId: at, output: { clamped: [at] } });
  const read = (at) => call("get_sections", "output-available", { toolCallId: at, output: { sections: [at] } });
  const reply = assistant(step, set(1), step, read(2), set(3), step, read(4));
  const outputs = (...more) => chat.outgoing([user(text("a")), assistant(step, set(0)), user(text("b")), reply, ...more], []).flatMap(({ parts }) => parts).filter(({ output }) => output).map(({ output }) => Object.keys(output)[0]);

  assert.deepEqual(outputs(), ["note", "clamped", "note", "clamped", "sections"]);
  assert.deepEqual(outputs(user(text("c"))), ["note", "note", "note", "clamped", "sections"]);
});
