// Stand-ins for AI Gateway and for the limits' store, Upstash Redis, loaded into the app's server before it starts (`node --import`): it
// answers the AI SDK's calls in the gateway's protocol, so the route's test needs no key and no
// network. The user's last message names the reply, by its first word, and each request is written
// to the file GATEWAY_LOG names, a line each. With GATEWAY_AGENT, the module it names gives each reply
// in place of that word, for the eval suite's test.

import { appendFileSync } from "node:fs";

const GATEWAY = "https://ai-gateway.vercel.sh/";
const USAGE = { inputTokens: { total: 1 }, outputTokens: { total: 1 } };

const finish = (unified) => ({ type: "finish", usage: USAGE, finishReason: { unified, raw: unified } });
const says = (delta) => [
  { type: "text-start", id: "0" },
  { type: "text-delta", id: "0", delta },
  { type: "text-end", id: "0" },
  finish("stop"),
];
const calls = (toolName, input) => [
  { type: "tool-call", toolCallId: crypto.randomUUID(), toolName, input: JSON.stringify(input) },
  finish("tool-calls"),
];

const REPLIES = {
  hello: () => says("Hello."),
  // The provider stops its reply, for what it was asked.
  filtered: () => [...says("Well, ").slice(0, -1), finish("content-filter")],
  open: () => calls("open_session", { from_map: "gm" }),
  // Two calls with one ID, which is the same in every reply, as some models give it.
  same: () => [
    ...["gm", "ezdrummer-3"].flatMap((map) => [
      { type: "tool-input-start", id: "call_0", toolName: "kit_articulations" },
      { type: "tool-input-end", id: "call_0" },
      { type: "tool-call", toolCallId: "call_0", toolName: "kit_articulations", input: JSON.stringify({ map }) },
    ]),
    finish("tool-calls"),
  ],
  // The model's most tokens end its reply.
  cut: () => [...says("Well, ").slice(0, -1), finish("length")],
  // Calls that never fit their tool.
  stubborn: () => calls("set_style", { style: "wild" }),
  // A call that doesn't fit its tool, then, told so, one that does.
  wrong: (told) => (told ? says("Sorry.") : calls("set_style", { style: "wild" })),
};

const TYPES = { 401: "authentication_error", 403: "customer_verification_required", 404: "model_not_found", 429: "rate_limit_exceeded" };

/** A refusal of the gateway's, of the type it gives the status, or of `type`. */
function refusal(status, type = TYPES[status] ?? "x") {
  // A provider's own words, which the route must not pass on.
  const error = { type, message: `the provider's words on ${process.env.AI_GATEWAY_API_KEY}` };
  return Response.json({ error }, { status, headers: { "retry-after-ms": "1" } });
}

// The store: it counts each key, as the library's script for a fixed window does, one host of it
// refuses it, and one never answers. A key is the limit's name, the client and the window.
const counts = new Map();
function store(url, body) {
  if (url.hostname.startsWith("mute")) {
    return new Response("the store's words on token-of-the-test", { status: 401 });
  }
  if (url.hostname.startsWith("slow")) {
    return new Promise(() => {});
  }
  const reply = (command) => {
    const [, , , key, most] = command;
    const count = (counts.get(key) ?? (/^chat:day:spent-199:/.test(key) ? 199 : 0)) + 1;
    counts.set(key, count);
    return { result: [count, Number(most)] };
  };
  return Response.json(Array.isArray(body[0]) ? body.map(reply) : reply(body));
}
if (process.env.STILL_CLOCK) {
  // So that no window ends under a test.
  const now = Date.now();
  Date.now = () => now;
}

const agent = process.env.GATEWAY_AGENT && (await import(process.env.GATEWAY_AGENT)).default;

const network = globalThis.fetch;
globalThis.fetch = async (url, init) => {
  if (URL.canParse(String(url)) && new URL(url).hostname.endsWith("store.test")) {
    return store(new URL(url), JSON.parse(init.body));
  }
  if (!String(url).startsWith(GATEWAY)) {
    return network(url, init);
  }
  const headers = Object.fromEntries(new Headers(init.headers));
  const body = JSON.parse(init.body);
  appendFileSync(process.env.GATEWAY_LOG, `${JSON.stringify({ url: String(url), headers, body })}\n`);
  if (agent) {
    return agent(body);
  }
  const asked = body.prompt.findLast(({ role }) => role === "user").content[0].text;
  const [word, status, , type] = asked.split(" ");
  if (word === "refuse") {
    return refusal(Number(status), type);
  }
  const parts = REPLIES[word](body.prompt.at(-1).role === "tool");
  return new Response(parts.map((part) => `data: ${JSON.stringify(part)}\n\n`).join(""), {
    headers: { "content-type": "text/event-stream" },
  });
};
