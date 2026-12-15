// The Next.js app as `next start` serves it (the M9 plan's PR 1): the headers of every page and of
// each of the manual page's and engine's files, those files being the repository's and the build's,
// and the mode chooser loading nothing of the engine. The build and `pnpm run build` in `site/` run
// first.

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

test("every page of the app gets the same headers, its script-src without 'unsafe-inline'", async () => {
  for (const [path, found] of [["/", 200], ["/chat/", 200], ["/nothing-here/", 404]]) {
    const { status, headers } = await served(path);
    assert.equal(status, found, path);
    holds(headers, expected("/index.html"), path);
    assert.doesNotMatch(Object.fromEntries(headers)["content-security-policy"], /'unsafe-inline'|'unsafe-eval'/);
  }
});

test("no page of the app holds an inline script, style or handler, which its CSP would refuse", async () => {
  const folder = new URL(".next/server/pages/", app);
  const pages = (await filesOf(folder)).filter((file) => file.endsWith(".html"));

  assert.ok(["index.html", "chat.html", "404.html"].every((file) => pages.includes(file)), pages);
  for (const file of ["index.html", "chat.html", "404.html"]) {
    const html = await readFile(new URL(file, folder), "utf8");
    const inline = [...html.matchAll(/<script(?![^>]*\ssrc=)([^>]*)>/g)].map(([, attributes]) => attributes);
    assert.deepEqual(inline, [' id="__NEXT_DATA__" type="application/json"'], file);
    assert.doesNotMatch(html, /<style|\sstyle=|\son\w+=/, file);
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
