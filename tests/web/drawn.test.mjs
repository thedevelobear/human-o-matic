// How the chat draws the conversation, by the app's own components and React: a transcript, where each
// change's line says whether it is applied; the requests' form, closed, since the agent asks the same
// in words; a silent section, which has no pattern; and a part that can't be drawn, which takes
// nothing else with it, nor a change from sight; and the composer, whose button says what it does, with
// Stop out of its place.

import "./tsx.mjs";

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import { setImmediate as turn } from "node:timers/promises";

const app = createRequire(new URL("../../site/package.json", import.meta.url));
const { createElement } = app("react");
const { createRoot } = app("react-dom/client");
const { renderToStaticMarkup } = app("react-dom/server");

const { CallLine, Guarded, Pattern, Sections, Turn } = await import("../../site/components/chat/Turn.tsx");
const { Conversation, RequestsForm } = await import("../../site/components/chat/Chat.tsx");
const { MessageScrollerProvider } = await import("../../site/components/ui/message-scroller.tsx");

const { CLOSED, DAY_SPENT, NO_CREDIT, SITE_SPENT, TOO_FAST, TOO_LONG } = await import("../../site/lib/limits.ts");

const draw = (component, props) => renderToStaticMarkup(createElement(component, props));
const section = (more) => ({ start: 0, bars: 8, label: "bars 1 to 8", group: "A", name: "", plays: "hats", pattern: { lines: ["hat |x.x.|"] }, ...more });

test("a silent section, which get_sections gives no pattern, is drawn as silent", () => {
  const silent = section({ start: 8, label: "bars 9 to 12", plays: "silent", pattern: null });

  assert.match(draw(Pattern, { section: section() }), /<svg/);
  assert.equal(draw(Pattern, { section: silent }), "<p>Silent: no drum plays in these bars.</p>");
  assert.equal(words(draw(Sections, { sections: [section({ name: "verse" }), silent] })), "A: bars 1 to 8, verse, hats A: bars 9 to 12, silent");
});

/** The text of `html`, its tags as spaces. */
const words = (html) => html.replace(/<[^>]*>/g, " ").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/\s+/g, " ").trim();

const call = (tool, state, more) => ({ type: `tool-${tool}`, toolCallId: "a", state, input: {}, ...more });
/** What useAgent.ts holds, as far as a line of the conversation reads it. */
const agentOf = ({ messages = [], settled, ...page } = {}) => ({
  messages,
  page: { song: {}, maps: null, busy: "", ...page },
  linesOf: () => ["Set B, bars 9 to 24: energy 0.95", "It starts the song over"],
  settledAs: () => settled,
});

test("a change's line says whether it is proposed, applied or not, and why the engine refused it", () => {
  const line = (state, settled, more) => words(draw(CallLine, { call: call("set_style", state, more), agent: agentOf({ settled }) }));
  const what = "Set B, bars 9 to 24: energy 0.95 It starts the song over";

  assert.equal(line("input-available"), `Proposed: ${what}`);
  assert.equal(line("input-available", { ran: true }), `Applying: ${what}`);
  assert.equal(line("output-available", { ran: true }), `Applied: ${what}`);
  assert.equal(line("output-error", { ran: true }, { errorText: "no song is open" }), `Not applied: ${what} Why: no song is open`);
  // Closed by a message, which leaves it as it was here, and by Stop.
  assert.equal(line("input-available", { ran: false }), `Not applied: ${what}`);
  assert.equal(line("output-error", { ran: false }, { errorText: "not run: the user stopped the reply" }), `Not applied: ${what}`);
  // The route refused it, so nothing is drawn from its arguments.
  assert.equal(line("output-error"), "The assistant tried something it can't do here");
});

test("the user's lines are marked as theirs, and a read is one line, with the sections where they are news", () => {
  const read = (id) => call("get_sections", "output-available", { toolCallId: id, output: { sections: [section()] } });
  const own = { id: "u", role: "user", parts: [{ type: "text", text: "I attached my MIDI file." }, { type: "text", text: "loose" }] };
  const reply = { id: "a", role: "assistant", parts: [{ type: "step-start" }, read("1"), { type: "text", text: "**Two** parts." }, read("2")] };
  const agent = agentOf({ messages: [own, reply] });
  const html = draw(Turn, { message: reply, agent });

  assert.equal(words(draw(Turn, { message: own, agent })), "&gt; I attached my MIDI file. loose");
  assert.equal(words(html), "Read 1 section A: bars 1 to 8, hats Two parts. Read 1 section");
  assert.equal(html.match(/<details open/g).length, 1);
});

/** The whole chat, as `agent` has it: what is over the composer's field, and what is in its box. */
function chat({ draft = "", busy = "", ...agent }) {
  const page = { engine: { phase: "ready", text: "" }, file: { name: "song.mid" }, song: { sections: [] }, asked: null, draft, busy };
  const html = draw(Conversation, { agent: { ...agentOf(page), proposed: [], replying: false, next: null, again: false, ...agent } });
  const [over, box] = html.slice(html.lastIndexOf('<div aria-live="polite"')).split(/<div[^>]* data-slot="input-group"[^>]*>/);
  return { over, box: box.slice(0, box.indexOf("</form>")) };
}

test("Stop is over the composer's box, where nothing that applies comes after it, and Send or Apply keeps its place in it", () => {
  const messages = [{ id: "u", role: "user", parts: [{ type: "text", text: "go" }] }];
  const coming = chat({ messages, replying: true });
  const proposed = chat({ messages, proposed: [call("set_style", "input-available")], next: "apply" });
  const submits = (html) => html.match(/<button[^>]*type="submit"[^>]*>/g) ?? [];

  assert.match(words(coming.over), /The assistant is replying Stop/);
  assert.deepEqual([words(coming.box), words(proposed.box)], ["Attach another file Send", "Attach another file Apply"]);
  assert.deepEqual([submits(coming.over), submits(proposed.over)], [[], []]);
  // Its row stays once the reply is whole, so that nothing moves under a click at that moment.
  const row = (html) => /<div class="[^"]*min-h-11[^"]*">/.exec(html)?.[0];
  const whole = chat({ messages: [{ id: "a", role: "assistant", parts: [{ type: "text", text: "Done." }] }] });
  assert.ok(row(coming.over));
  assert.deepEqual([row(proposed.over), row(whole.over)], Array(2).fill(row(coming.over)));
  assert.deepEqual([coming.box, proposed.box].map((html) => submits(html).map((button) => / disabled=""/.test(button))), [[true], [false]]);
});

test("the button and the hint say what Enter does, whatever is typed", () => {
  const proposed = [call("set_style", "input-available")];
  const messages = [{ id: "a", role: "assistant", parts: proposed }];
  const says = (agent) => {
    const { over, box } = chat({ messages, proposed, ...agent });
    return [words(over), words(box).split(" ").at(-1)];
  };
  const ENTER = "Enter to apply, or say what to change Tap Apply, or say what to change";

  assert.match(says({ next: "apply" })[0], new RegExp(`${ENTER}$`));
  assert.deepEqual([says({ next: "apply", draft: "yes" })[1], says({ next: "send", draft: "ok" })[1]], ["Apply", "Send"]);
  assert.match(says({ next: "send", draft: "ok" })[0], /Sending this applies none of the changes$/);
  // Lines that have only just come up say the same, with the button off until they can be applied.
  assert.match(says({ next: null })[0], new RegExp(`${ENTER}$`));
  assert.match(chat({ messages, proposed, next: null }).box, /<button[^>]*type="submit"[^>]* disabled=""[^>]*>.*Apply<\/button>/);
  // Off too, but for what would be sent: with nothing proposed, or while a call runs, whatever is typed.
  assert.deepEqual([says({ next: null, proposed: [] })[1], says({ next: null, busy: "reply", draft: "softer" })[1]], ["Send", "Send"]);
  // Once more, for lines that a change before them has changed, on the page and for a screen reader.
  const [again] = says({ next: "apply", again: true });
  assert.match(again, new RegExp(`The changes left now read differently, so check them. ${ENTER}$`));
  assert.match(again, /The changes left now read differently, so check them. Proposed: /);
});

test("what the file leaves open is asked once, in the agent's words, with its form closed beside them", () => {
  const asked = { at: 1, forms: [{ message: "What is the song's tempo in BPM?", fields: [] }], values: {} };
  const form = createElement(RequestsForm, { agent: agentOf({ wrong: "" }), asked, idle: true });
  const html = renderToStaticMarkup(createElement(MessageScrollerProvider, null, form));

  assert.match(html, /^<details><summary[^>]*>Answer in a form<\/summary>/);
  assert.equal(words(html), "Answer in a form What is the song's tempo in BPM? Send these answers");
});

test("each button of the chat shows its own work, and no other's, and a line says it to a screen reader", () => {
  const messages = [{ id: "u", role: "user", parts: [{ type: "text", text: "go" }] }];
  const working = (html) => [...html.matchAll(/<button[^>]*aria-busy="true"[^>]*>(.*?)<\/button>/gs)].map(([, inside]) => [words(inside), /animate-turn/.test(inside)]);
  const boxOf = (agent) => working(chat({ messages, ...agent }).box);

  assert.deepEqual(boxOf({}), []);
  assert.deepEqual([boxOf({ replying: true }), boxOf({ busy: "reply" })], Array(2).fill([["Send", true]]));
  assert.deepEqual(boxOf({ busy: "attach" }), [["Attach another file", true]]);
  assert.deepEqual([boxOf({ busy: "answers" }), boxOf({ busy: "download" })], [[], []]);

  const asked = { at: 1, forms: [], values: {} };
  const form = (busy) => createElement(RequestsForm, { agent: agentOf({ wrong: "", busy }), asked, idle: !busy });
  const drawnForm = (busy) => working(renderToStaticMarkup(createElement(MessageScrollerProvider, null, form(busy))));
  assert.deepEqual([drawnForm(""), drawnForm("reply"), drawnForm("answers")], [[], [], [["Send these answers", true]]]);

  const conversion = { changed: [], collisions: [], low_confidence: { read: {}, written: {} } };
  const offer = call("offer_download", "output-available", { output: { offered: "humanized", to_kit: "gm/default", summary: { conversion, creative: null } } });
  const line = (busy) => working(draw(CallLine, { call: offer, agent: agentOf({ song: { offered: "humanized" }, busy, messages: [{ role: "assistant", parts: [offer] }] }) }));
  assert.deepEqual([line(""), line("reply"), line("download")], [[], [], [["Download the file", true]]]);

  const page = { engine: { phase: "ready", text: "" }, file: null, song: { sections: [] }, asked: null, draft: "", busy: "reply" };
  const whole = draw(Conversation, { agent: { ...agentOf(page), proposed: [], replying: false, next: null, again: false } });
  assert.match(whole, /<p role="status" class="sr-only">Working on your file<\/p>/);
});

test("the chat's errors have the names they are scrolled to by", () => {
  const page = { engine: { phase: "ready", text: "" }, file: null, song: { sections: [] }, asked: null, draft: "", problem: "No file." };
  const whole = draw(Conversation, { agent: { ...agentOf(page), proposed: [], replying: false, next: null, again: false } });
  const form = createElement(RequestsForm, { agent: agentOf({ wrong: "Too fast." }), asked: { at: 1, forms: [], values: {} }, idle: true });

  assert.match(whole, /<p id="chat-problem" role="alert"[^>]*>No file\.<\/p>/);
  assert.match(renderToStaticMarkup(createElement(MessageScrollerProvider, null, form)), /<p id="chat-wrong" role="alert"[^>]*>Too fast\.<\/p>/);
});

test("the notice is whole before the first message and short after it, and the last messages left are counted", () => {
  const said = (count) => Array.from({ length: count }, (_, at) => ({ id: String(at), role: "user", parts: [{ type: "text", text: "go" }] }));
  const page = { engine: { phase: "ready", text: "" }, file: null, song: { sections: [] }, asked: null, draft: "" };
  const whole = (messages, error) => words(draw(Conversation, { agent: { ...agentOf({ ...page, messages }), proposed: [], replying: false, next: null, again: false, error } }));

  assert.match(whole([]), /its tracks' names.*use them to train its models.*Don't type anything personal.*IP address.*our host may keep request logs/);
  assert.match(whole(said(1)), /which may train on it.*its tracks' names.*host may keep request logs/);
  assert.doesNotMatch(whole(said(1)), /IP address/);
  assert.doesNotMatch(whole(said(16)), /left in this conversation/);
  assert.match(whole(said(17)), /3 messages left in this conversation/);
  assert.match(whole(said(20)), /No message left in this conversation/);
});

test("an error that trying again won't change offers the manual mode, and any other Try again", () => {
  const page = { engine: { phase: "ready", text: "" }, file: null, song: { sections: [] }, asked: null, draft: "" };
  const shown = (message) => draw(Conversation, { agent: { ...agentOf(page), proposed: [], replying: false, next: null, again: false, error: new Error(message) } });

  for (const rests of [CLOSED, NO_CREDIT, SITE_SPENT, DAY_SPENT, TOO_LONG]) {
    assert.match(shown(rests), /<a href="\/manual\/"[^>]*>Work manually<\/a>/);
    assert.doesNotMatch(shown(rests), /Try again<\/button>/);
  }
  assert.match(shown(TOO_FAST), /Try again<\/button>/);
  assert.doesNotMatch(shown(TOO_FAST), /Work manually/);
});

test("a new file has one line, with what to listen for and its button, until a call changes it", () => {
  const conversion = { changed: [{ source: "splash.1.hit", target: "drop", notes: 2 }], collisions: [], low_confidence: { read: {}, written: {} } };
  const offer = call("offer_download", "output-available", { output: { offered: "humanized", to_kit: "gm/default", summary: { conversion, creative: null } } });
  const line = (offered, ...after) =>
    words(draw(CallLine, { call: offer, agent: agentOf({ song: { offered }, messages: [{ role: "assistant", parts: [offer, ...after] }] }) }));

  assert.equal(
    line("humanized"),
    "Your new file is ready, to drag from your downloads onto the track with gm/default in your DAW. " +
      "Listen for: 2 notes of splash.1.hit left out. Download the file",
  );
  assert.match(line(null), /^The file offered here has changed since\./);
  assert.equal(line("humanized", { ...offer }), "Checked the file");
});

/** What React needs of an element to put it in a page, which keeps its text and what it holds. */
function element(tagName) {
  const held = [];
  return {
    nodeType: 1,
    nodeName: tagName,
    tagName,
    ownerDocument: globalThis.document,
    textContent: "",
    held,
    setAttribute() {},
    addEventListener() {},
    appendChild: (child) => held.push(child),
    removeChild: (child) => held.splice(held.indexOf(child), 1),
  };
}

/** `children` drawn in a page, what can't be among them: the elements it has then, and the errors. */
async function drawn(children) {
  globalThis.window = globalThis;
  globalThis.HTMLIFrameElement = class {};
  globalThis.document = { nodeType: 9, addEventListener() {}, createElement: element, createTextNode: (textContent) => ({ textContent }) };
  const errors = [];
  const page = element("DIV");
  const root = createRoot(page, { onCaughtError: (error) => errors.push(error.message), onUncaughtError: assert.fail });
  root.render(children);
  for (let left = 50; left; left--) {
    await turn();
  }
  const text = ({ textContent, held = [] }) => textContent + held.map(text).join("");
  const shown = page.held.map(text);
  root.unmount();
  return { shown, errors };
}

test("a proposed change whose line can't be drawn shows its tool and its exact arguments, since Enter still runs it", async () => {
  const input = { style: "loose", seed: 3 };
  const draws = (state, settled) => {
    const message = { id: "a", role: "assistant", parts: [call("set_style", state, { input }), { type: "text", text: "Loose." }] };
    const agent = { ...agentOf({ messages: [message], settled }), linesOf: () => { throw new Error("no words"); } };
    return drawn(createElement(Turn, { message, agent }));
  };

  const { shown, errors } = await draws("input-available");
  assert.deepEqual([shown, errors], [['Proposed: set_style {"style":"loose","seed":3}Loose.'], ["no words"]]);
  assert.match((await draws("output-available", { ran: true, lines: [] })).shown[0], /^Applied: set_style \{/);
});

test("a message that can't be drawn leaves a plain line in its place, and the others as they were", async () => {
  const Broken = () => {
    throw new Error("no lines");
  };
  const say = (text) => createElement(Guarded, { key: text }, createElement("p", null, text));

  const { shown, errors } = await drawn([say("before"), createElement(Guarded, { key: "broken" }, createElement(Broken)), say("after")]);

  assert.deepEqual(shown, ["before", "This part of the conversation couldn't be shown.", "after"]);
  assert.deepEqual(errors, ["no lines"]);
});
