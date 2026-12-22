# 0210. An error is scrolled to smoothly, at its first mark or else at the alert line

- **Status:** Proposed
- **Date:** 2026-12-22

- **When:** each time an error comes up on the manual page or in the chat, the page scrolls smoothly to it, the same error on another try included. With `prefers-reduced-motion` it goes there at once. An error already in view, with a little room around it, moves nothing. An error taken away moves nothing either.
- **To what:** where an error is marked at a field, to the first mark, with its field in view and focused: a track or a row whose instrument can't play it, a change of the song's that can't be made, and a row with no MIDI file, which is now marked under its picker too. Any other error is scrolled to at the alert line above the step or tab, or in the chat over the composer, or in the form whose answers it is about. The focus then stays where it was.
- **The status line** is emptied as the engine's error comes, so nothing above the alert goes away as the page scrolls to it.
- **Left to others:** a field that the browser finds empty or out of range as a form is sent, which the browser shows by itself; the loading view's failure, which is alone on the page; and a change the engine refuses in the chat, which is a line of the conversation that the log follows.
- **One way for all:** `showError` scrolls, called by `problem` in `useManual.ts` and in `useAgent.ts`, and for the route's errors as they come.

**Why:** A long form's button is far below the alert line, so an error said there alone went unseen, and the click seemed to do nothing. A mark says what to change and where, which the alert line's count doesn't, so it goes first.

**Consequences:** After an error at the alert line the focus can be off the screen, on the button clicked. The alert line is read out by itself, and moving the focus to it would lose the user's place in the form.
