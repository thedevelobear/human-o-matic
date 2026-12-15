import { Head, Html, Main, NextScript } from "next/document";

const FONTS =
  "https://fonts.googleapis.com/css2?family=Fredoka:wght@600;700&family=Space+Grotesk:wght@500;600;700&family=Space+Mono:ital,wght@0,400;0,700;1,400&display=swap";

export default function Document() {
  return (
    <Html lang="en">
      <Head>
        <link rel="icon" href="/manual/favicon.svg" type="image/svg+xml" />
        <link rel="stylesheet" href={FONTS} />
      </Head>
      <body>
        <Main />
        <NextScript />
      </body>
    </Html>
  );
}
