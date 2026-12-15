import type { NextConfig } from "next";

/** The policy of the files served as they are, the manual page's and its engine's as Netlify's
 * `_headers` gives it (tools/build_site.py). The app's pages get theirs, with a nonce, from proxy.ts
 * (ADR 0163). */
const csp = [
  "default-src 'none'",
  "script-src 'self' 'wasm-unsafe-eval'",
  "worker-src 'self'",
  "connect-src 'self'",
  "style-src 'self' https://fonts.googleapis.com",
  "img-src 'self'",
  "font-src 'self' https://fonts.gstatic.com",
  "form-action 'self'",
  "base-uri 'none'",
  "frame-ancestors 'none'",
].join("; ");

const everyPath = {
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
  // With either on, `next dev` writes an AGENTS.md of its own here.
  agentRules: false,
  experimental: { agentUpgrade: false },
  headers: async () =>
    [
      { source: "/:path*", set: everyPath },
      { source: "/manual/:path*", set: { "Content-Security-Policy": csp } },
      { source: "/_next/static/:path*", set: { "Content-Security-Policy": csp } },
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
