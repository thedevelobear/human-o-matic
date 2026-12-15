import Head from "next/head";
import type { ReactNode } from "react";

import { Mascot } from "./Mascot";

/** A page of the site: its title, the manual page's header, and what it holds. Its links are plain
 * `<a>`s, so each mode starts as a document of its own. */
export function Page({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="w-full max-w-4xl mx-auto px-4 sm:px-6 pt-6 sm:pt-8 pb-12">
      <Head>
        <title>{title}</title>
      </Head>
      <header className="flex items-center gap-3.5 mb-10">
        <div className="relative w-14 h-16 sm:w-16 sm:h-[72px] rounded-t-full rounded-b-xl iridescent-mesh border-2 border-ink shadow-[3px_3px_0px_#141218] flex items-center justify-center overflow-hidden shrink-0">
          <div className="absolute -top-1 -right-1 w-8 h-8 rounded-full bg-cream/35 blur-[1px]" />
          <Mascot className="w-12 h-12 animate-bob relative z-10" />
        </div>
        <div>
          <h1 className="wordmark font-display text-3xl sm:text-4xl font-bold tracking-tight leading-none">human-o-matic</h1>
          <p className="text-xs sm:text-sm font-mono text-ink/75 mt-1">Organic groove &amp; timing engine for robotic drum tracks</p>
        </div>
      </header>
      <main>{children}</main>
    </div>
  );
}

/** A heading of a page, under the header's name. */
export const HEADING = "font-display text-2xl sm:text-3xl font-bold tracking-tight";
/** A card, the manual page's. */
export const CARD = "card bg-cream retro-box-lg rounded-2xl p-4 sm:p-6 relative";
/** A link drawn as the manual page's main button, and as its secondary one. */
export const MAIN = "retro-btn iridescent-pill font-display font-bold text-base sm:text-lg px-6 py-2.5 rounded-2xl inline-block";
export const SECONDARY = "retro-btn bg-parchment hover:bg-white font-bold text-sm sm:text-base px-5 py-2.5 rounded-xl inline-block";
