import { createElement } from "react";
// Its `core` has no parser of raw HTML, which it shows as the text it is.
import { type Components, Streamdown } from "streamdown/core";

/** What a reply is drawn with, each as the browser's own element, with none of Streamdown's
 * controls. Anything else is its text alone: a link isn't one, and an image is nothing, so a
 * reply can't lead the reader anywhere or load anything. */
const TAGS = [
  ...["p", "br", "hr", "strong", "em", "del", "ul", "ol", "li", "blockquote", "code", "pre"],
  ...["table", "thead", "tbody", "tr", "th", "td"],
];
const HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"];
const ALLOWED = [...TAGS, ...HEADINGS];
// A heading is one of the conversation's, under the page's own.
const PARTS = Object.fromEntries([...TAGS.map((tag) => [tag, tag]), ...HEADINGS.map((tag) => [tag, "h3"])]) as Components;

/** The assistant's words, a model's and so untrusted, as Markdown. Written without JSX, so
 * `node --test` draws it as it is. */
export function Markdown({ children }: { children: string }) {
  return createElement(
    Streamdown,
    { className: "reply", components: PARTS, allowedElements: ALLOWED, unwrapDisallowed: true },
    children,
  );
}
