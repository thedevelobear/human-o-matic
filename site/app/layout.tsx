import type { Metadata } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";

import "../styles/site.css";

const FONTS =
  "https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&family=Space+Grotesk:wght@500;600;700&family=Space+Mono:ital,wght@0,400;0,700;1,400&display=swap";

export const metadata: Metadata = {
  title: "human-o-matic",
  icons: { icon: { url: "/manual/favicon.svg", type: "image/svg+xml" } },
};

export default async function Layout({ children }: { children: ReactNode }) {
  // Every page, the not-found page too, is rendered for its request, so that Next.js can put the
  // request's nonce on its scripts (proxy.ts).
  await connection();
  return (
    <html lang="en">
      <head>
        <link rel="stylesheet" href={FONTS} />
      </head>
      <body>{children}</body>
    </html>
  );
}
