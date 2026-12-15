import type { NextConfig } from "next";

/** The policy of the files served as they are: the app's built ones, and the engine's, whose worker
 * runs under its own file's policy and compiles Pyodide's WebAssembly. The app's pages get theirs,
 * with a nonce, from proxy.ts (ADR 0163). */
const csp = [
  "default-src 'none'",
  "script-src 'self' 'wasm-unsafe-eval'",
  "connect-src 'self'",
  "style-src 'self'",
  "img-src 'self'",
  "font-src 'self'",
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
  trailingSlash: true,
  poweredByHeader: false,
  // With either on, `next dev` writes an AGENTS.md of its own here.
  agentRules: false,
  experimental: { agentUpgrade: false },
  headers: async () =>
    [
      { source: "/:path*", set: everyPath },
      { source: "/engine/:path*", set: { "Content-Security-Policy": csp } },
      { source: "/_next/static/:path*", set: { "Content-Security-Policy": csp } },
      { source: "/engine/pyodide/:path*", set: immutable },
      { source: "/engine/wheels/:path*", set: immutable },
      { source: "/engine/:path*.wasm", set: { "Content-Type": "application/wasm" } },
    ].map(({ source, set }) => ({
      source,
      headers: Object.entries(set).map(([key, value]) => ({ key, value })),
    })),
};

export default config;
