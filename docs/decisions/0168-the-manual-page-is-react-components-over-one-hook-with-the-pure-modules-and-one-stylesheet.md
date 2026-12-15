# 0168. The manual page is React components over one hook, with the pure modules and one stylesheet

- **Status:** Accepted
- **Date:** 2026-12-15

- **The pure modules** `forms.js`, `questions.js`, `review.js` and `loading.js` are in `site/lib/` as they were, with their tests. What a round's card held in its inputs is `site/lib/round.ts`, pure too: the answer chosen of each question, what each control holds and which were moved. `node --test` loads it as it is, since Node runs TypeScript's types away.
- **The flow** is one hook, `site/components/manual/useManual.ts`: the page's state in one object, the worker, and a function for each thing the user does, as the static page had them. It is the only module that calls the engine. `Manual.tsx` draws the page from it, and the other components draw its parts. There is no state or component library.
- **The guards stay:** one call at a time; a round applies only as the page moves on; drafts last until the song is opened again; nothing is stored; no HTML is written from text. A reply about a file the user has since changed or deleted is dropped in one place, as it comes, which covers opening and downloading too.
- **Leaving the page** ends the worker.
- **The look** is one stylesheet for both modes, `site/styles/site.css`: Tailwind's layers, then the design's own classes outside any layer, so they win over a utility as they did. The header and the mascot are components both modes use. The favicon is `site/app/icon.svg`.
- **What a user sees** is the same but for what ADR 0166 changes, where the page lands in its scroll when a step was empty as it opened, the section edits closing when another file is chosen, every step fitting a phone's width, down to 320 px, where the drum grid scrolls by itself, a long file name wrapping, and the tagline of the other pages, which is 2 px lower on a wide screen.

**Why:** Keeping the functions, their order and the pure modules kept the port checkable against the old page, call by call. One object of state behind a hook is enough for one page whose every step depends on the one before.

**Consequences:** React and Next.js make the page's JavaScript about 160 KB compressed, where it was 35 KB; with its fonts the page is about 250 KB, within its 300 KB. The engine's replies are typed loosely in the hook, since their shape depends on the call.
