import type { ReactNode } from "react";

import { Mascot } from "./Mascot";

/** The site's name, beside the mascot, at the top of every page. */
export function Brand() {
  return (
    <div className="flex items-center gap-3.5">
      <div className="relative w-14 h-16 sm:w-16 sm:h-[72px] rounded-t-full rounded-b-xl iridescent-mesh border-2 border-ink shadow-[3px_3px_0px_#141218] flex items-center justify-center overflow-hidden shrink-0">
        <div className="absolute -top-1 -right-1 w-8 h-8 rounded-full bg-cream/35 blur-[1px]" />
        <Mascot className="w-12 h-12 animate-bob relative z-10" />
      </div>
      <div>
        <h1 className="wordmark font-display text-3xl sm:text-4xl font-bold tracking-tight leading-none sm:leading-10">human-o-matic</h1>
        <p className="text-xs sm:text-sm font-mono text-ink/75 mt-1">Organic groove &amp; timing engine for robotic drum tracks</p>
      </div>
    </div>
  );
}

/** A page of the site but the manual one. Its links are plain `<a>`s, so each mode starts as a
 * document of its own. */
export function Page({ children }: { children: ReactNode }) {
  return (
    <div className="w-full max-w-4xl mx-auto px-4 sm:px-6 pt-6 sm:pt-8 pb-12">
      <header className="mb-10">
        <Brand />
      </header>
      <main>{children}</main>
    </div>
  );
}

/** A heading of a page, under the header's name. */
export const HEADING = "font-display text-2xl sm:text-3xl font-bold tracking-tight";
/** A card. */
export const CARD = "card bg-cream retro-box-lg rounded-2xl p-4 sm:p-6 relative";
/** A main button, or a link drawn as one, and a secondary one. */
export const MAIN = "retro-btn iridescent-pill font-display font-bold text-base sm:text-lg px-6 py-2.5 rounded-2xl inline-flex items-center gap-2.5";
export const SECONDARY = "retro-btn bg-parchment hover:bg-white font-bold text-sm sm:text-base px-5 py-2.5 rounded-xl inline-flex items-center gap-2";
