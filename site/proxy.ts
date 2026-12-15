import { NextResponse, type NextRequest } from "next/server";

const development = process.env.NODE_ENV === "development";

/** The CSP of the app's pages, with a nonce of the request's own for the inline scripts Next.js
 * writes into each: Next.js reads it from the request's header as it renders (ADR 0163). The files
 * that are served as they are get theirs from next.config.ts. `next dev` alone adds what its
 * reloading needs. */
export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = [
    "default-src 'none'",
    `script-src 'self' 'nonce-${nonce}'${development ? " 'unsafe-eval'" : ""}`,
    "connect-src 'self'",
    `style-src 'self' https://fonts.googleapis.com${development ? " 'unsafe-inline'" : ""}`,
    "img-src 'self'",
    "font-src 'self' https://fonts.gstatic.com",
    "form-action 'self'",
    "base-uri 'none'",
    "frame-ancestors 'none'",
  ].join("; ");

  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

/** Every path but the files served as they are. */
export const config = { matcher: "/((?!_next/static/|manual/|manual$).*)" };
