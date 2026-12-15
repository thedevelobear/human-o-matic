import type { Metadata } from "next";
import { Fredoka, Space_Grotesk, Space_Mono } from "next/font/google";
import { connection } from "next/server";
import type { ReactNode } from "react";

import "../styles/site.css";

// Served from the site's own files, which `next build` downloads from Google Fonts (ADR 0166). The
// subsets are only those preloaded.
const fredoka = Fredoka({ subsets: ["latin"], weight: ["600", "700"], variable: "--font-fredoka" });
const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-space-grotesk",
});
const spaceMono = Space_Mono({ subsets: ["latin"], weight: ["400", "700"], variable: "--font-space-mono" });

export const metadata: Metadata = { title: "human-o-matic" };

export default async function Layout({ children }: { children: ReactNode }) {
  // Every page, the not-found page too, is rendered for its request, so that Next.js can put the
  // request's nonce on its scripts (proxy.ts).
  await connection();
  return (
    <html lang="en" className={`${fredoka.variable} ${spaceGrotesk.variable} ${spaceMono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
