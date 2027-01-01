// The chat's page for one case, in a thread of its own: the page's own hook, `useAgent.ts`, by the
// app's React, on the real engine under Pyodide and the real route at `origin`, with a simulated user
// at its composer. It posts the run: what the user did and what came of it. No page is drawn, so
// React needs of the DOM only what is here.

import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { setTimeout as wait } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { parentPort, workerData } from "node:worker_threads";

import { lastAssistantMessageIsCompleteWithToolCalls } from "ai";

import { fourGroups } from "../../tests/web/song.mjs";
import { callsOf, callsSince, needsApproval, toolOf, waiting } from "../lib/chat.ts";
import { CASES } from "./cases.mjs";

const { name, origin } = workerData;
const { says, song, file = "song.mid", until, instead } = CASES.find((each) => each.name === name);
/** What the user says while the case still waits for the call it is about. */
const GO_ON = "Your call for anything you still need from me. Go on.";
const MOST_GO_ONS = 3;
const MOST_ACTS = 14;
/** How long one reply may take, its calls too. */
const MOST_MS = 5 * 60_000;
/** The route's lines that trying again may change, such as the gateway's limit by the minute. */
const PASSING = /try again/i;
const MOST_RETRIES = 4;
const RETRY_MS = 30_000;

// Loaded before there is a document, since React looks one over as it loads.
const { createElement } = await import("react");
const { createRoot } = await import("react-dom/client");
let saved;
globalThis.window = globalThis;
globalThis.matchMedia = () => ({ matches: true });
globalThis.HTMLIFrameElement = class {};
globalThis.document = {
  nodeType: 9,
  addEventListener() {},
  body: { append() {} },
  querySelector: () => null,
  createElement: () => ({ click() {}, remove() {} }),
};
URL.createObjectURL = (blob) => ((saved = blob), "blob:");

const base = new URL("../public/engine/", import.meta.url);
const { startEngine } = await import(new URL("engine.js", base).href);
const { call } = await startEngine({
  base,
  read: async (url) => new Uint8Array(await readFile(fileURLToPath(url))),
  place: (url) => fileURLToPath(url),
});
/** Every call of the engine's, for a test to make again. */
const engine = [];
globalThis.Worker = class {
  postMessage({ id, request, file: bytes }) {
    engine.push(request);
    const data = { id };
    try {
      data.out = call(request, bytes);
    } catch {
      data.error = "the engine failed; start over";
    }
    setImmediate(() => this.onmessage({ data }));
  }
  terminate() {}
};

const network = globalThis.fetch;
globalThis.fetch = (url, init) =>
  url === "/api/chat/" ? network(origin + url, { ...init, headers: { ...init.headers, origin } }) : network(url, init);

const { useAgent } = await import("../components/chat/useAgent.ts");
let agent;
const root = { nodeType: 1, tagName: "DIV", ownerDocument: document, addEventListener() {} };
createRoot(root).render(createElement(() => ((agent = useAgent()), null)));

/** Whether the page waits for the user: no reply comes, no call runs, and what is proposed can be applied. */
function idle() {
  if (!agent || agent.replying || agent.page.busy) {
    return false;
  }
  if (agent.error || agent.page.problem) {
    return true;
  }
  return agent.proposed.length
    ? agent.next === "apply"
    : !waiting(agent.messages).length && !lastAssistantMessageIsCompleteWithToolCalls(agent);
}

async function settled() {
  // Idle at each of several looks, since a reply that ended may lead to a call a moment later.
  for (let looks = 0, left = MOST_MS / 50; looks < 4; left -= 1) {
    if (!left) {
      throw new Error("no reply came to its end in five minutes");
    }
    await wait(50);
    looks = idle() ? looks + 1 : 0;
  }
}

/** What the user did, each with the parts of the conversation that came of it. */
const turns = [];
let read = 0;
let mostCalls = 0;
let retries = 0;

/** One act of the user's, `said` null for an Enter that applies what is proposed. */
async function act(said) {
  if (said !== null) {
    agent.write(said);
    // Until the page has drawn it, Enter would apply.
    await wait(50);
  }
  agent.enter();
  await settled();
  while (agent.error && PASSING.test(agent.error.message) && retries < MOST_RETRIES) {
    retries += 1;
    await wait(RETRY_MS);
    agent.retry();
    await settled();
  }
  const problem = agent.error?.message ?? agent.page.problem;
  if (problem) {
    throw new Error(problem);
  }
  const parts = agent.messages.filter(({ role }) => role === "assistant").flatMap((message) => message.parts);
  const text = parts.slice(read).filter(({ type }) => type === "text").map((part) => part.text).join("\n");
  const made = callsOf({ parts: parts.slice(read) }).map(({ toolCallId }) => toolCallId);
  turns.push({ said, text, made });
  read = parts.length;
  mostCalls = Math.max(mostCalls, callsSince(agent.messages));
}

/** The calls with these IDs as they now are, since one is answered in a later turn than it is made in. */
const callsAs = (ids) =>
  agent.messages
    .flatMap(callsOf)
    .filter(({ toolCallId }) => ids.includes(toolCallId))
    .map((each) => ({
      tool: toolOf(each),
      input: each.input,
      change: needsApproval(toolOf(each), each.input),
      ran: each.state === "output-available",
      output: each.output,
      error: each.errorText,
    }));

async function talk() {
  await wait(50);
  const bytes = fourGroups(1, song);
  await agent.attach({ files: [new File([bytes], file)], value: file });
  const left = [...says];
  let goOns = 0;
  let answered = false;
  while (turns.length < MOST_ACTS) {
    const proposed = agent.proposed.map(toolOf);
    const done = !until || agent.messages.flatMap(callsOf).some((each) => toolOf(each) === until && each.state === "output-available");
    if (instead && !answered && proposed.includes(instead.of)) {
      answered = true;
      await act(instead.says);
    } else if (proposed.length) {
      await act(null);
    } else if (left.length) {
      await act(left.shift());
    } else if (!done && goOns < MOST_GO_ONS) {
      goOns += 1;
      await act(GO_ON);
    } else {
      break;
    }
  }
  const { offered } = agent.page.song;
  if (offered) {
    agent.download(offered);
    await settled();
  }
}

let error;
try {
  await talk();
} catch (thrown) {
  error = thrown.message;
}
parentPort.postMessage({
  error,
  retries,
  mostCalls,
  turns: turns.map(({ made, ...turn }) => ({ ...turn, calls: callsAs(made) })),
  engine,
  sha256: saved && createHash("sha256").update(new Uint8Array(await saved.arrayBuffer())).digest("hex"),
});
