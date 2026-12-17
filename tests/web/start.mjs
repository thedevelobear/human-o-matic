// The Next.js app as `next start` serves it, on a port of its own, for the tests that read what it
// sends. `build_site.py build` and then `pnpm run build` in `site/` run first.

import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

export const app = new URL("../../site/", import.meta.url);

/** The app started with `env` over this process's: its origin, what it has written to its console
 * so far, and how to end it. */
export async function startApp(env = {}) {
  const next = fileURLToPath(new URL("node_modules/next/dist/bin/next", app));
  const server = spawn(process.execPath, [next, "start", "-H", "127.0.0.1", "-p", "0"], {
    cwd: fileURLToPath(app),
    env: { ...process.env, NEXT_TELEMETRY_DISABLED: "1", ...env },
  });
  let said = "";
  const origin = await new Promise((resolve, reject) => {
    const hear = (data) => {
      said += data;
      const [url] = said.match(/http:\/\/127\.0\.0\.1:\d+/) ?? [];
      if (url && said.includes("Ready")) {
        resolve(url);
      }
    };
    server.stdout.on("data", hear);
    server.stderr.on("data", hear);
    server.on("exit", () =>
      reject(new Error(`the app didn't start: run \`pnpm install\` and \`pnpm run build\` in site/ first\n${said}`)),
    );
  });
  return { origin, said: () => said, stop: () => server.kill() };
}
