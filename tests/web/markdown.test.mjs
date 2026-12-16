// How the chat draws a reply, a model's words and so untrusted: `site/components/chat/Markdown.ts`,
// drawn by the app's own React. It makes plain elements, and nothing to follow, load or run.

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";

import { Markdown } from "../../site/components/chat/Markdown.ts";

const app = createRequire(new URL("../../site/package.json", import.meta.url));
const { createElement } = app("react");
const { renderToStaticMarkup } = app("react-dom/server");

/** A reply's HTML, inside the one element around it. */
const drawn = (text) => renderToStaticMarkup(createElement(Markdown, null, text)).replace(/^<div\b[^>]*>(.*)<\/div>$/s, "$1");
const tagsOf = (html) => [...new Set([...html.matchAll(/<([a-z]\w*)/g)].map(([, tag]) => tag))].sort();

test("a reply's Markdown is drawn as plain elements, while it is still coming too", () => {
  assert.equal(drawn("Set **B** to *loose*:\n\n- louder\n- later"), "<p>Set <strong>B</strong> to <em>loose</em>:</p><ul>\n<li>louder</li>\n<li>later</li>\n</ul>");
  assert.equal(drawn("# Big\n\n`energy`"), "<h3>Big</h3><p><code>energy</code></p>");
  assert.equal(drawn("The **chor"), "<p>The <strong>chor</strong></p>");
  assert.deepEqual(tagsOf(drawn("| a | b |\n|--|--|\n| 1 | 2 |\n\n```js\nlet a;\n```")), ["code", "pre", "table", "tbody", "td", "th", "thead", "tr"]);
});

test("a reply has no link, no image and no HTML of its own", () => {
  const away = "https://evil.example/x";
  for (const text of [
    `[Download it here](${away}) or <${away}> or ${away} or a@evil.example`,
    `[here][r]\n\n[r]: ${away}`,
    `[run](javascript:alert(1)) [read](data:text/html,hi)`,
    `![a picture](${away}.png) ![another][r]\n\n[r]: ${away}.png`,
    `a note[^1]\n\n[^1]: ${away}`,
    `- [ ] a task\n- [x] another`,
    `<a href="${away}">a</a> <img src="${away}" onerror="alert(1)"> <script>alert(1)</script>`,
    `<div style="color: red">\n<iframe src="${away}"></iframe>\n</div>\n\n<form action="${away}"><button>Go</button></form>`,
    `<svg onload="alert(1)"><style>* { display: none }</style></svg>`,
  ]) {
    const html = drawn(text);
    assert.deepEqual(tagsOf(html).filter((tag) => !["p", "ul", "ol", "li", "h3"].includes(tag)), [], text);
    assert.doesNotMatch(html, /<[^>]*\s(?:href|src|style|on\w+)=/, text);
  }
  // HTML is shown as the text it is, and a link as its words.
  assert.match(drawn("<b>hi</b>"), /&lt;b&gt;hi&lt;\/b&gt;/);
  assert.equal(drawn(`[Download it here](${away})`), "<p>Download it here</p>");
});
