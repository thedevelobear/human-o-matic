// The chat's route in the built app, with a stand-in for the provider (`gateway.mjs`), so with no key
// and no network: what it gives the model, what it streams back, its limit, its refusals in plain
// words, and that neither the key nor anything of the conversation reaches a reply's refusal or the
// server's console (the M9 plan's section 12, ADRs 0157, 0169 and 0173).

import assert from "node:assert/strict";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";

import { MOST_CALLS } from "../../site/lib/chat.ts";
import { app, startApp } from "./start.mjs";

const KEY = "key-of-the-test";
const SECRET = "a-word-of-the-user-s";
const stub = `--import ${new URL("gateway.mjs", import.meta.url).href}`;

let folder;
let server;
let noModel;
let noKey;

before(async () => {
  folder = await mkdtemp(join(tmpdir(), "chat-"));
  const env = { NODE_OPTIONS: stub, GATEWAY_LOG: join(folder, "requests"), AI_GATEWAY_API_KEY: KEY };
  // Set to nothing, not left out, so that the owner's own site/.env.local sets neither.
  [server, noModel, noKey] = await Promise.all([
    startApp({ ...env, CHAT_MODEL: "maker/model" }),
    startApp({ ...env, CHAT_MODEL: "" }),
    startApp({ ...env, CHAT_MODEL: "maker/model", AI_GATEWAY_API_KEY: "" }),
  ]);
});

after(async () => {
  [server, noModel, noKey].forEach(({ stop }) => stop());
  await rm(folder, { recursive: true });
});

const says = (text, role = "user") => ({ id: crypto.randomUUID(), role, parts: [{ type: "text", text }] });

async function post(body, { to = server, headers = { origin: to.origin } } = {}) {
  const response = await fetch(`${to.origin}/api/chat/`, {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
  const text = await response.text();
  const events = [...text.matchAll(/^data: (\{.*\})$/gm)].map(([, event]) => JSON.parse(event));
  return { response, text, events, said: events.map(({ delta }) => delta ?? "").join("") };
}

/** The requests the stand-in has had, the last one last. */
async function requests() {
  return (await readFile(join(folder, "requests"), "utf8")).trim().split("\n").map((line) => JSON.parse(line));
}

test("the model CHAT_MODEL names is given the build's instructions and tools, and its reply streams back", async () => {
  const { response, said } = await post({ messages: [says("hello")] });
  const { headers, body } = (await requests()).at(-1);
  const agent = JSON.parse(await readFile(new URL("app/api/chat/agent.json", app), "utf8"));
  const tools = Object.fromEntries(body.tools.map((tool) => [tool.name, tool]));

  assert.equal(response.status, 200);
  assert.equal(said, "Hello.");
  assert.equal(response.headers.get("cache-control"), "no-store");
  assert.match(response.headers.get("content-type"), /^text\/event-stream/);
  assert.equal(response.headers.get("set-cookie"), null);
  assert.equal(headers["ai-language-model-id"], "maker/model");
  assert.equal(headers.authorization, `Bearer ${KEY}`);
  assert.equal(body.prompt[0].content, agent.instructions);
  for (const { name, description, schema } of agent.tools) {
    assert.deepEqual([tools[name].description, tools[name].inputSchema], [description, schema], name);
  }
  assert.deepEqual(
    Object.keys(tools).toSorted(),
    [...agent.tools.map(({ name }) => name), "find_kits", "kit_articulations", "offer_download"].toSorted(),
  );
});

test("a call goes to the page unrun, and one that doesn't fit its tool goes back to the model", async () => {
  const before = (await requests()).length;
  const open = await post({ messages: [says("open")] });
  const between = (await requests()).length;
  const wrong = await post({ messages: [says("wrong")] });
  const types = ({ events }) => events.map(({ type }) => type).filter((type) => type.startsWith("tool-"));

  assert.deepEqual(open.events.find(({ type }) => type === "tool-input-available").input, { from_map: "gm" });
  assert.deepEqual(types(open).filter((type) => type.startsWith("tool-output")), []);
  assert.equal(between - before, 1);
  assert.equal((await requests()).length - between, 2);
  assert.match(wrong.events.find(({ type }) => type === "tool-input-error").errorText, /set_style/);
  assert.equal(wrong.said, "Sorry.");
});

test("each call reaches the page with an ID of its own, though the provider gives them all one", async () => {
  const before = { id: "a", role: "assistant", parts: [{ type: "tool-get_sections", toolCallId: "call_0", state: "output-available", input: {}, output: {} }] };
  const { events } = await post({ messages: [says("hello"), before, says("same")] });
  const calls = events.filter(({ type }) => type === "tool-input-available");

  assert.deepEqual(calls.map(({ input }) => input.map), ["gm", "ezdrummer-3"]);
  assert.equal(new Set(["call_0", ...calls.map(({ toolCallId }) => toolCallId)]).size, 3);
});

test("past the calls an act of the user's may lead to, the route says so and asks no model", async () => {
  const call = { type: "tool-get_sections", state: "output-available", input: {}, output: { sections: [] } };
  const after = (count) => ({
    id: "a",
    role: "assistant",
    parts: Array.from({ length: count }, (_, at) => ({ ...call, toolCallId: String(at) })),
  });
  const within = await post({ messages: [says("hello"), after(MOST_CALLS)] });
  const before = (await requests()).length;
  const past = await post({ messages: [says("hello"), after(MOST_CALLS + 1)] });
  const last = (await requests()).length;
  const { parts } = after(MOST_CALLS + 1);
  const applied = { ...parts.pop(), type: "tool-set_style" };
  const again = await post({ messages: [says("hello"), { id: "a", role: "assistant", parts: [...parts, applied] }] });

  assert.equal(within.said, "Hello.");
  // A change the user applied is their own act, as a message is.
  assert.equal(again.said, "Hello.");
  assert.equal(past.said, "That took too many steps; say what to do next.");
  // A step of its own, or the page would take the calls before it as answered and send them again.
  assert.deepEqual(
    past.events.map(({ type }) => type).filter((type) => /step|text-start/.test(type)),
    ["start-step", "text-start", "finish-step"],
  );
  assert.equal(last, before);
});

test("each refusal is in plain words, and the key and the conversation are in none, nor on the console", async () => {
  const refusals = [
    [401, /key is missing or isn't accepted/],
    [403, /needs a payment method, or may not use the model/],
    [404, /no model of the name/],
    [429, /Wait a minute and try again/],
    [500, /couldn't answer\. Try again/],
  ];
  for (const [status, words] of refusals) {
    const { events, text } = await post({ messages: [says(`refuse ${status} ${SECRET}`)] });
    const { errorText } = events.find(({ type }) => type === "error");

    assert.match(errorText, words);
    assert.doesNotMatch(text, new RegExp(`${KEY}|${SECRET}|provider's words`));
  }
  const missing = await post({ messages: [says("hello")] }, { to: noModel });
  const before = (await requests()).length;
  const locked = await post({ messages: [says("hello")] }, { to: noKey });
  const unread = [
    await post("{"),
    await post({ messages: [{ id: "a", role: "user", parts: [{ type: "nothing" }] }] }),
    await post({}),
  ];

  assert.deepEqual([missing.response.status, missing.text], [503, "The assistant isn't set up: the server names no model for it."]);
  assert.match(locked.events.find(({ type }) => type === "error").errorText, /key is missing or isn't accepted/);
  assert.equal((await requests()).length, before);
  for (const { response, text } of unread) {
    assert.equal(response.status, 400);
    assert.match(text, /^The assistant couldn't read the conversation\./);
  }
  assert.match(server.said(), /chat: \w+ 429/);
  assert.doesNotMatch(server.said() + noModel.said() + noKey.said(), new RegExp(`${KEY}|${SECRET}|provider's words`));
});

test("the log has the gateway's type of a 403, which the SDK's error hasn't, and no type that isn't a plain identifier", async () => {
  for (const type of ["model_not_allowed", KEY, `the_${SECRET}`, "Words_of_a_Provider"]) {
    await post({ messages: [says(`refuse 403 ${SECRET} ${type}`)] });
  }
  await post({ messages: [says(`refuse 403 ${SECRET}`)] });
  const logged = server.said().match(/^chat: .* 403.*$/gm);

  assert.ok(logged.includes("chat: GatewayInternalServerError 403 customer_verification_required"));
  assert.ok(logged.includes("chat: GatewayInternalServerError 403 model_not_allowed"));
  assert.equal(logged.filter((line) => line === "chat: GatewayInternalServerError 403").length, 3);
});

test("only the site's own page is answered", async () => {
  for (const headers of [{}, { origin: "https://example.com" }, { origin: "null" }]) {
    const { response, text } = await post({ messages: [says("hello")] }, { headers });
    assert.deepEqual([response.status, text], [403, "The assistant answers only this site's own page."]);
  }
  assert.equal((await fetch(`${server.origin}/api/chat/`)).status, 405);
  assert.equal((await fetch(`${server.origin}/api/chat`, { redirect: "manual" })).headers.get("location"), "/api/chat/");
});
