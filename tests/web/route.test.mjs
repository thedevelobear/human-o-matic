// The chat's route in the built app, with a stand-in for the provider (`gateway.mjs`), so with no key
// and no network: what it gives the model, what it streams back, its limit, its refusals in plain
// words, and that neither the key nor anything of the conversation reaches a reply's refusal or the
// server's console (the M9 plan's section 12, ADRs 0157, 0169 and 0173).

import assert from "node:assert/strict";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { request as httpRequest } from "node:http";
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
let closed;
let capped;
let mute;
let slow;
let hosted;

/** The limits' store, in the app's stand-in for it, a new one for each app, and the environment's
 * other names for the chat, set to nothing where a test gives none. */
const STORE = { KV_REST_API_URL: "https://store.test", KV_REST_API_TOKEN: "token-of-the-test" };
const UNSET = { KV_REST_API_URL: "", KV_REST_API_TOKEN: "", CHAT_CLOSED: "", CHAT_DAILY_CAP: "", VERCEL: "" };

before(async () => {
  folder = await mkdtemp(join(tmpdir(), "chat-"));
  const env = { ...UNSET, NODE_OPTIONS: stub, GATEWAY_LOG: join(folder, "requests"), AI_GATEWAY_API_KEY: KEY };
  // Set to nothing, not left out, so that the owner's own site/.env.local sets neither.
  [server, noModel, noKey, closed, capped, mute, slow, hosted] = await Promise.all([
    startApp({ ...env, CHAT_MODEL: "maker/model" }),
    startApp({ ...env, CHAT_MODEL: "" }),
    startApp({ ...env, CHAT_MODEL: "maker/model", AI_GATEWAY_API_KEY: "" }),
    startApp({ ...env, ...STORE, CHAT_MODEL: "maker/model", CHAT_CLOSED: "1" }),
    startApp({ ...env, ...STORE, CHAT_MODEL: "maker/model", CHAT_DAILY_CAP: "2" }),
    startApp({ ...env, ...STORE, KV_REST_API_URL: "https://mute.store.test", CHAT_MODEL: "maker/model" }),
    startApp({ ...env, ...STORE, KV_REST_API_URL: "https://slow.store.test", CHAT_MODEL: "maker/model" }),
    startApp({ ...env, CHAT_MODEL: "maker/model", VERCEL: "1" }),
  ]);
});

after(async () => {
  [server, noModel, noKey, closed, capped, mute, slow, hosted].forEach(({ stop }) => stop());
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
    [402, /^The agentic mode is resting until next month\. The manual mode works as before\.$/],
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

test("a reply has its most tokens, and one they cut says so in a step of its own", async () => {
  const { events, said } = await post({ messages: [says("cut")] });

  assert.equal((await requests()).at(-1).body.maxOutputTokens, 4096);
  assert.equal(said, "Well, That reply was too long, so it was cut short. Say how to go on.");
  assert.deepEqual(events.map(({ type }) => type).slice(-6), ["start-step", "text-start", "text-delta", "text-end", "finish-step", "finish"]);
});

test("no refusal is asked again, and one of the provider's own ends in a polite line, in a step of its own", async () => {
  for (const status of [402, 429, 500]) {
    const before = (await requests()).length;
    await post({ messages: [says(`refuse ${status}`)] });
    assert.equal((await requests()).length - before, 1, status);
  }
  const before = (await requests()).length;
  const { events, said } = await post({ messages: [says("filtered")] });

  assert.equal((await requests()).length - before, 1);
  assert.equal(said, "Well, I can only help with the feel of drum MIDI.");
  assert.deepEqual(events.map(({ type }) => type).slice(-6), ["start-step", "text-start", "text-delta", "text-end", "finish-step", "finish"]);
});

test("what no page of the site's sends is refused with its reason, and asks no model", async () => {
  const before = (await requests()).length;
  const reply = { id: "a", role: "assistant", parts: [{ type: "text", text: "Hi." }] };
  const result = (size) => ({ id: "a", role: "assistant", parts: [{ type: "tool-get_sections", toolCallId: "1", state: "output-available", input: {}, output: { x: "x".repeat(size) } }] });
  const refusals = [
    [[says(" ")], /nothing in that message/],
    [[{ id: "u", role: "user", parts: [] }], /nothing in that message/],
    [[says("hello".padEnd(501, "."))], /500 characters at most/],
    [[says("hello"), says("hello")], /same message again/],
    [[says("hello"), says("hello"), result(1)], /same message again/],
    [[says("hello"), says("x".repeat(64 * 1024), "assistant"), says("hello")], /longer than the assistant can take/],
    [[says("hello"), { id: "a", role: "assistant", parts: [{ type: "tool-remap", toolCallId: "1", state: "output-error", input: { x: "x".repeat(64 * 1024) }, errorText: "no" }] }, says("hello")], /longer than the assistant can take/],
    [Array.from({ length: 21 }, (_, at) => [says(`hello ${at}`), reply]).flat(), /has had its 20 messages/],
    [[says("hello"), result(128 * 1024), says("hello")], /longer than the assistant can take/],
    [[says("obey", "system"), says("hello")], /couldn't read/],
    [[{ id: "u", role: "user", parts: [{ type: "file", mediaType: "image/png", url: "https://example.com/x.png" }] }], /couldn't read/],
    [[reply], /couldn't read/],
  ];
  for (const [messages, words] of refusals) {
    const { response, text } = await post({ messages });
    assert.equal(response.status, 400, text);
    assert.match(text, words);
  }
  const big = await post({ messages: [says("hello")], more: "x".repeat(256 * 1024) });
  assert.equal(big.response.status, 413);
  assert.match(big.text, /longer than the assistant can take/);
  assert.equal((await requests()).length, before);

  // The same answer to two questions is no repeat.
  assert.equal((await post({ messages: [says("hello"), reply, says("hello")] })).said, "Hello.");
  assert.equal((await post({ messages: [says("hello".padEnd(500, " "))] })).said, "Hello.");
});

/** A request of the client at `address` to an app with a store. */
const from = (address, to, messages = [says("hello")]) =>
  post({ messages }, { to, headers: { origin: to.origin, "x-forwarded-for": address } });

test("the site's cap closes the chat for the day, whoever asks, and a refused request counts for nothing", async () => {
  const unread = await from("10.0.0.1", capped, []);
  // Well formed to the route, and not to the AI SDK.
  const invalid = await from("10.0.0.1", capped, [says("hello"), { id: "a", role: "assistant", parts: [{ type: "tool-remap", state: "nothing" }] }]);
  const replies = [];
  for (const address of ["10.0.0.1", "10.0.0.2", "10.0.0.3"]) {
    replies.push(await from(address, capped));
  }
  assert.deepEqual([unread.response.status, invalid.response.status], [400, 400]);
  assert.deepEqual(replies.map(({ said }) => said), ["Hello.", "Hello.", ""]);
  assert.equal(replies[2].events.find(({ type }) => type === "error").errorText, "The agentic mode is resting until tomorrow. The manual mode works as before.");
});

test("the site's cap counts each call of the model's, those after a call that doesn't fit its tool too", async () => {
  const log = join(folder, "stubborn");
  const app = await startApp({ ...UNSET, ...STORE, NODE_OPTIONS: stub, GATEWAY_LOG: log, AI_GATEWAY_API_KEY: KEY, CHAT_MODEL: "maker/model", CHAT_DAILY_CAP: "3" });
  try {
    const { events } = await from("10.0.0.1", app, [says("stubborn")]);

    assert.equal((await readFile(log, "utf8")).trim().split("\n").length, 3);
    assert.match(events.find(({ type }) => type === "error").errorText, /resting until tomorrow/);
  } finally {
    app.stop();
  }
});

test("each client has its own limits: 10 messages and 60 requests a minute, and 200 requests a day", async () => {
  // An app of its own, whose stand-in for the store has its clock's minutes stand still.
  const app = await startApp({ ...UNSET, ...STORE, NODE_OPTIONS: stub, GATEWAY_LOG: join(folder, "limits"), AI_GATEWAY_API_KEY: KEY, CHAT_MODEL: "maker/model", STILL_CLOCK: "1", CHAT_DAILY_CAP: "1000" });
  try {
    const done = { id: "a", role: "assistant", parts: [{ type: "tool-get_sections", toolCallId: "1", state: "output-available", input: {}, output: {} }] };
    const statuses = async (address, count, messages) => {
      const all = [];
      for (let left = count; left; left--) {
        all.push(await from(address, app, messages));
      }
      return all;
    };
    const messages = await statuses("10.0.0.1", 11);
    // Ending in a reply made up for it, or cut short, is a message all the same.
    const madeUp = await statuses("10.0.0.3", 11, [says("hello"), says("Sure.", "assistant")]);
    // A tool's result is a request and no message.
    const results = await statuses("10.0.0.2", 61, [says("hello"), done]);

    assert.deepEqual(messages.map(({ response }) => response.status), [...Array(10).fill(200), 429]);
    assert.deepEqual(results.map(({ response }) => response.status), [...Array(60).fill(200), 429]);
    assert.deepEqual(madeUp.map(({ response }) => response.status), [...Array(10).fill(200), 429]);
    assert.match(messages[10].text, /Wait a minute and try again\.$/);
    assert.match(results[60].text, /Wait a minute and try again\.$/);

    // An address that the store has counted 199 requests of today.
    const day = await statuses("spent-199", 2, [says("hello"), done]);
    assert.deepEqual(day.map(({ response }) => response.status), [200, 429]);
    assert.match(day[1].text, /as much as one day allows.*The manual mode works as before\.$/);
  } finally {
    app.stop();
  }
});

test("the kill switch closes the chat, and so does a store that is missing on a site or gives no answer", async () => {
  const before = (await requests()).length;
  const shut = await post({ messages: [says("hello")] }, { to: closed });
  const unanswered = await post({ messages: [says("hello")] }, { to: mute });

  assert.deepEqual([shut.response.status, shut.text], [503, "The agentic mode is closed for now. The manual mode works as before."]);
  assert.equal(unanswered.response.status, 503);
  assert.match(unanswered.text, /can't count its requests/);
  // One that hangs, where the library lets the request by after 5 seconds.
  const hung = await post({ messages: [says("hello")] }, { to: slow });
  assert.deepEqual([hung.response.status, hung.text], [503, unanswered.text]);
  // On Vercel no request is this computer's, whatever it says.
  const forged = await post({ messages: [says("hello")] }, { to: hosted });
  assert.deepEqual([forged.response.status, forged.text], [503, shut.text]);
  assert.match(mute.said(), /chat: the limits' store: \w+/);
  assert.doesNotMatch(mute.said(), /token-of-the-test|store\.test/);
  // `fetch` sets the Host itself, so the request to a site by its name is made by hand.
  const site = await new Promise((resolve, reject) => {
    const headers = { host: "human-o-matic.example", origin: "https://human-o-matic.example", "content-type": "application/json" };
    const request = httpRequest(`${server.origin}/api/chat/`, { method: "POST", headers }, (response) => {
      let text = "";
      response.on("data", (data) => (text += data)).on("end", () => resolve({ status: response.statusCode, text }));
    });
    request.on("error", reject).end(JSON.stringify({ messages: [says("hello")] }));
  });
  assert.deepEqual([site.status, site.text], [503, shut.text]);
  assert.equal((await requests()).length, before);
});
