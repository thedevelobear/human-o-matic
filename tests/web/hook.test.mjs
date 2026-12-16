// The chat's flow, `site/components/chat/useAgent.ts`, run as the page runs it, by the app's own
// React and AI SDK, with a stand-in for the engine's worker and one for the route. A change runs only
// once the user applies it, a call runs once, on the file it was made for, and nothing is sent by
// itself once that file is gone. No page is drawn, so React needs of the DOM only what is here.

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { afterEach, test } from "node:test";
import { setImmediate as turn } from "node:timers/promises";

// Loaded before there is a document, since React looks one over as it loads.
const app = createRequire(new URL("../../site/package.json", import.meta.url));
const { createElement } = app("react");
const { createRoot } = app("react-dom/client");

/** The names of the files the page has saved. */
const saved = [];
globalThis.window = globalThis;
globalThis.HTMLIFrameElement = class {};
globalThis.document = {
  nodeType: 9,
  addEventListener() {},
  body: { append() {} },
  createElement: () => ({
    click() {
      saved.push(this.download);
    },
    remove() {},
  }),
};

const { useAgent } = await import("../../site/components/chat/useAgent.ts");
const { ownIds } = await import("../../site/lib/chat.ts");

/** The worker's stand-in: it keeps each call, and answers it with ANSWERS, while `held` only once
 * `release` is called. */
const engine = { asked: [], held: false, waiting: [] };
const release = () => engine.waiting.splice(0).forEach((answer) => answer());
const TEMPO = { kind: "tempo", message: "How fast?", options: [], details: {} };
const ANSWERS = {
  list_maps: () => ({ libraries: [] }),
  reset: () => ({}),
  // At the track 1 it asks for a tempo first.
  open_session: ({ track, bpm }) =>
    track === 1 && !bpm
      ? { decisions: [TEMPO] }
      : { session_id: "0123456789ab", to_kit: "gm/default", sections: [], decisions: [] },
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
 * stays open when it has no end. */
const route = { sent: [], replies: [] };
globalThis.fetch = async (_, { body }) => {
  const { messages } = JSON.parse(body);
  route.sent.push(messages);
  const parts = [{ type: "start" }, { type: "start-step" }, ...(route.replies.shift() ?? says("Done."))];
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
  let agent;
  root = createRoot({ nodeType: 1, tagName: "DIV", ownerDocument: document, addEventListener() {} });
  root.render(createElement(() => ((agent = useAgent()), null)));
  await settled();
  return () => agent;
}

/** Every reply and drawing under way done with: by turns of the event loop and not by the clock,
 * since nothing here waits on anything else. */
async function settled() {
  for (let left = 200; left; left--) {
    await turn();
  }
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
  for (const yes of ["y", "yes", "ok", "okay", "apply", " Yes "]) {
    const agent = await opened([calls("open_session", { from_map: "gm" }), ...END]);
    await attach(agent, "a.mid");
    await say(agent, "open it");
    await say(agent, yes);

    assert.deepEqual([ran("open_session"), agent().page.draft], [1, ""], yes);
    assert.equal(route.sent.at(-1).filter(({ role }) => role === "user").length, 1, yes);
    root.unmount();
  }
});

test("any other message closes every change unrun and goes to the agent, and no Enter runs them after it", async () => {
  for (const no of ["no", "yes, but louder", "ok go", "apply the first", "?"]) {
    const agent = await opened([calls("open_session", { from_map: "gm" }), ...styles(31, 32), ...END], says("What then?"));
    await attach(agent, "a.mid");
    await say(agent, "open it");
    const before = agent();
    await say(agent, no);
    before.enter();
    await enter(agent);

    assert.deepEqual([ran("open_session"), seeds(), route.sent.length], [0, [], 2], no);
    assert.equal(route.sent.at(-1).at(-1).parts[0].text, no);
    assert.deepEqual([told(31), told(32)], Array(2).fill("not run: the user wrote the next message instead"));
    assert.deepEqual(partsOf(agent, "set_style").map((call) => [agent().settledAs(call).ran, agent().linesOf(call).length]), [[false, 1], [false, 1]]);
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
  assert.deepEqual([seeds(), busy().page.busy], [[41], true]);
  await enter(busy);
  await say(busy, "and louder");
  assert.deepEqual([seeds(), busy().page.draft, route.sent.length], [[41], "and louder", 2]);
  await letGo();
  assert.deepEqual([told(41), route.sent.length], ["output-available", 3]);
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
  assert.deepEqual([agent().linesOf(change).length, agent().proposed.length], [1, 0]);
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
  assert.equal(agent().linesOf(change).length, 1);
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

test("a download gives the file its line offered, and none once a call has changed it", async ({ mock }) => {
  // The one that lets a download's Blob go, 10 s on, which the test would wait for.
  mock.timers.enable({ apis: ["setTimeout"] });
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
  assert.equal(await save("remapped"), 1);
  await say(agent, "drop the crash");
  assert.equal(await save("remapped"), 1);

  await say(agent, "open it");
  await enter(agent);
  assert.equal(await save("humanized"), 2);
  await say(agent, "another take");
  await enter(agent);
  assert.equal(await save("humanized"), 2);
});
