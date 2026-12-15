import { CARD, HEADING, MAIN, Page } from "../components/Page";

/** In place of Next.js's own, whose inline styles the CSP refuses. */
export default function NotFound() {
  return (
    <Page title="Not found, human-o-matic">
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
