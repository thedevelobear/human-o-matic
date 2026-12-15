import type { Metadata } from "next";

import { CARD, HEADING, MAIN, Page, SECONDARY } from "../../components/Page";

export const metadata: Metadata = { title: "Agentic mode, human-o-matic" };

/** The agentic mode's place, until the chat is built (the M9 plan's PR 3). */
export default function Chat() {
  return (
    <Page>
      <section aria-labelledby="agentic" className={CARD}>
        <h2 id="agentic" className={`${HEADING} mb-4`}>
          The agentic mode isn&apos;t ready yet
        </h2>
        <p className="mb-6">
          It is planned as a chat with an assistant that shapes the feel of your drums, each change after your OK.
          Until it is here, the manual mode does all of it with questions, choices and sliders.
        </p>
        <div className="flex flex-wrap gap-3">
          <a href="/manual/" className={MAIN}>
            Work manually
          </a>
          <a href="/" className={SECONDARY}>
            Change mode
          </a>
        </div>
      </section>
    </Page>
  );
}
