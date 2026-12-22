# 0209. A button shows that it works until the engine answers, keeps the focus, and starts nothing twice

- **Status:** Proposed
- **Date:** 2026-12-22

- **Which:** on the manual page and in the chat, every button whose click makes the engine or the assistant work. On the manual page: the steps of the top bar, each step's Next button, "Open the song", "Confirm", the section strip, the section edits and takes, the review's "Change answers", "Remap", both of the Guitar Pro tab's "Convert", and each download. In the chat: Send or Apply, "Attach another file", "Send these answers" and "Download the file". A `.gp` chosen, which the engine reads at once, shows the same beside its name, and another can be chosen in its place meanwhile.
- **How it looks:** a ring that turns takes the place of the button's arrow or icon, or follows its words, and the button stays pressed. With `prefers-reduced-motion` the ring is still.
- **For assistive technology:** the button has `aria-busy`, and a status line for screen readers alone says "Working", or in the chat what the row over the composer says.
- **On the manual page** a button that works does nothing more, by a click or by Enter in its form's fields. It has `aria-disabled` and not `disabled`, which would take the focus from it. It stops showing it when the work ends, with an error too, or when what it works on is changed or deleted, since the reply is then dropped and the button can be used again.
- **A step entered** is shown at once, as before, and until the engine has given what it shows, its place in the top bar and its own Next button show that they work, since the button clicked is on the step before.
- **In the chat** the buttons that were off while the page works stay off, and only the one whose work it is shows it. Send shows it for a reply and for the agent's calls.
- **What does no such work shows nothing:** a tab, a dialog, a row added or removed, a MIDI file chosen, which is only read into the page's memory, and "Delete my file now", after which the loading view shows the engine's progress.
- **One way for all:** `WorkButton` draws it, and in `useManual.ts` `work(button, task)` marks it. The engine runs in a Web Worker, so nothing keeps the page from drawing it.

**Why:** A conversion takes seconds, and a button that looks as it did invites a second click. A mark tied to what is worked on can't be left on by a reply that never comes.
