// How the chat draws the conversation, by the app's own components and React: a silent section, which
// has no pattern, and a part that can't be drawn, which takes nothing else with it.

import "./tsx.mjs";

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import { setImmediate as turn } from "node:timers/promises";

const app = createRequire(new URL("../../site/package.json", import.meta.url));
const { createElement } = app("react");
const { createRoot } = app("react-dom/client");
const { renderToStaticMarkup } = app("react-dom/server");

const { Guarded, Shown } = await import("../../site/components/chat/cards.tsx");

const draw = (component, props) => renderToStaticMarkup(createElement(component, props));
const section = (more) => ({ start: 0, bars: 8, label: "bars 1 to 8", group: "A", name: "", plays: "hats", pattern: { lines: ["hat |x.x.|"] }, ...more });

test("a silent section, which get_sections gives no pattern, is drawn as silent", () => {
  assert.match(draw(Shown, { section: section() }), /Hats.*<svg/);
  const silent = draw(Shown, { section: section({ plays: "silent", pattern: null }) });
  assert.match(silent, /Silent/);
  assert.doesNotMatch(silent, /<svg/);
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

test("a message that can't be drawn leaves a plain line in its place, and the others as they were", async () => {
  globalThis.window = globalThis;
  globalThis.HTMLIFrameElement = class {};
  globalThis.document = { nodeType: 9, addEventListener() {}, createElement: element };
  const errors = [];
  const page = element("DIV");
  const root = createRoot(page, { onCaughtError: (error) => errors.push(error.message), onUncaughtError: assert.fail });
  const Broken = () => {
    throw new Error("no lines");
  };
  const say = (text) => createElement(Guarded, { key: text }, createElement("p", null, text));

  root.render([say("before"), createElement(Guarded, { key: "broken" }, createElement(Broken)), say("after")]);
  for (let left = 50; left; left--) {
    await turn();
  }

  assert.deepEqual(page.held.map(({ textContent }) => textContent), ["before", "This part of the conversation couldn't be shown.", "after"]);
  assert.deepEqual(errors, ["no lines"]);
  root.unmount();
});
