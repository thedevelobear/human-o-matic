// The Next.js app as `next start` serves it (the M9 plan's PR 1): the headers of every page and of
// each of the manual page's and engine's files, those files being the repository's and the build's,
// a nonce on every script of a page, and the mode chooser loading nothing of the engine. The build
// and `pnpm run build` in `site/` run first.

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { readFile, readdir } from "node:fs/promises";
import { get } from "node:http";
import { join, relative } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

const app = new URL("../../site/", import.meta.url);
const built = new URL("../../dist/site/", import.meta.url);
const page = new URL("../../src/human_o_matic/web/static/", import.meta.url);

let server;
let origin;

before(async () => {
  const next = fileURLToPath(new URL("node_modules/next/dist/bin/next", app));
  server = spawn(process.execPath, [next, "start", "-H", "127.0.0.1", "-p", "0"], {
    cwd: fileURLToPath(app),
    env: { ...process.env, NEXT_TELEMETRY_DISABLED: "1" },
  });
  let said = "";
  origin = await new Promise((resolve, reject) => {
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
});

after(() => server.kill());

/** A path's status, its body, and its headers as sent, each `[name, value]`, one twice if it is. */
function served(path) {
  return new Promise((resolve, reject) => {
    get(origin + path, (response) => {
      const chunks = [];
      response.on("data", (chunk) => chunks.push(chunk));
      response.on("end", () => {
        const { rawHeaders: raw, statusCode: status } = response;
        const headers = raw.flatMap((name, at) => (at % 2 ? [] : [[name.toLowerCase(), raw[at + 1]]]));
        resolve({ status, headers, body: Buffer.concat(chunks) });
      });
    }).on("error", reject);
  });
}

/** The paths of the files under `folder`, relative to it. */
async function filesOf(folder) {
  const entries = await readdir(folder, { recursive: true, withFileTypes: true });
  const root = fileURLToPath(folder);
  return entries.filter((entry) => entry.isFile()).map((entry) => relative(root, join(entry.parentPath, entry.name)));
}

const rules = (await readFile(new URL("_headers", built), "utf8"))
  .split(/\n(?=\/)/)
  .map((rule) => rule.trim().split(/\n\s*/))
  .map(([path, ...lines]) => [path, lines.map((line) => line.split(/: (.*)/s, 2))]);

/** The headers the build's `_headers` gives `path` on Netlify. */
function expected(path) {
  return rules
    .filter(([rule]) => rule === path || (rule.endsWith("/*") && path.startsWith(rule.slice(0, -1))))
    .flatMap(([, headers]) => headers);
}

/** Hold a reply to `expected`'s headers, each sent once and no header sent twice. */
function holds(headers, wanted, path) {
  const names = headers.map(([name]) => name);
  assert.deepEqual(names.filter((name, at) => names.indexOf(name) !== at), [], `${path}: a header sent twice`);
  const sent = Object.fromEntries(headers);
  for (const [name, value] of wanted) {
    assert.equal(sent[name.toLowerCase()], value, `${path}: ${name}`);
  }
}

test("the app serves the manual page and its engine as built, with the headers _headers gives them", async () => {
  const files = (await filesOf(built)).filter((file) => file !== "_headers");
  const own = await filesOf(page);

  assert.ok(files.includes("pyodide/314.0.7/pyodide.asm.wasm") && files.includes("engine.json"));
  assert.ok(expected("/engine.json").some(([name]) => name === "Content-Security-Policy"));
  for (const file of [...files, ""]) {
    const { status, headers, body } = await served(`/manual/${file}`);
    assert.equal(status, 200, file);
    holds(headers, expected(`/${file}`), file);
    const name = file || "index.html";
    const from = own.includes(name) ? page : built;
    assert.ok(body.equals(await readFile(new URL(name, from))), `${name} is served as it is`);
  }
  assert.deepEqual(own.filter((file) => !files.includes(file)), []);
});

/** The app's pages, the not-found page among them, each with the status it is sent with. */
const PAGES = [["/", 200], ["/chat/", 200], ["/nothing-here/", 404]];

test("each page of the app has the headers of _headers, its CSP with a nonce in place of the engine's needs", async () => {
  const [, policy] = expected("/index.html").find(([name]) => name === "Content-Security-Policy");
  const others = expected("/index.html").filter(([name]) => name !== "Content-Security-Policy");

  assert.doesNotMatch(policy, /unsafe-inline/);
  for (const [path, found] of PAGES) {
    const nonces = [];
    for (const { status, headers } of [await served(path), await served(path)]) {
      const sent = Object.fromEntries(headers);
      const csp = sent["content-security-policy"];
      const [, nonce] = csp.match(/'nonce-([\w+/=]{22,})'/);
      nonces.push(nonce);

      assert.equal(status, found, path);
      holds(headers, others, path);
      assert.equal(csp, policy.replace("'wasm-unsafe-eval'", `'nonce-${nonce}'`).replace("worker-src 'self'; ", ""), path);
      assert.match(sent["cache-control"], /no-store/, path);
    }
    assert.notEqual(nonces[0], nonces[1], `${path}: each request has a nonce of its own`);
  }
});

test("every script of a page carries the nonce its CSP names, and no page holds an inline style or handler", async () => {
  for (const [path] of PAGES) {
    const { headers, body } = await served(path);
    const html = body.toString();
    const [, nonce] = Object.fromEntries(headers)["content-security-policy"].match(/'nonce-([^']+)'/);
    const scripts = [...html.matchAll(/<script\b[^>]*>/g)].map(([tag]) => tag);

    assert.ok(scripts.some((tag) => !tag.includes(" src=")), `${path}: Next.js's inline scripts`);
    assert.deepEqual(scripts.filter((tag) => !tag.includes(` nonce="${nonce}"`)), [], path);
    assert.doesNotMatch(html.replace(/<script\b.*?<\/script>/gs, ""), /<style|\sstyle=|\son\w+=/, path);
  }
});

test("a path under /manual/ that names no file is the 404 page, whole without its scripts and never cached", async () => {
  // It has the files' policy, with no nonce, so its inline scripts, which start React, are refused.
  for (const path of ["/manual/nothing-here/", "/manual/js/nothing.js", "/manual/wheels/nothing.whl"]) {
    const { status, headers, body } = await served(path);
    const shown = body.toString().replace(/<script\b.*?<\/script>/gs, "");

    assert.equal(status, 404, path);
    holds(headers, expected("/index.html"), path);
    assert.match(Object.fromEntries(headers)["cache-control"], /no-store/, path);
    assert.match(shown, /<main>.*There is no page here.*<a href="\/"/, path);
  }
});

test("the mode chooser links both modes and loads nothing of the engine", async () => {
  const html = (await served("/")).body.toString();
  const links = [...html.matchAll(/<a href="([^"]*)"/g)].map(([, href]) => href);
  const loaded = [...html.matchAll(/(?:src|href)="(\/[^"]*)"/g)].map(([, url]) => url).filter((url) => !links.includes(url));
  const texts = await Promise.all(loaded.map(async (url) => (await served(url)).body.toString()));

  assert.deepEqual(links, ["/manual/", "/chat/"]);
  assert.ok(loaded.length > 3 && loaded.some((url) => url.endsWith(".js")));
  for (const [at, text] of [html, ...texts].entries()) {
    assert.doesNotMatch(text, /pyodide|engine\.json|engine\.js|\.whl|app\.zip|worker\.js/i, ["/", ...loaded][at]);
  }
});

test("/manual and /chat lead to the pages of their modes", async () => {
  for (const path of ["/manual", "/chat"]) {
    const { status, headers } = await served(path);
    assert.deepEqual([status, Object.fromEntries(headers).location], [308, `${path}/`]);
  }
});
