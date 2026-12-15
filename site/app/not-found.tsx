import type { Metadata } from "next";

import { CARD, HEADING, MAIN, Page } from "../components/Page";

export const metadata: Metadata = { title: "Not found, human-o-matic" };

/** In place of Next.js's own, whose inline styles the CSP refuses. */
export default function NotFound() {
  return (
    <Page>
      <section aria-labelledby="missing" className={CARD}>
        <h2 id="missing" className={`${HEADING} mb-6`}>
          There is no page here
        </h2>
        <a href="/" className={MAIN}>
          Choose a mode
        </a>
      </section>
    </Page>
  );
}
