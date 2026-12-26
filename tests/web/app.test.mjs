// The Next.js app as `next start` serves it: the headers of every page and of each of the engine's
// files, those files being the build's, a nonce on every script of a page, and nothing of the engine
// on the mode chooser; and the manual page's markup before its script runs, which is React's of
// `site/components/manual/` with no file open. `build_site.py build` and then `pnpm run build` in
// `site/` run first.

import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import { get } from "node:http";
import { join, relative } from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

import { app, startApp } from "./start.mjs";

const engine = new URL("public/engine/", app);

let server;
let origin;

before(async () => {
  server = await startApp();
  origin = server.origin;
});

after(() => server.stop());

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

/** What every path is sent with, written out, not imported, so a change to the app's shows here. */
const EVERY_PATH = {
  "x-content-type-options": "nosniff",
  "referrer-policy": "no-referrer",
  "cross-origin-opener-policy": "same-origin",
  "cross-origin-resource-policy": "same-origin",
  "permissions-policy": "camera=(), microphone=(), geolocation=()",
  "strict-transport-security": "max-age=31536000",
};
/** The policy of the files served as they are, the engine's worker among them, and a page's. */
const FILES_CSP =
  "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; style-src 'self'; " +
  "img-src 'self'; font-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'";
const pageCsp = (nonce) =>
  `default-src 'none'; script-src 'self' 'nonce-${nonce}'; worker-src 'self'; connect-src 'self'; ` +
  "style-src 'self'; img-src 'self'; font-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'";

/** Hold a reply to `wanted`'s headers and every path's, no header sent twice. Gives them all. */
function holds(headers, wanted, path) {
  const names = headers.map(([name]) => name);
  assert.deepEqual(names.filter((name, at) => names.indexOf(name) !== at), [], `${path}: a header sent twice`);
  const sent = Object.fromEntries(headers);
  for (const [name, value] of Object.entries({ ...EVERY_PATH, ...wanted })) {
    assert.equal(sent[name], value, `${path}: ${name}`);
  }
  return sent;
}

test("the app serves the engine's files as built, with their policy, types and caching", async () => {
  const files = await filesOf(engine);

  for (const file of ["pyodide/314.0.7/pyodide.asm.wasm", "engine.json", "engine.js", "worker.js", "app.zip"]) {
    assert.ok(files.includes(file), file);
  }
  for (const file of files) {
    const { status, headers, body } = await served(`/engine/${file}`);
    const sent = holds(headers, { "content-security-policy": FILES_CSP }, file);
    const immutable = sent["cache-control"] === "public, max-age=31536000, immutable";

    assert.equal(status, 200, file);
    assert.ok(body.equals(await readFile(new URL(file, engine))), `${file} is served as it is`);
    assert.equal(immutable, /^(pyodide\/314\.0\.7|wheels)\//.test(file), `${file}: caching`);
    assert.equal(sent["content-type"] === "application/wasm", file.endsWith(".wasm"), `${file}: type`);
    if (file.endsWith(".js")) {
      assert.match(sent["content-type"], /javascript/, file);
    }
  }
});

/** The app's pages, the not-found page among them, each with the status it is sent with. */
const PAGES = [["/", 200], ["/manual/", 200], ["/chat/", 200], ["/nothing-here/", 404]];

test("each page of the app has every header, its CSP with a nonce of the request's own", async () => {
  for (const [path, found] of PAGES) {
    const nonces = [];
    for (const { status, headers } of [await served(path), await served(path)]) {
      const [, nonce] = Object.fromEntries(headers)["content-security-policy"].match(/'nonce-([\w+/=]{22,})'/);
      const sent = holds(headers, { "content-security-policy": pageCsp(nonce) }, path);
      nonces.push(nonce);

      assert.equal(status, found, path);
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

const VOID = ["area", "base", "br", "col", "hr", "img", "input", "link", "meta", "source", "wbr"];

/** A page's elements but its scripts, from React's HTML, whose every attribute is in double quotes
 * with `<` and `>` escaped: each one's tag, attributes and ancestors. */
function elementsOf(html) {
  const found = [];
  const open = [];
  const tags = /<(\/?)([a-z][\w-]*)((?:\s[\w:-]+(?:="[^"]*")?)*)\s*(\/?)>/gi;
  for (const [, end, tag, attributes, closed] of html.replace(/<script\b.*?<\/script>/gs, "").matchAll(tags)) {
    if (end) {
      assert.equal(open.pop().tag, tag, "the elements nest");
      continue;
    }
    const given = [...attributes.matchAll(/([\w:-]+)(?:="([^"]*)")?/g)].map(([, name, value]) => [name, value ?? ""]);
    const element = { tag, at: Object.fromEntries(given), within: [...open] };
    found.push(element);
    if (!closed && !VOID.includes(tag)) {
      open.push(element);
    }
  }
  return found;
}

const isIn = (id) => (element) => element.within.some(({ at }) => at.id === id);

async function manual() {
  const html = (await served("/manual/")).body.toString();
  const elements = elementsOf(html);
  return { html, elements, byId: Object.fromEntries(elements.map((each) => [each.at.id, each])) };
}

test("each page has lang, a label on every input, alt text on every image and hides its drawings", async () => {
  for (const [path] of PAGES) {
    const elements = elementsOf((await served(path)).body.toString());
    const labels = elements.filter(({ tag }) => tag === "label").map(({ at }) => at.for);
    const inputs = elements.filter(({ tag }) => ["input", "select", "textarea", "progress"].includes(tag));
    const named = ({ at, within }) =>
      labels.includes(at.id) || at["aria-label"] || at["aria-labelledby"] || within.some(({ tag }) => tag === "label");

    assert.deepEqual(elements.filter(({ tag }) => tag === "html").map(({ at }) => at.lang), ["en"], path);
    assert.deepEqual(inputs.filter((input) => !named(input)), [], path);
    assert.deepEqual(elements.filter(({ tag, at }) => tag === "img" && !at.alt), [], path);
    const drawings = elements.filter(({ tag }) => tag === "svg");
    assert.ok(drawings.length, path);
    const hidden = ({ at, within }) => [{ at }, ...within].some((each) => each.at["aria-hidden"] === "true");
    assert.deepEqual(drawings.filter((drawing) => !hidden(drawing)), [], path);
  }
  const { elements } = await manual();
  assert.equal(elements.filter(({ tag, at }) => tag === "input" && at.type === "file").length, 3);
  // The owner's mascot, on the loading view and in the top bar.
  const mascots = elements.filter(({ tag, at }) => tag === "svg" && at.class?.includes("animate-bob"));
  assert.deepEqual(mascots.map((each) => [isIn("loading")(each), isIn("app")(each)]), [[true, false], [false, true]]);
});

test("each page loads only the site's own files and names no other origin to load from", async () => {
  for (const [path] of PAGES) {
    const { body } = await served(path);
    const html = body.toString();
    const loaded = [...html.matchAll(/<(?:script|link|img|source|iframe)\b[^>]*?\s(?:src|href)="([^"]*)"/g)];
    const styles = loaded.map(([, url]) => url).filter((url) => url.endsWith(".css"));

    assert.ok(loaded.length > 3 && styles.length, path);
    assert.deepEqual(loaded.filter(([, url]) => !/^\/(?!\/)/.test(url)), [], path);
    for (const url of styles) {
      const css = (await served(url)).body.toString();
      // Each is a file of the site's: `img-src` and `font-src` refuse a `data:` URL.
      assert.deepEqual([...css.matchAll(/url\(["']?(?!\.{1,2}\/|\/(?!\/))[^)]*\)/g)].map(([found]) => found), [], url);
    }
  }
});

test("the manual page shows the loading view alone until the engine is ready", async () => {
  const { elements, byId } = await manual();
  const steps = elements.filter(({ at }) => "data-step" in at);

  assert.ok(!("hidden" in byId.loading.at));
  assert.ok("hidden" in byId.app.at && "inert" in byId.app.at);
  // The bar starts empty until the engine's first step says how far it is.
  assert.deepEqual([byId.engine.tag, byId.engine.at.value], ["progress", "0"]);
  assert.ok(isIn("loading")(byId.engine) && isIn("loading")(byId["loading-mode"]) && !isIn("app")(byId.engine));
  const inside = [
    ...["tabs", "steps", "status", "problem", "reperform", "remap", "guitarpro", "delete-box", "toast", "change-mode"],
    ...["applied-dialog", "more-dialog", "delete-dialog", "mode-dialog"],
    ...steps.map(({ at }) => at["data-step"]),
  ];
  for (const id of inside) {
    assert.ok(isIn("app")(byId[id]), id);
  }
});

test("the manual page has three tabs, Remap's with a file and its kits, and Guitar Pro's with its own file and its other form", async () => {
  // Re-perform, whose panel holds the seven steps, Remap and Guitar Pro, as the ARIA tabs pattern
  // marks them (ADRs 0131 and 0189).
  const { elements, byId } = await manual();
  const tabs = elements.filter(({ at }) => at.role === "tab").map(({ at }) => at);
  const steps = elements.filter(({ at }) => "data-step" in at).map(({ at }) => at["data-step"]);
  const controls = (panel) =>
    elements.filter((each) => ["input", "select", "textarea"].includes(each.tag) && isIn(panel)(each)).map(({ at }) => at.id);

  assert.equal(byId.tabs.at.role, "tablist");
  assert.deepEqual(
    tabs.map((tab) => [tab.id, tab["aria-controls"], tab["aria-selected"], tab.tabindex]),
    [
      ["reperform-tab", "reperform", "true", "0"],
      ["remap-tab", "remap", "false", "-1"],
      ["guitarpro-tab", "guitarpro", "false", "-1"],
    ],
  );
  for (const panel of ["reperform", "remap", "guitarpro"]) {
    assert.deepEqual([byId[panel].at.role, byId[panel].at["aria-labelledby"]], ["tabpanel", `${panel}-tab`]);
  }
  assert.ok("hidden" in byId.remap.at && "hidden" in byId.guitarpro.at && !("hidden" in byId.reperform.at));
  assert.deepEqual(steps, ["file", "kits", "check", "drummer", "sections", "review", "download"]);
  assert.deepEqual(steps.filter((step) => !isIn("reperform")(byId[step])), []);
  assert.deepEqual(controls("remap"), ["remap-midi", "remap-from", "remap-to"]);
  assert.ok(isIn("remap")(byId["remap-requests"]));
  // A switch between its two forms, the first shown. Its tracks and their questions come with a file,
  // and the other form's rows each with "+ Add instrument".
  assert.deepEqual(controls("guitarpro"), ["gp-direction-0", "gp-direction-1", "gp-score", "to-gp-bpm"]);
  assert.ok("checked" in byId["gp-direction-0"].at && !("checked" in byId["gp-direction-1"].at));
  assert.ok("hidden" in byId["to-gp"].at && !("hidden" in byId["to-midi"].at));
  assert.equal(byId["gp-score"].at.accept, ".gp");
  assert.ok("disabled" in byId["gp-run"].at && "hidden" in byId["gp-get"].at);
  assert.ok("disabled" in byId["to-gp-run"].at && "hidden" in byId["to-gp-get"].at);
  assert.ok(isIn("to-gp")(byId["to-gp-add"]) && !("disabled" in byId["to-gp-add"].at));
});

test("the manual page's notice speaks of no feedback and no reader of the address, and has no placeholder", async () => {
  // The site takes no feedback (ADR 0161), and its fonts are its own files (ADR 0166).
  for (const path of ["/manual/", "/"]) {
    const html = (await served(path)).body.toString();
    assert.match(html, path === "/" ? /Your file and your answers stay on your computer/ : /Your MIDI file stays on your computer/);
    assert.doesNotMatch(html, /feedback|netlify|akismet|google|\bIP\b|\[TO FILL IN/i, path);
  }
});

test("the manual page's own files are within 300 KB compressed, React and the fonts it preloads included", async () => {
  // A browser of today skips a script marked noModule. The rest of the engine is Pyodide's.
  const html = (await served("/manual/")).body.toString();
  const old = [...html.matchAll(/<script\b[^>]*\bnomodule\b[^>]*>/gi)].flatMap(([tag]) => tag.match(/(?<=src=")[^"]*/) ?? []);
  const named = html.match(/\/(?:_next\/static|icon\.svg)[^"\\]*/g);
  const own = new Set(["/manual/", "/engine/worker.js", "/engine/engine.js", ...named.filter((url) => !old.includes(url))]);
  const bodies = await Promise.all([...own].map(async (url) => (await served(url)).body));
  const compressed = bodies.reduce((sum, body) => sum + gzipSync(body, { level: 9 }).length, 0);

  assert.ok([...own].some((url) => url.endsWith(".woff2")) && [...own].some((url) => url.endsWith(".css")));
  assert.ok(compressed > 100_000 && compressed <= 300_000, `${compressed} bytes`);
});

test("a path under /engine/ that names no file is the 404 page, whole without its scripts and never cached", async () => {
  // It has the files' policy, with no nonce, so its inline scripts, which start React, are refused.
  for (const path of ["/engine/nothing-here/", "/engine/nothing.js", "/engine/wheels/nothing.whl"]) {
    const { status, headers, body } = await served(path);
    const shown = body.toString().replace(/<script\b.*?<\/script>/gs, "");

    assert.equal(status, 404, path);
    const sent = holds(headers, { "content-security-policy": FILES_CSP }, path);
    assert.match(sent["cache-control"], /no-store/, path);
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

test("the agentic mode says where what is typed goes, and its log is announced by a line of its own", async () => {
  // The log is silent, so a reply isn't read out word by word: the polite line has it once it is whole.
  const html = (await served("/chat/")).body.toString();
  const elements = elementsOf(html);
  const log = elements.find(({ at }) => at.role === "log");
  const files = elements.filter(({ tag, at }) => tag === "input" && at.type === "file");

  assert.deepEqual([log.at["aria-live"], log.at["aria-busy"], log.at["aria-label"]], ["off", "false", "Messages"]);
  // What scrolls is a region that the keyboard reaches.
  assert.ok(log.within.some(({ at }) => at.role === "region" && at["aria-label"] === "The conversation" && at.tabindex === "0"));
  assert.ok(elements.some(({ at }) => at["aria-live"] === "polite" && at.class === "sr-only"));
  assert.equal(files.length, 1);
  for (const path of ["/", "/chat/"]) {
    const text = (await served(path)).body.toString();
    assert.match(text, path === "/" ? /facts about your song, go to an AI provider, which may train on them/ : /use them to train its models/);
    assert.match(text, /MIDI file stays on your computer/);
    assert.doesNotMatch(text, /ready yet/i);
  }
});

test("`pnpm start` and `pnpm dev` listen on this computer alone, where the chat spends the owner's key", async () => {
  const { scripts } = JSON.parse(await readFile(new URL("package.json", app), "utf8"));

  for (const name of ["start", "dev"]) {
    assert.match(scripts[name], /next \w+ -H 127\.0\.0\.1$/, name);
  }
});

test("/manual and /chat lead to the pages of their modes", async () => {
  for (const path of ["/manual", "/chat"]) {
    const { status, headers } = await served(path);
    assert.deepEqual([status, Object.fromEntries(headers).location], [308, `${path}/`]);
  }
});
