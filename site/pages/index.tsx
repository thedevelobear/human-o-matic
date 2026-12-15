import { CARD, HEADING, MAIN, Page, SECONDARY } from "../components/Page";

/** The mode chooser (ADR 0158). It loads nothing of the engine. */
export default function Chooser() {
  return (
    <Page title="human-o-matic">
      <h2 className={`${HEADING} mb-6`}>How do you want to work?</h2>
      <div className="grid gap-6 sm:grid-cols-2">
        <section aria-labelledby="manual" className={`${CARD} flex flex-col items-start gap-4`}>
          <h3 id="manual" className="font-display text-xl sm:text-2xl font-bold">
            Manual
          </h3>
          <p className="grow">
            Answer the questions with choices and sliders, step by step. Your file and your answers stay on your
            computer.
          </p>
          <a href="/manual/" className={MAIN}>
            Work manually
          </a>
        </section>
        <section aria-labelledby="agentic" className={`${CARD} flex flex-col items-start gap-4`}>
          <h3 id="agentic" className="font-display text-xl sm:text-2xl font-bold">
            Agentic <span className="badge">Not ready yet</span>
          </h3>
          <p className="grow">
            The plan is a chat: you tell an assistant the feel you want, in your own words, and it asks, proposes each
            change and waits for your OK. What you type would go to an AI provider, which may train on it.
          </p>
          <a href="/chat/" className={SECONDARY}>
            About the agentic mode
          </a>
        </section>
      </div>
      <p className="mt-8 font-bold">Either way your MIDI file stays on your computer.</p>
      <p className="mt-2 text-sm text-ink/75">
        This site loads its fonts from Google Fonts, which sees your IP address when it sends them. Our host may keep
        request logs, under its own policy.
      </p>
    </Page>
  );
}
