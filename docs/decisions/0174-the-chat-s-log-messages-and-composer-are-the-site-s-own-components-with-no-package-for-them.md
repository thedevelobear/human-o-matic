# 0174. The chat's log, messages and composer are the site's own components, with no package for them

- **Status:** Proposed
- **Date:** 2026-12-15

- The conversation is a `role="log"` element, its messages elements in the site's classes, and the composer a form with a `textarea`, in `site/components/chat/`. Replies are plain text with their line breaks, and the prompt asks for no Markdown.
- AI Elements' conversation, message and composer, from shadcn/ui, aren't copied in. Their source is the site's to keep, but it imports `@shadcn/react`, `cn`, `class-variance-authority`, `lucide-react`, and `radix-ui` or `@base-ui/react`, and `streamdown` for a reply's Markdown.
- The chat adds `ai`, `@ai-sdk/react` and `zod` alone ([ADR 0145](0145-m9-is-built-in-next-js-with-the-vercel-ai-sdk.md)), and the pages' CSP stays as it is.

**Why:** What the chat needs most, its approval, question, request, section and download cards, the site writes itself in any case, over the manual page's forms and drum grid. What is left is a list and a text field, which don't need five packages or more.

**Consequences:** A reply that uses Markdown all the same shows its marks. The design PR can take a component library if the design calls for one.
