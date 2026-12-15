# 0161. The site has no feedback form

- **Status:** Proposed
- **Date:** 2026-12-15

- The feedback form is removed from the site, in both modes, with nothing in its place: the form, step 8, its request, the settings it sent, and the notice's sentences about it. The manual flow ends at step 7, Download.
- Feedback reaches the project outside the site.
- The page makes no request with a body. Its notice keeps what is still true: the file stays on the user's computer, and neither it, its name nor its notes are sent, the host may keep request logs, Google Fonts sees the visitor's address, and how to reach the owner.
- [ADR 0099](0099-the-site-s-feedback-form-keeps-text-and-settings-never-midi.md), [ADR 0127](0127-feedback-is-kept-by-netlify-forms-posted-url-encoded-to-the-site-s-own-root-from-a-static-form-in-index-html.md) and [ADR 0128](0128-the-feedback-s-settings-include-each-section-s-take.md) are superseded. [ADR 0100](0100-the-site-runs-the-engine-in-the-browser-under-pyodide-from-static-files.md)'s line that feedback goes to a store, [ADR 0121](0121-the-page-has-seven-steps-until-the-feedback-form-opens-the-song-afresh-for-each-kit-and-takes-the-next-seed-for-a-new-take.md)'s eighth step and [ADR 0131](0131-the-site-s-remap-is-a-tab-of-its-own-beside-the-re-performing-flow-with-a-short-flow-and-no-feedback.md)'s line that the form stays with the re-performing flow no longer hold.

**Why:** Feedback already comes another way. Without the form the site collects nothing a visitor writes, needs no store when it changes host, and its notice is shorter.

**Consequences:** Submissions Netlify already holds stay in its Forms page, with the senders' addresses, until the owner deletes them there. The notice no longer says how to have them deleted, but still gives the owner's address.
