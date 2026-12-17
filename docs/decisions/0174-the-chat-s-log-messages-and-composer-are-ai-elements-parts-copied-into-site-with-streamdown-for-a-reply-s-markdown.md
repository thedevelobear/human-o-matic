# 0174. The chat's log, messages and composer are AI Elements' parts copied into site/, with streamdown for a reply's Markdown

- **Status:** Accepted
- **Date:** 2026-12-16

- The conversation, its messages and the composer are AI Elements' patterns, built from shadcn/ui's components for Base UI: the message scroller, the message, the input group and the button. Their source is copied into `site/components/ui/`, cut to what the page uses and put in the site's look, with shadcn/ui's licence beside it. shadcn/ui's colour names are the site's palette, in `site/styles/site.css`. The lines for a change, a read, the sections and the download, and the form, are the site's own.
- The conversation reads as a transcript, in the site's type and palette: the user's lines are marked with a `>` and bold, the assistant's text is plain, and a call is a short line, with no box around any of them.
- Left out: `motion`, the bubble, attachment and dropdown-menu parts, and every animation, dark-mode and smooth-scroll rule of the copied source.
- A reply is a model's text, and untrusted. `site/components/chat/Markdown.ts` draws it with `streamdown/core`, which has no parser of raw HTML, as a fixed list of plain elements: text, lists, headings, code and tables. HTML shows as the text it is, a link as its words alone, and an image as nothing. Streamdown's own controls, code highlighting, maths and diagrams aren't used. A test holds this.
- The log is `role="log"` with `aria-busy` while a reply streams. It is silent, and a polite line beside it has each reply once it is whole, so nothing is read out token by token. What scrolls is a region that the keyboard reaches.
- The pages' CSP stays as it is. The HTML the server sends has no inline style, and in Chromium the page broke no rule of the policy.

| Package | Version | For |
|---|---|---|
| `@shadcn/react` | 0.3.1 | The scroller: it follows the reply, and stays where the reader scrolled to |
| `@base-ui/react` | 1.9.0 | The button. It has 5 direct dependencies, where `radix-ui` has 55 |
| `class-variance-authority` | 0.7.1 | The button's variants |
| `cn` | 0.5.2 | Joining Tailwind's classes |
| `lucide-react` | 1.92.0 | The icons |
| `streamdown` | 2.8.3 | Markdown |

**The cost,** compressed JavaScript of each page, as a browser of today loads it:

| | Before | After |
|---|---:|---:|
| `/` | 137 KB | 137 KB |
| `/manual/` | 160 KB | 160 KB |
| `/chat/` | 252 KB | 407 KB |

Streamdown is 132 KB of the 155 KB. The stylesheet, one for every page, grew from 9.1 to 9.8 KB.

**Why:** The scroller handles what is hard to get right by hand, such as following a reply as it grows without taking the page from a reader who has scrolled up. Lines of text take less room than boxes, and a round is read and answered without leaving the composer. Markdown shows a model's lists and emphasis as they are meant, where plain text showed the marks. The source is the site's to change, so the design needs no fork of a package.

**Consequences:** The copied source gets no updates: a fix in shadcn/ui is copied by hand. The packages bring 129 more into the lockfile. A reply can't give a link to click.
