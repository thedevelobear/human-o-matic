// The chat's flow, `site/components/chat/useAgent.ts`, run as the page runs it, by the app's own
// React and AI SDK, with a stand-in for the engine's worker and one for the route. A change runs only
// once the user applies it, a call runs once, on the file it was made for, and nothing is sent by
// itself once that file is gone. No page is drawn, so React needs of the DOM only what is here.

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { afterEach, mock, test } from "node:test";
import { setImmediate as turn } from "node:timers/promises";

// Loaded before there is a document, since React looks one over as it loads.
const app = createRequire(new URL("../../site/package.json", import.meta.url));
const { createElement } = app("react");
const { createRoot } = app("react-dom/client");

/** The names of the files the page has saved. */
const saved = [];
/** Where the page scrolled to, and how. */
const scrolled = [];
globalThis.window = globalThis;
globalThis.matchMedia = () => ({ matches: true });
globalThis.HTMLIFrameElement = class {};
globalThis.document = {
  nodeType: 9,
  addEventListener() {},
  body: { append() {} },
  querySelector: (selector) => ({ scrollIntoView: ({ behavior }) => scrolled.push([selector, behavior]) }),
  createElement: () => ({
    click() {
      saved.push(this.download);
    },
    remove() {},
  }),
};

const { useAgent } = await import("../../site/components/chat/useAgent.ts");
const { ownIds } = await import("../../site/lib/chat.ts");
const { FULL, MOST_MESSAGES, textOf } = await import("../../site/lib/limits.ts");
// The page's clock, which moves only when a test says so.
mock.timers.enable({ apis: ["setTimeout"] });

/** The worker's stand-in: it keeps each call, and answers it with ANSWERS, while `held` only once
 * `release` is called. */
const engine = { asked: [], held: false, waiting: [] };
const release = () => engine.waiting.splice(0).forEach((answer) => answer());
const section = (start, bars, group = "A") => ({ start, bars, label: "", group });
/** What `open_session` finds. */
const SECTIONS = [section(0, 4), section(4, 4, "B")];
const TEMPO = { kind: "tempo", message: "How fast?", options: [], details: {} };
const ANSWERS = {
  list_maps: () => ({ libraries: [] }),
  reset: () => ({}),
  // At the track 1 it asks for a tempo first.
  open_session: ({ track, bpm }) =>
    track === 1 && !bpm
      ? { decisions: [TEMPO] }
      : { session_id: "0123456789ab", to_kit: "gm/default", sections: SECTIONS, decisions: [] },
  // A merge makes one section of them all, a split cuts the first, and a rename moves none.
  update_sections: ({ ops: [{ op, at }] }) => ({
    sections: op === "merge" ? [section(0, 8)] : op === "split" ? [section(0, at), section(at, 4 - at), section(4, 4, "B")] : SECTIONS,
  }),
  set_section_controls: () => ({ decisions: [] }),
  // It takes no seed below 0.
  set_style: ({ seed }) => (seed < 0 ? { error: "seed -1 is below 0" } : { decisions: [] }),
  render: () => ({ decisions: [], sections: [], summary: { conversion: {}, creative: null } }),
  remap: ({ to_map, download }) => (download ? new Uint8Array(1) : { decisions: [], summary: { to_kit: to_map } }),
  download: () => new Uint8Array(1),
};
globalThis.Worker = class {
  postMessage({ id, request: { call, args } }) {
    const reply = ANSWERS[call](args);
    const data = { id, out: reply instanceof Uint8Array ? reply : JSON.stringify(reply) };
    engine.asked.push({ call, args });
    engine.waiting.push(() => this.onmessage({ data }));
    if (!engine.held) {
      queueMicrotask(release);
    }
  }
  terminate() {}
};

/** The route's stand-in: it keeps each conversation sent, and streams the next of `replies`, which
 * stays open when it has no end, and is waited for when it is a promise. */
const route = { sent: [], replies: [] };
globalThis.fetch = async (_, { body }) => {
  const { messages } = JSON.parse(body);
  route.sent.push(messages);
  const parts = [{ type: "start" }, { type: "start-step" }, ...((await route.replies.shift()) ?? says("Done."))];
  const events = new ReadableStream({
    start(stream) {
      parts.forEach((part) => stream.enqueue(part));
      if (["finish", "error"].includes(parts.at(-1).type)) {
        stream.close();
      }
    },
  })
    .pipeThrough(ownIds(messages))
    .pipeThrough(new TransformStream({ transform: (part, out) => out.enqueue(`data: ${JSON.stringify(part)}\n\n`) }))
    .pipeThrough(new TextEncoderStream());
  return new Response(events, { headers: { "content-type": "text/event-stream" } });
};
const styles = (...each) => each.map((seed) => calls("set_style", { seed }));
const END = [{ type: "finish-step" }, { type: "finish" }];
const says = (delta) => [{ type: "text-start", id: "0" }, { type: "text-delta", id: "0", delta }, { type: "text-end", id: "0" }, ...END];
const calls = (toolName, input = {}, toolCallId = crypto.randomUUID()) => ({ type: "tool-input-available", toolCallId, toolName, input });

let root;
afterEach(() => root.unmount());

/** The hook as the page holds it: `agent()` is what it last returned. */
async function opened(...replies) {
  Object.assign(engine, { asked: [], held: false, waiting: [] });
  Object.assign(route, { sent: [], replies });
  saved.length = 0;
  scrolled.length = 0;
  let agent;
  root = createRoot({ nodeType: 1, tagName: "DIV", ownerDocument: document, addEventListener() {} });
  root.render(createElement(() => ((agent = useAgent()), null)));
  await settled();
  return () => agent;
}

/** Every reply and drawing under way done with: by turns of the event loop, with no time gone by. */
async function drawn() {
  for (let left = 200; left; left--) {
    await turn();
  }
}

/** The same, and what came up read, for the half second after which it can be applied. */
async function settled() {
  await drawn();
  mock.timers.tick(500);
  await drawn();
}

const attach = (agent, name) => agent().attach({ files: [new File(["x"], name)], value: name });
const partsOf = (agent, tool) => agent().messages.flatMap(({ parts }) => parts).filter(({ type }) => type === `tool-${tool}`);
const ran = (tool) => engine.asked.filter(({ call }) => call === tool).length;
const seeds = () => engine.asked.filter(({ call }) => call === "set_style").map(({ args }) => args.seed);
/** How a call of `set_style`, by its seed, went out in the last conversation sent. */
function told(seed) {
  const { state, errorText } = route.sent.at(-1).flatMap(({ parts }) => parts).find(({ input }) => input?.seed === seed);
  return errorText ?? state;
}

/** The line of `open_session` with the kit gm alone. */
const OPENS = "Open your file, made for gm, to play through gm";

/** `text` typed in the composer, and Enter. */
async function say(agent, text) {
  agent().write(text);
  agent().enter();
  await settled();
}

/** Enter in an empty composer. */
const enter = (agent) => say(agent, "");

test("a call that needs no one runs once, and its reply goes back by itself", async () => {
  // An ID every object has a property of.
  const agent = await opened([calls("remap", { from_map: "gm", to_map: "gm" }, "constructor"), ...END]);
  await attach(agent, "a.mid");
  await say(agent, "move it");

  assert.equal(ran("remap"), 1);
  assert.equal(partsOf(agent, "remap")[0].state, "output-available");
  assert.equal(route.sent.length, 2);
});

test("one Enter applies every change of a reply, each once and in its order, the reads between them too", async () => {
  const agent = await opened([
    // An ID every object has a property of.
    calls("open_session", { from_map: "gm" }, "constructor"),
    calls("set_style", { seed: 1 }),
    calls("remap", { from_map: "gm", to_map: "gm" }),
    calls("set_style", { seed: 2 }),
    ...END,
  ]);
  await attach(agent, "a.mid");
  await say(agent, "open it");
  assert.deepEqual([agent().proposed.length, engine.asked.map(({ call }) => call)], [3, ["list_maps"]]);

  agent().enter();
  agent().enter();
  await settled();
  await enter(agent);

  assert.deepEqual(engine.asked.map(({ call }) => call), ["list_maps", "open_session", "set_style", "remap", "set_style"]);
  assert.deepEqual([seeds(), agent().proposed.length, route.sent.length], [[1, 2], 0, 2]);
});

test("a message of just yes applies as Enter does, and is not sent", async () => {
  for (const yes of ["y", "yes", "ok", "okay", "apply", "yes please", "go ahead", " Yes ", "OK.", "Go ahead! ", "Yes please."]) {
    const agent = await opened([calls("open_session", { from_map: "gm" }), ...END]);
    await attach(agent, "a.mid");
    await say(agent, "open it");
    agent().write(yes);
    await settled();
    assert.equal(agent().next, "apply", yes);
    agent().enter();
    await settled();

    assert.deepEqual([ran("open_session"), agent().page.draft], [1, ""], yes);
    assert.equal(route.sent.at(-1).filter(({ role }) => role === "user").length, 1, yes);
    root.unmount();
  }
});

test("any other message closes every change unrun and goes to the agent, and no Enter runs them after it", async () => {
  for (const no of ["no", "yes, but louder", "ok go", "apply the first", "?", "yes?", "yes!!", ".", "yes please, softer", "go ahead with the first"]) {
    const agent = await opened([calls("open_session", { from_map: "gm" }), ...styles(31, 32), ...END], says("What then?"));
    await attach(agent, "a.mid");
    await say(agent, "open it");
    const before = agent();
    agent().write(no);
    await settled();
    assert.equal(agent().next, "send", no);
    agent().enter();
    await settled();
    before.enter();
    await enter(agent);

    assert.deepEqual([ran("open_session"), seeds(), route.sent.length], [0, [], 2], no);
    assert.equal(route.sent.at(-1).at(-1).parts[0].text, no);
    assert.deepEqual([told(31), told(32)], Array(2).fill("not run: the user wrote the next message instead"));
    assert.deepEqual(
      partsOf(agent, "set_style").map(({ toolCallId }) => agent().page.settled[toolCallId]),
      [31, 32].map((seed) => ({ ran: false, lines: [`Play the whole song in another take, seed ${seed}`] })),
    );
    root.unmount();
  }
});

test("Enter does nothing while a reply comes or a call runs, and keeps what is typed", async () => {
  const agent = await opened([calls("open_session", { from_map: "gm" })]);
  await attach(agent, "a.mid");
  await say(agent, "open it");
  assert.equal(agent().replying, true);
  await enter(agent);
  await say(agent, "yes");
  assert.deepEqual([ran("open_session"), agent().page.draft, route.sent.length], [0, "yes", 1]);
  root.unmount();

  const busy = await opening([...styles(41), ...END]);
  await enter(busy);
  assert.deepEqual([seeds(), busy().page.busy], [[41], "reply"]);
  await enter(busy);
  await say(busy, "and louder");
  assert.deepEqual([seeds(), busy().page.draft, route.sent.length], [[41], "and louder", 2]);
  await letGo();
  assert.deepEqual([told(41), route.sent.length], ["output-available", 3]);
});

for (const [op, bars] of [
  [{ op: "merge", start: 4 }, "bars 1 to 8"],
  [{ op: "split", at: 2 }, "bars 1 to 2"],
]) {
  test(`a change on sections that a ${op.op} before it moves waits with its new line, and those after it too`, async () => {
    const louder = (id) => calls("set_section_controls", { section_ids: [id], controls: { energy: 0.9 } });
    const agent = await opening([calls("update_sections", { ops: [op] }), louder(0), calls("remap", { from_map: "gm", to_map: "gm" }), ...styles(61), ...END]);
    engine.held = false;
    const lines = () => agent().proposed.map(agent().linesOf);
    assert.deepEqual(lines().slice(1), [["Set A, bars 1 to 4: energy 0.90"], ["Play the whole song in another take, seed 61"]]);

    await enter(agent);
    // Nothing is sent, since the reply's calls aren't all answered.
    assert.deepEqual([ran("update_sections"), ran("set_section_controls"), ran("remap"), seeds(), route.sent.length], [1, 0, 0, [], 2]);
    assert.deepEqual(lines(), [[`Set A, ${bars}: energy 0.90`], ["Play the whole song in another take, seed 61"]]);
    assert.equal(agent().again, true);

    await enter(agent);
    assert.deepEqual([ran("set_section_controls"), ran("remap"), seeds(), agent().proposed.length], [1, 1, [61], 0]);
    assert.deepEqual([agent().again, route.sent.length, told(61)], [false, 3, "output-available"]);
  });
}

test("the second half of a double press applies no line that has only just come up, and an Enter after it does", async () => {
  const agent = await opened([
    calls("open_session", { from_map: "gm" }),
    calls("set_section_controls", { section_ids: [0], controls: { energy: 0.9 } }),
    ...END,
  ]);
  await attach(agent, "a.mid");
  const pressed = async () => {
    agent().enter();
    await drawn();
    return [ran("open_session"), ran("set_section_controls"), agent().proposed.length, agent().next];
  };
  // The first lines of a reply, under a press meant for the message before them.
  agent().write("open it");
  await pressed();
  assert.deepEqual(await pressed(), [0, 0, 2, null]);
  mock.timers.tick(499);
  assert.deepEqual(await pressed(), [0, 0, 2, null]);
  mock.timers.tick(1);
  await drawn();
  assert.equal(agent().next, "apply");

  // The line that waits again, since the song it is about is open.
  assert.deepEqual(await pressed(), [1, 0, 1, null]);
  assert.deepEqual([await pressed(), agent().again], [[1, 0, 1, null], true]);
  await settled();
  assert.deepEqual(await pressed(), [1, 1, 0, null]);
});

test("what is typed as lines come up is sent at once, and a yes to them waits as Enter does", async () => {
  const agent = await opened([calls("open_session", { from_map: "gm" }), ...END]);
  await attach(agent, "a.mid");
  agent().write("open it");
  agent().enter();
  await drawn();
  for (const [typed, next] of [["yes", null], ["no, softer", "send"]]) {
    agent().write(typed);
    await drawn();
    assert.equal(agent().next, next, typed);
  }
  agent().enter();
  await drawn();
  assert.deepEqual([ran("open_session"), route.sent.at(-1).at(-1).parts[0].text], [0, "no, softer"]);
});

test("a change waiting with its new line is closed by a message, with what ran before it told as run", async () => {
  const agent = await opening([
    calls("update_sections", { ops: [{ op: "merge", start: 4 }] }),
    calls("set_section_controls", { section_ids: [0], controls: { energy: 0.9 } }),
    ...END,
  ]);
  engine.held = false;
  await enter(agent);
  await say(agent, "no, the first four bars only");

  const [merged, louder] = route.sent.at(-1).flatMap(({ parts }) => parts).filter(({ type }) => /update_sections|controls/.test(type));
  assert.deepEqual([merged.state, louder.errorText], ["output-available", "not run: the user wrote the next message instead"]);
  assert.deepEqual(agent().settledAs(louder), { ran: false, lines: ["Set A, bars 1 to 8: energy 0.90"] });
  await enter(agent);
  assert.equal(ran("set_section_controls"), 0);
});

test("a change whose line the ones before it leave as it was runs on the same Enter", async () => {
  const agent = await opening([
    calls("update_sections", { ops: [{ op: "rename", start: 0, name: "verse" }] }),
    calls("set_section_controls", { section_ids: [0], controls: { energy: 0.9 } }),
    ...END,
  ]);
  engine.held = false;
  await enter(agent);

  assert.deepEqual([ran("update_sections"), ran("set_section_controls"), agent().proposed.length, agent().again], [1, 1, 0, false]);
});

test("a song opened again in the reply that opens it says that it starts over, and one Enter applies it all", async () => {
  const over = "It starts the song over: every answer and change so far is dropped";
  const open = (to_map) => calls("open_session", { from_map: "gm", to_map });
  const agent = await opened([open("gm"), ...styles(71), open("other"), ...END]);
  await attach(agent, "a.mid");
  await say(agent, "open it");
  assert.deepEqual(agent().proposed.map((call) => agent().linesOf(call).includes(over)), [false, false, true]);

  await enter(agent);
  assert.deepEqual([ran("open_session"), seeds(), agent().proposed.length], [2, [71], 0]);
  assert.deepEqual(partsOf(agent, "open_session").map((call) => agent().linesOf(call).includes(over)), [false, true]);
});

test("a song opened in a reply's next step, its first try having only asked for a tempo, starts nothing over", async () => {
  const agent = await opened(
    [calls("open_session", { from_map: "gm", track: 1 }), ...END],
    [calls("open_session", { from_map: "gm", track: 1, bpm: 98 }), ...END],
  );
  await attach(agent, "a.mid");
  await say(agent, "open it");
  await enter(agent);

  assert.deepEqual(agent().proposed.map((call) => agent().linesOf(call).length), [1]);
});

test("a yes typed before the changes were shown is sent as a message, until the user edits it", async () => {
  for (const [edit, next] of [[null, "send"], ["ok.", "apply"], ["", "apply"]]) {
    const agent = await opened([]);
    let end;
    route.replies = [new Promise((resolve) => (end = resolve))];
    await attach(agent, "a.mid");
    await say(agent, "open it");
    agent().write("ok");
    await settled();
    assert.deepEqual([agent().replying, agent().next], [true, null]);
    end([calls("open_session", { from_map: "gm" }), ...END]);
    await settled();
    assert.deepEqual([agent().proposed.length, agent().next], [1, "send"]);

    if (edit !== null) {
      agent().write(edit);
      await settled();
    }
    assert.equal(agent().next, next);
    agent().enter();
    await settled();
    assert.equal(ran("open_session"), next === "apply" ? 1 : 0);
    if (next === "send") {
      assert.equal(route.sent.at(-1).at(-1).parts[0].text, "ok");
    }
    root.unmount();
  }
});

test("a yes typed as a change waited its turn isn't one to the new line it then has", async () => {
  const agent = await opening([
    calls("update_sections", { ops: [{ op: "merge", start: 4 }] }),
    calls("set_section_controls", { section_ids: [0], controls: { energy: 0.9 } }),
    ...END,
  ]);
  await enter(agent);
  agent().write("yes");
  await letGo();

  assert.deepEqual([agent().again, agent().page.draft, agent().next], [true, "yes", "send"]);
  await enter(agent);
  assert.equal(ran("set_section_controls"), 1);
});

test("with nothing to apply or send Enter does nothing, and a yes to no change is a message", async () => {
  const agent = await opened(says("Hello."));
  assert.equal(agent().next, null);
  agent().write(" ");
  await settled();
  assert.equal(agent().next, null);
  agent().write("yes");
  await settled();
  assert.equal(agent().next, "send");
  await attach(agent, "a.mid");
  agent().write("");
  await settled();
  assert.equal(agent().next, "send");
});

test("a change the engine refuses is told with its reason, and stops none after it", async () => {
  const agent = await opening([...styles(-1, 51), ...END]);
  engine.held = false;
  await enter(agent);

  assert.deepEqual([seeds(), told(-1), told(51)], [[-1, 51], "seed -1 is below 0", "output-available"]);
});

test("attaching another file closes the calls waiting, and none then runs", async () => {
  const agent = await opened([calls("open_session", { from_map: "gm" }), ...END]);
  await attach(agent, "a.mid");
  await say(agent, "open it");
  const [change] = partsOf(agent, "open_session");
  const before = agent();

  await attach(agent, "b.mid");
  before.enter();
  await settled();

  assert.equal(ran("open_session"), 0);
  assert.match(partsOf(agent, "open_session")[0].errorText, /not run: the user attached another file/);
  assert.deepEqual([agent().page.settled[change.toolCallId], agent().proposed.length], [{ ran: false, lines: [OPENS] }, 0]);
  assert.deepEqual([route.sent.length, agent().page.problem], [1, ""]);
});

test("the first file leaves the changes waiting, since they are about no other, and they run on it", async () => {
  const agent = await opened([calls("open_session", { from_map: "gm" }), ...END]);
  await say(agent, "open it");
  await attach(agent, "a.mid");
  await settled();
  assert.deepEqual([partsOf(agent, "open_session")[0].state, agent().proposed.length], ["input-available", 1]);

  await enter(agent);
  assert.deepEqual([partsOf(agent, "open_session")[0].state, agent().page.attached], ["output-available", false]);
});

for (const [what, act] of [
  ["deleting the file", (agent) => agent().deleteFile()],
  ["attaching another", (agent) => attach(agent, "b.mid")],
]) {
  for (const count of [1, 2]) {
    test(`${what} while ${count} of a reply's changes run sends nothing until the user writes`, async () => {
      const changes = Array.from({ length: count }, () => calls("open_session", { from_map: "gm" }));
      const agent = await opened([...changes, ...END]);
      await attach(agent, "a.mid");
      await say(agent, "open it");
      engine.held = true;
      await enter(agent);

      await act(agent);
      engine.held = false;
      release();
      await settled();

      // The second waited its turn, and the file it was for has gone.
      assert.equal(ran("open_session"), 1);
      assert.deepEqual([route.sent.length, agent().error, agent().page.song.session], [1, undefined, null]);
      assert.equal(agent().page.problem, "");
      // The one on the engine has its real reply, told with the next message, unless it is deleted.
      const [first, second] = partsOf(agent, "open_session");
      assert.equal(first?.state, what === "deleting the file" ? undefined : "output-available");
      assert.equal(second?.errorText, first && second && "not run: the user attached another file");
      await say(agent, "hello");
      assert.equal(route.sent.length, 2);
      assert.equal(route.sent[1].at(-1).parts.at(-1).text, "hello");
    });
  }
}

test("two replies that give their calls the same ID have both run, each with its own output", async () => {
  const reply = (to_map) => [calls("remap", { from_map: "gm", to_map }, "call_0"), ...END];
  const agent = await opened(reply("gm"), says("Done."), reply("other"));
  await attach(agent, "a.mid");
  await say(agent, "move it");
  await say(agent, "now to the other");

  assert.deepEqual(partsOf(agent, "remap").map(({ output }) => output?.summary.to_kit), ["gm", "other"]);
  assert.equal(ran("remap"), 2);
});

test("a new conversation runs a call whose ID the one before it had", async () => {
  const reply = [calls("remap", { from_map: "gm", to_map: "gm" }, "call_0"), ...END];
  const agent = await opened(reply, says("Done."), reply);
  await attach(agent, "a.mid");
  await say(agent, "move it");
  await agent().deleteFile();
  await attach(agent, "a.mid");
  await say(agent, "move it");

  assert.equal(ran("remap"), 2);
  assert.equal(partsOf(agent, "remap")[0].state, "output-available");
});

for (const [what, act, why] of [
  ["Stop", (agent) => agent().stop(), /not run: the user stopped the reply/],
  ["attaching another file", (agent) => attach(agent, "b.mid"), /not run: the user attached another file/],
]) {
  test(`${what} ends a reply still coming, and its calls never run`, async () => {
    const agent = await opened([calls("remap", { from_map: "gm", to_map: "gm" }), calls("open_session", { from_map: "gm" })]);
    await attach(agent, "a.mid");
    await say(agent, "open it");
    assert.equal(agent().replying, true);

    await act(agent);
    await settled();

    assert.deepEqual([agent().replying, agent().error, route.sent.length, agent().page.problem], [false, undefined, 1, ""]);
    assert.deepEqual([ran("remap"), ran("open_session")], [0, 0]);
    for (const tool of ["remap", "open_session"]) {
      assert.match(partsOf(agent, tool)[0].errorText, why);
    }
  });
}

test("a proposed change closed by Try again keeps its words", async () => {
  const agent = await opened([calls("open_session", { from_map: "gm" }), { type: "error", errorText: "The assistant couldn't answer." }]);
  await attach(agent, "a.mid");
  await say(agent, "open it");
  const [change] = partsOf(agent, "open_session");
  assert.equal(agent().error.message, "The assistant couldn't answer.");

  agent().retry();
  await settled();

  assert.deepEqual([route.sent.length, agent().error], [2, undefined]);
  assert.match(partsOf(agent, "open_session")[0].errorText, /not run: the reply broke off/);
  assert.deepEqual(agent().page.settled[change.toolCallId], { ran: false, lines: [OPENS] });
});

/** A song open, and `reply` come. */
async function opening(reply, open = { from_map: "gm" }) {
  const agent = await opened([calls("open_session", open), ...END], reply);
  await attach(agent, "a.mid");
  await say(agent, "open it");
  await enter(agent);
  engine.held = true;
  return agent;
}

async function letGo() {
  engine.held = false;
  release();
  await settled();
}

for (const [what, act, why] of [
  ["Try again", (agent) => agent().retry(), "not run: the reply broke off"],
  ["a message", (agent) => agent().send("go on"), "not run: the user wrote the next message instead"],
]) {
  test(`${what} while a change runs and another waits its turn tells the one's real reply, and the other never runs`, async () => {
    const broken = { type: "error", errorText: "The assistant couldn't answer." };
    const agent = await opening([...styles(11, 12), ...(what === "Try again" ? [broken] : END)]);
    await enter(agent);
    act(agent);
    await settled();
    assert.equal(route.sent.length, 2);
    await letGo();

    assert.deepEqual(seeds(), [11]);
    assert.deepEqual([route.sent.length, told(11), told(12)], [3, "output-available", why]);
    assert.equal(partsOf(agent, "set_style")[0].state, "output-available");
    assert.notEqual(partsOf(agent, "set_style")[1].state, "output-available");
    assert.deepEqual([agent().error, agent().page.problem], [undefined, ""]);
  });
}

test("a change applied while a form's answers run is closed by the form's message, and never runs", async () => {
  const agent = await opening([...styles(21), ...END], { from_map: "gm", track: 1 });
  agent().changeForm("bpm", "98");
  agent().sendForms({ preventDefault() {} });
  await drawn();
  assert.equal(agent().page.busy, "answers");
  await enter(agent);
  await letGo();

  assert.deepEqual([ran("open_session"), seeds()], [2, []]);
  assert.match(route.sent.at(-1).at(-1).parts[0].text, /^From the form: /);
  assert.deepEqual([route.sent.length, told(21)], [3, "not run: the user wrote the next message instead"]);
  assert.notEqual(partsOf(agent, "set_style")[0].state, "output-available");
  assert.equal(agent().page.problem, "");
});

for (const [what, act, end] of [
  ["Try again", (agent) => agent().retry(), [{ type: "error", errorText: "The assistant couldn't answer." }]],
  ["Stop", (agent) => agent().stop(), []],
  ["attaching another file", (agent) => attach(agent, "b.mid"), END],
]) {
  test(`${what} leaves a call that a message closed as it was, with its first reason`, async () => {
    const agent = await opening([...styles(21), ...END]);
    route.replies.push([...styles(22), ...end]);
    await say(agent, "go on");
    const [before, shown] = [route.sent.at(-1), partsOf(agent, "set_style")[0]];
    assert.equal(told(21), "not run: the user wrote the next message instead");

    await act(agent);
    await letGo();
    if (what !== "Try again") {
      await say(agent, "hello");
    }

    assert.equal(route.sent.length, 4);
    assert.deepEqual(route.sent.at(-1).slice(0, before.length), before);
    assert.notEqual(told(22), told(21));
    assert.deepEqual(partsOf(agent, "set_style")[0], shown);
  });
}

test("a file that can't be read says so, and leaves the one before it, its song and its changes as they were", async () => {
  const agent = await opening([...styles(81), ...END]);
  engine.held = false;
  const picker = { files: [{ name: "gone.mid", arrayBuffer: () => Promise.reject(new DOMException("", "NotReadableError")) }], value: "gone.mid" };
  await agent().attach(picker);
  await settled();

  assert.equal(agent().page.problem, "gone.mid couldn't be read. It may have been moved or deleted, so choose it again.");
  assert.deepEqual([picker.value, agent().page.file.name, agent().proposed.length], ["", "a.mid", 1]);
  await enter(agent);
  assert.deepEqual(seeds(), [81]);
  await attach(agent, "b.mid");
  await settled();
  assert.equal(agent().page.problem, "");
});

test("each error of the chat is scrolled to, the same one again too", async () => {
  const broken = [{ type: "error", errorText: "The assistant couldn't answer." }];
  const agent = await opened(broken, broken);
  const all = () => scrolled.splice(0).map(([selector, behavior]) => `${selector} ${behavior}`);
  await attach(agent, "a.gp");
  await attach(agent, "a.gp");
  assert.deepEqual(all(), Array(2).fill("#chat-problem smooth"));

  await say(agent, "hello");
  agent().retry();
  await settled();
  assert.deepEqual([all(), route.sent.length], [Array(2).fill("#chat-problem smooth"), 2]);
});

test("what is wrong with a form's answers is scrolled to in the form", async () => {
  const agent = await opened([calls("open_session", { from_map: "gm", track: 1 }), ...END]);
  await attach(agent, "a.mid");
  await say(agent, "open it");
  await enter(agent);
  const open = ANSWERS.open_session;
  ANSWERS.open_session = () => ({ error: "too fast" });
  try {
    agent().sendForms({ preventDefault() {} });
    await settled();
  } finally {
    ANSWERS.open_session = open;
  }
  assert.deepEqual([agent().page.wrong, agent().page.busy, scrolled], ["too fast", "", [["#chat-wrong", "smooth"]]]);
});

test("deleting the file clears what was typed and not sent, which may hold its name", async () => {
  const agent = await opened();
  await attach(agent, "a.mid");
  agent().write("make a.mid looser");
  await settled();
  assert.equal(agent().page.draft, "make a.mid looser");

  agent().deleteFile();
  await settled();

  assert.equal(agent().page.draft, "");
});

test("a download gives the file its line offered, and none once a call has changed it", async () => {
  const offer = (kind) => [calls("offer_download", { kind }), ...END];
  const agent = await opened(
    [calls("remap", { from_map: "gm", to_map: "gm" }), ...END],
    offer("remapped"),
    says("Here it is."),
    [calls("remap", { from_map: "gm", to_map: "gm", substitutions: { "crash.1.hit": "drop" } }), ...END],
    says("Done."),
    [calls("open_session", { from_map: "gm" }), ...END],
    offer("humanized"),
    says("Here it is."),
    [calls("set_style", { seed: 2 }), ...END],
  );
  const save = async (kind) => {
    agent().download(kind);
    await settled();
    return saved.length;
  };
  await attach(agent, "a.mid");
  await say(agent, "move it");
  engine.held = true;
  assert.deepEqual([await save("remapped"), agent().page.busy], [0, "download"]);
  await letGo();
  assert.deepEqual([saved.length, agent().page.busy], [1, ""]);
  await say(agent, "drop the crash");
  assert.equal(await save("remapped"), 1);

  await say(agent, "open it");
  await enter(agent);
  assert.equal(await save("humanized"), 2);
  await say(agent, "another take");
  await enter(agent);
  assert.equal(await save("humanized"), 2);
});

test("the same message again, after one that had no reply, sends that one again and adds none", async () => {
  const agent = await opened([{ type: "error", errorText: "The assistant couldn't answer." }]);
  await say(agent, "hello");
  assert.equal(agent().messages.filter(({ role }) => role === "user").length, 1);
  await say(agent, "hello");

  assert.equal(route.sent.length, 2);
  assert.deepEqual(route.sent[1].filter(({ role }) => role === "user").map(textOf), ["hello"]);
  // An answer given twice, to two questions, is a message each time.
  await say(agent, "hello");
  assert.equal(route.sent[2].filter(({ role }) => role === "user").length, 2);
});

test("a conversation that has had its messages sends no more, keeps what is typed, and still applies what is proposed", async () => {
  const agent = await opened(...Array.from({ length: MOST_MESSAGES - 1 }, () => says("And?")), [calls("open_session", { from_map: "gm" }), ...END]);
  await attach(agent, "a.mid");
  for (let at = 0; at < MOST_MESSAGES; at++) {
    await say(agent, `message ${at}`);
  }
  await say(agent, "one more");
  assert.deepEqual([route.sent.length, agent().page.problem, agent().page.draft], [MOST_MESSAGES, FULL, "one more"]);
  assert.equal(agent().proposed.length, 1);

  await enter(agent);
  assert.deepEqual([ran("open_session"), route.sent.length], [1, MOST_MESSAGES + 1]);
});

test("a message that differs from the last, which had no reply, only by a file's name sends that one again", async () => {
  const agent = await opened(says("Which?"), [{ type: "error", errorText: "The assistant couldn't answer." }]);
  await attach(agent, "a.mid");
  await attach(agent, "b.mid");
  await say(agent, "hello");
  await say(agent, "use a.mid");
  await say(agent, "use b.mid");

  assert.deepEqual(route.sent.at(-1).filter(({ role }) => role === "user").slice(1).map(textOf), ["use your file"]);
});
