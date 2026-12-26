// The engine under Pyodide in Node: the calls of flow.json on the build's test song give
// the download whose SHA-256 the flow holds, as they do natively, its remap's calls the file
// the remap tool writes, and the Guitar Pro tab's calls their zips and its .gp of MIDI rows (ADRs 0100, 0112, 0131 and 0190), and the
// page's forms and the chat's tools make calls the engine takes. It loads what `uv run python tools/build_site.py build`
// wrote into site/public/engine/, so the build runs first.

import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { access, readFile } from "node:fs/promises";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { fourGroups } from "./song.mjs";
import { vocabulary } from "./vocabulary.mjs";

const site = new URL("../../site/public/engine/", import.meta.url);
const song = new URL("../../build/", import.meta.url);
const flow = JSON.parse(await readFile(new URL("flow.json", import.meta.url), "utf8"));

const WITH_A_FILE = ["open_session", "remap", "gp_tracks", "gp_to_midi"];

/** The engine, loaded afresh. A failure to load it says why, with its stack, on stderr and in
 * the error, so a test that fails at once can be read: a build empties site/public before
 * it writes it again, so one running beside `node --test` fails every test here. */
async function engine() {
  try {
    await access(new URL("engine.json", site)).catch(() => {
      throw new Error(
        "no built engine: run `uv run python tools/build_site.py build` first, and not while " +
          "`node --test` runs, since a build empties site/public before it writes it again",
      );
    });
    const { startEngine } = await import(new URL("engine.js", site).href);
    const steps = [];
    const started = await startEngine({
      base: site,
      read: async (url) => new Uint8Array(await readFile(fileURLToPath(url))),
      place: (url) => fileURLToPath(url),
      progress: (done, step) => steps.push([done, step]),
    });
    return { ...started, steps };
  } catch (error) {
    const reason = `the engine didn't load under Pyodide: ${error?.stack ?? error}`;
    console.error(reason);
    throw new Error(reason, { cause: error });
  }
}

/** The SHA-256 of the file `calls` download from the test song, or from `url`, each other reply
 * checked for an error: the song's bytes go with each call that takes a file, once for each row of a
 * `midi_to_gp`, whose `$size` is the song's, and `$session` is the session the first opened. */
async function downloaded(call, calls, url = new URL(flow.song, song)) {
  const data = new Uint8Array(await readFile(fileURLToPath(url)));
  let session = null;
  let digest = null;
  for (const { call: name, args } of calls) {
    const text = JSON.stringify(args).replaceAll('"$session"', JSON.stringify(session));
    const given = JSON.parse(text.replaceAll('"$size"', String(data.length)));
    const rows = given.rows?.length;
    const sent = rows ? new Uint8Array(Array(rows).fill([...data]).flat()) : WITH_A_FILE.includes(name) ? data : undefined;
    const out = call({ call: name, args: given }, sent);
    if (out instanceof Uint8Array) {
      digest = createHash("sha256").update(out).digest("hex");
      continue;
    }
    const reply = JSON.parse(out);
    assert.equal(reply.error, undefined, `${name}: ${reply.error}`);
    session = reply.session_id ?? session;
  }
  return digest;
}

test("the flow's calls under Pyodide download the file of the flow's SHA-256", async () => {
  const { call, steps } = await engine();

  assert.equal(await downloaded(call, flow.calls), flow.sha256);
  assert.deepEqual(
    steps.map(([, step]) => step),
    ["runtime", "packages", "wheels", "app"],
  );
  assert.equal(steps.at(-1)[0], 1);
});

test("the remap's calls under Pyodide download the file the remap tool writes natively", async () => {
  const { call } = await engine();

  assert.equal(await downloaded(call, flow.remap.calls), flow.remap.sha256);
});

test("the Guitar Pro tab's calls under Pyodide download the zips they download natively", async () => {
  const { call } = await engine();
  const gp = new URL(`../../${flow.gp.song}`, import.meta.url);

  for (const { calls, sha256 } of flow.gp.flows) {
    assert.equal(await downloaded(call, calls, gp), sha256);
  }
});

test("the Guitar Pro tab's MIDI rows under Pyodide download the .gp they download natively", async () => {
  const { call } = await engine();

  assert.equal(await downloaded(call, flow.to_gp.calls), flow.to_gp.sha256);
});

/** Each field's starting value, by name, as the page's form holds it before any change. */
function startingValues(fields, values = {}) {
  for (const field of fields) {
    if (field.type === "group") {
      startingValues(field.fields, values);
    } else if (field.name && !["button", "list"].includes(field.type)) {
      values[field.name] = field.type === "checkbox" ? Boolean(field.checked) : field.value;
    }
  }
  return values;
}

test("the page's forms make calls the engine takes, from opening the song to its download", async () => {
  const { call } = await engine();
  const forms = await import("../../site/lib/forms.js");
  const { downloadName } = await import("../../site/lib/review.js");
  const data = new Uint8Array(await readFile(fileURLToPath(new URL(flow.song, song))));
  const ask = (name, args, file) => {
    const out = call({ call: name, args }, file);
    return out instanceof Uint8Array ? out : JSON.parse(out);
  };
  const maps = ask("list_maps", {});
  const [from] = forms.kitOptions(maps, true);

  const opened = ask("open_session", { name: "My Song (v2).mid", from_map: from.value }, data);
  const fields = opened.decisions.flatMap((request) => forms.form(request));
  const answered = forms.batch(opened.decisions, startingValues(fields));
  const checked = ask(answered.call, { session_id: opened.session_id, ...answered.args });
  const sections = ask("get_sections", { session_id: opened.session_id });
  const [first, second] = sections.sections;
  const styled = ask("set_style", { session_id: opened.session_id });
  const resolved = { ...styled.defaults, ...sections.controls, ...first.controls };
  const tuned = forms.fineTune(forms.GROUP_CONTROLS, resolved, forms.mostRamp(first.bars));
  const values = startingValues(tuned);
  const controls = forms.touchedControls(
    { ...values, energy: "0.9", arc: "build", ramp: "2", creative: true },
    new Set(["energy", "arc", "ramp", "creative"]),
  );
  const set = ask("set_section_controls", {
    session_id: opened.session_id,
    controls,
    section_ids: [first.start],
  });
  const split = forms.sectionEdit("split", second, { at: String(second.start + 3) });
  const edited = ask("update_sections", { session_id: opened.session_id, ops: [split] });
  const file = ask("download", { session_id: opened.session_id });

  assert.equal(from.value, "gm/default");
  assert.deepEqual(
    opened.decisions.map(({ kind }) => kind),
    ["hit_types"],
  );
  assert.equal(answered.call, "set_hit_types");
  assert.deepEqual(checked.decisions, []);
  assert.equal(set.error, undefined, set.error);
  assert.deepEqual(set.clamped, []);
  assert.deepEqual(set.sections[0].controls, { energy: 0.9, arc: "build", creative: true, ramp: 2 });
  assert.equal(edited.sections[2].start, second.start + 2);
  assert.ok(file instanceof Uint8Array && file.length > 0);
  assert.equal(downloadName("My Song (v2).mid", 1), "My Song (v2)-humanized-1.mid");
});

test("the chat's tools make calls the engine takes, from finding a kit to both downloads", async () => {
  const { call } = await engine();
  const tools = await import("../../site/lib/agentTools.ts");
  const data = new Uint8Array(await readFile(fileURLToPath(new URL(flow.song, song))));
  const ask = async (name, args, file) => {
    const out = call({ call: name, args }, file ? data : undefined);
    return out instanceof Uint8Array ? out : JSON.parse(out);
  };
  let state = tools.noSong;
  const run = async (tool, input) => {
    const done = await tools.runTool(tool, input, { engine: ask, song: state, hasFile: true });
    assert.equal(done.output.error, undefined, `${tool}: ${done.output.error}`);
    state = done.song;
    return done.output;
  };
  const answerForms = () => {
    const { tool, input } = tools.formCall(state, startingValues(state.decisions.flatMap((request) => forms.form(request))));
    return run(tool, input);
  };
  const forms = await import("../../site/lib/forms.js");
  const maps = await ask("list_maps", {});

  const { kits } = await run("find_kits", { query: "korg volca" });
  const opened = await run("open_session", { from_map: "gm", to_map: null });
  const waits = await run("offer_download", { kind: "humanized" });
  await answerForms();
  await run("get_sections", {});
  const [first] = state.sections;
  await run("set_section_controls", { controls: { energy: 0.9 }, section_ids: [first.start] });
  const offered = await run("offer_download", { kind: "humanized" });
  const file = await ask("download", { session_id: state.session });

  assert.equal(kits[0].map, "korg-volca-beats/default");
  assert.equal(tools.kitName(maps, "gm"), "General MIDI");
  assert.equal(opened.summary.file, "your file");
  assert.deepEqual(waits.decisions.map(({ kind }) => kind), ["hit_types"]);
  assert.deepEqual([offered.offered, offered.to_kit, offered.sections.length], ["humanized", "gm/default", state.sections.length]);
  assert.ok(file instanceof Uint8Array);

  // A remap, whose requests ask what the kit can't play, answered by a second call of it.
  const asked = await run("remap", { from_map: "gm", to_map: kits[0].map });
  assert.ok(asked.decisions.length);
  const { tool, input } = tools.formCall(
    state,
    Object.fromEntries(state.decisions.map(({ details }) => [`substitutions.${details.source}`, "drop"])),
  );
  assert.deepEqual((await run(tool, input)).decisions, []);
  assert.equal((await run("offer_download", { kind: "remapped" })).summary.to_kit, kits[0].map);
  assert.ok((await ask("remap", { ...state.remap.args, download: true }, true)) instanceof Uint8Array);
});

test("a whole conversation that sets, reads, plays and offers every section of a long song with each message fits the route", async () => {
  const { call } = await engine();
  const tools = await import("../../site/lib/agentTools.ts");
  const { outgoing } = await import("../../site/lib/chat.ts");
  const { MOST_BYTES, MOST_MESSAGES, MOST_TEXT, unfit } = await import("../../site/lib/limits.ts");
  // 396 bars in 108 sections, over four times the 23 of the build's 304-bar song.
  const data = fourGroups(18);
  let state = tools.noSong;
  const messages = [];
  const parts = [];
  const run = async (tool, input) => {
    const ask = async (name, args, file) => JSON.parse(call({ call: name, args }, file ? data : undefined));
    const { output, song } = await tools.runTool(tool, input, { engine: ask, song: state, hasFile: true });
    assert.equal(output.error, undefined, `${tool}: ${output.error}`);
    state = song;
    parts.push({ type: "step-start" }, { type: "reasoning", text: "r".repeat(2000) });
    parts.push({ type: `tool-${tool}`, toolCallId: String(messages.length + parts.length), state: "output-available", input, output });
  };
  const setting = { controls: { energy: 0.65, groove: 0.4, feel: 0.2 }, note: "word ".repeat(40) };
  for (let at = 0; at < MOST_MESSAGES; at += 1) {
    messages.push({ id: `u${at}`, role: "user", parts: [{ type: "text", text: `${at} `.padEnd(MOST_TEXT, "word ") }] });
    if (!at) {
      await run("open_session", { from_map: "gm" });
      if (state.decisions.length) {
        await run("set_hit_types", { hit_types: { snare: { soft_below: 60 } } });
      }
    }
    if (at < 2) {
      await run("set_section_controls", { ...setting, section_ids: state.sections.map(({ start }) => start) });
      await run("get_sections", {});
      await run("render", {});
      await run("offer_download", { kind: "humanized" });
      parts.push({ type: "text", text: "word ".repeat(100) });
    } else {
      // The engine gives the same again, and takes its time.
      parts.push(...messages.at(-2).parts.map((part) => ({ ...part })));
    }
    messages.push({ id: `a${at}`, role: "assistant", parts: parts.splice(0) });
    const sent = outgoing(messages, []);
    const bytes = new TextEncoder().encode(JSON.stringify({ messages: sent })).length;
    assert.equal(unfit(sent), "");
    assert.ok(bytes < MOST_BYTES, `${bytes} bytes at message ${at + 1}`);
  }
});

test("a change's line names the bars it would set, once the sections are edited and once the song is opened again", async () => {
  const { call } = await engine();
  const tools = await import("../../site/lib/agentTools.ts");
  const ask = async (name, args, file) => JSON.parse(call({ call: name, args }, file ? fourGroups() : undefined));
  let state = tools.noSong;
  const run = async (tool, input) => {
    const done = await tools.runTool(tool, input, { engine: ask, song: state, hasFile: true });
    assert.equal(done.output.error, undefined, `${tool}: ${done.output.error}`);
    state = done.song;
  };
  const input = { section_ids: [0], controls: { energy: 0.9 } };
  const line = () => tools.proposal("set_section_controls", input, state, null)[0];
  /** The bars that the engine sets for that line. */
  const set = async () => {
    const { sections } = await ask("set_section_controls", { session_id: state.session, ...input });
    return sections.map(({ label }) => label).join();
  };

  await run("open_session", { from_map: "gm" });
  const [{ bars }, second] = state.sections;
  for (const [op, length] of [
    [{ op: "split", at: 1 }, 1],
    [{ op: "merge", start: 1 }, bars],
    [{ op: "merge", start: bars }, bars + second.bars],
  ]) {
    await run("update_sections", { ops: [op] });
    const label = length === 1 ? "bar 1" : `bars 1 to ${length}`;
    assert.deepEqual([line(), await set()], [`Set A, ${label}: energy 0.90`, label]);
  }
  await run("open_session", { from_map: "gm" });
  assert.equal(line(), `Set A, bars 1 to ${bars}: energy 0.90`);
});

test("the presets under Pyodide equal vocabulary.md's rows at their starting points", async () => {
  const { call } = await engine();

  assert.deepEqual(JSON.parse(call({ call: "presets", args: {} })), await vocabulary());
});

// Each group's answers on the four-group song, by tab kind; a kind not named is left unanswered,
// so it is "your call". A's last repeat, a bit harder, keeps it under C by less than a ramp asks.
const ANSWERS = {
  A: { energy: "quiet intro", soft: "soft notes tucked away", last: "a bit harder" },
  B: { energy: "chorus, big and open", groove: "steady and even", last: "big last chorus" },
  C: { fill: "fill, big into the chorus" },
  D: { energy: "halftime, heavy" },
};
const RAMP = "build into it over 2 bars";

test("on a four-group song the flow asks each question get_sections gives, once, counted", async () => {
  const { call } = await engine();
  const forms = await import("../../site/lib/forms.js");
  const questions = await import("../../site/lib/questions.js");
  const ask = (name, args, file) => {
    const reply = JSON.parse(call({ call: name, args }, file));
    assert.equal(reply.error, undefined, `${name}: ${reply.error}`);
    return reply;
  };
  const presets = ask("presets", {});
  const opened = ask("open_session", { name: "four.mid", from_map: "gm" }, fourGroups());
  const session_id = opened.session_id;
  const send = (calls) => calls.map(({ call: name, args }) => ask(name, { session_id, ...args }));
  // The count, as the page keeps it: the kits window, the check batch, then each question tab
  // the first time its round is sent.
  const asked = new Set(["kits"]);
  const fields = opened.decisions.flatMap((request) => forms.form(request));
  const checked = forms.batch(opened.decisions, startingValues(fields));
  assert.deepEqual(send([checked])[0].decisions, []);
  asked.add("check");

  const styled = ask("set_style", { session_id });
  const songTabs = questions.songTabs(presets, { ...styled.defaults, style: styled.style });
  const song = { answered: { drummer: 0 }, hand: {}, fine: {} };
  const { controls: wide } = questions.songControls(songTabs, song, { presets });
  send(questions.songCalls(wide, styled.style));
  songTabs.forEach((tab) => asked.add(tab.id));

  // Each question by its section, as `start: question`: what get_sections gives when it is due,
  // a group's own questions when its round is drawn, and a ramp question once both its groups
  // are asked about (ADR 0108); and what the flow's tabs asked.
  const given = [];
  const covered = [];
  const groupsAsked = new Set();
  let sections = ask("get_sections", { session_id });
  const order = [...new Set(sections.sections.map((section) => section.group))];
  const isRamp = (question) => questions.kindOf(question) === "ramp";
  const due = () =>
    sections.sections.flatMap((each, index) => {
      const after = sections.sections[index + 1];
      const ready = after && groupsAsked.has(each.group) && groupsAsked.has(after.group);
      return ready ? each.questions.filter(isRamp).map((question) => `${each.start}: ${question}`) : [];
    });
  // A round's send, as the page's: its calls, the questions counted, and the sections again.
  const sends = [];
  const sendRound = (group, tabs, draft) => {
    const context = {
      presets,
      song: sections.controls,
      defaults: styled.defaults,
      members: questions.membersOf(sections, group),
    };
    const calls = questions.groupCalls(questions.groupControls(tabs, draft, context).controls);
    for (const tab of tabs.filter((each) => !asked.has(each.id))) {
      asked.add(tab.id);
      const leading = sections.sections.filter((each) => tab.sections.includes(each.start));
      covered.push(
        ...(tab.kind === "ramp"
          ? leading.map((each) => `${each.start}: ${each.questions.find(isRamp)}`)
          : [`${tab.id.split("-").at(-1)}: ${tab.question}`]),
      );
    }
    send(calls);
    sends.push(calls);
    groupsAsked.add(group);
    sections = ask("get_sections", { session_id });
    given.push(...due());
    return [];
  };
  for (const group of order) {
    const members = questions.membersOf(sections, group);
    given.push(
      ...members.flatMap((each) =>
        each.questions.filter((question) => !isRamp(question)).map((question) => `${each.start}: ${question}`),
      ),
    );
    const tabs = questions.groupTabs(sections, group, presets, styled.defaults);
    const answered = {};
    for (const tab of tabs) {
      const name = ANSWERS[group][tab.kind];
      if (name) {
        answered[tab.id] = tab.rows.indexOf(name);
      }
    }
    // The group's round is applied as the page moves on by its Next button (ADR 0124): a Ramp
    // question that brings up joins it and keeps it, and the next click applies the whole round
    // again with it, then moves on.
    const draft = { answered, hand: {}, fine: {} };
    const sent = sends.length;
    let shown = tabs;
    let applied;
    for (;;) {
      const done = await questions.applyRound({
        tabs: shown,
        draft,
        applied,
        send: (each, given) => sendRound(group, each, given),
        due: () => questions.rampTabs(sections, groupsAsked, presets, styled.defaults),
        stay: true,
      });
      applied = done.applied;
      if (done.move) {
        break;
      }
      for (const tab of done.joined) {
        const most = tab.rows.indexOf(RAMP);
        if (most !== -1) {
          answered[tab.id] = most;
        }
      }
      shown = [...shown, ...done.joined];
    }
    const [first, again] = sends.slice(sent);
    if (again) {
      const ramps = shown.filter((tab) => tab.kind === "ramp");
      const own = again.filter((each) => !ramps.some((tab) => tab.sections.includes(each.args.section_ids[0])));
      assert.deepEqual(own, first);
    }
    // Moving on again sends nothing: the round is as it was applied.
    const left = await questions.applyRound({ tabs: shown, draft, applied, send: () => assert.fail("sent") });
    assert.equal(left.move, true);
  }

  const ramps = sections.sections.flatMap((each) => each.questions).filter(isRamp);
  const controls = Object.fromEntries(sections.sections.map((each) => [each.start, each.controls]));
  assert.deepEqual(order, ["A", "B", "C", "D"]);
  assert.deepEqual(covered.toSorted(), [...new Set(given)].toSorted());
  assert.equal(new Set(covered).size, covered.length);
  assert.deepEqual(ramps, []);
  assert.deepEqual(
    covered.map((question) => questions.kindOf(question.split(": ").slice(1).join(": "))),
    ["energy", "soft", "last", "energy", "groove", "last", "ramp", "fill", "energy", "groove", "ramp"],
  );
  // ADR 0090's count: one for the kits, one for the check batch, one for each question tab, and
  // A alone asks three before its ramp: no limit of two a group.
  assert.equal(asked.size, 2 + songTabs.length + covered.length);
  assert.equal(asked.size, 15);
  assert.equal(controls[0].ramp, 2);
  assert.equal(controls[12].ramp, 0);
  assert.equal(controls[8].energy, 0.4);
  assert.equal(controls[4].energy, 0.8);
  assert.ok(!("tightness" in controls[4]));
  assert.equal(controls[18].energy, 0.9);
  assert.deepEqual(sections.controls, { tightness: 0.85 });
  assert.equal(sections.style, "tight");
});

test("a call off the allowlist is an error in plain words under Pyodide", async () => {
  const { call } = await engine();

  const reply = JSON.parse(call({ call: "export", args: {} }));

  assert.match(reply.error, /^the request: call: Input should be/);
});
