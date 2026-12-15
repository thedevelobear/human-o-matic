import type { NextConfig } from "next";

const development = process.env.NODE_ENV === "development";

/** One policy for every path, the manual page's and its engine's as Netlify's `_headers` gives it
 * (tools/build_site.py): no inline script, which Next.js's Pages Router built by webpack doesn't
 * write (ADR 0163). `next dev` alone adds what its reloading needs. */
const csp = [
  "default-src 'none'",
  `script-src 'self' 'wasm-unsafe-eval'${development ? " 'unsafe-eval'" : ""}`,
  "worker-src 'self'",
  "connect-src 'self'",
  `style-src 'self' https://fonts.googleapis.com${development ? " 'unsafe-inline'" : ""}`,
  "img-src 'self'",
  "font-src 'self' https://fonts.gstatic.com",
  "form-action 'self'",
  "base-uri 'none'",
  "frame-ancestors 'none'",
].join("; ");

const everyPath = {
  "Content-Security-Policy": csp,
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "Cross-Origin-Opener-Policy": "same-origin",
  "Cross-Origin-Resource-Policy": "same-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Strict-Transport-Security": "max-age=31536000",
};
/** For the engine's folders whose paths name their versions. */
const immutable = { "Cache-Control": "public, max-age=31536000, immutable" };

const config: NextConfig = {
  // The manual page's own files name each other relative to /manual/, so its path ends in a slash.
  trailingSlash: true,
  poweredByHeader: false,
  // `next dev` would write an AGENTS.md of its own here.
  agentRules: false,
  headers: async () =>
    [
      { source: "/:path*", set: everyPath },
      { source: "/manual/pyodide/:path*", set: immutable },
      { source: "/manual/wheels/:path*", set: immutable },
      { source: "/manual/:path*.wasm", set: { "Content-Type": "application/wasm" } },
    ].map(({ source, set }) => ({
      source,
      headers: Object.entries(set).map(([key, value]) => ({ key, value })),
    })),
  rewrites: async () => [{ source: "/manual", destination: "/manual/index.html" }],
};

export default config;
