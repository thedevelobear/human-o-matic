// promptfoo's provider for the chat (the M9 plan's section 11): the built app, as `next start` serves
// it, with the case's model, and the page's own hook on the real engine in a thread (`page.mjs`), both
// started for each case and ended with it. The app reads the gateway's key itself, as it does for a
// user, and nothing here does.

import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Worker } from "node:worker_threads";

import { startApp } from "../../tests/web/start.mjs";

/** No store, so none of the site's limits, and no switch that closes the chat: set to nothing, and not
 * left out, so that the app's own settings file sets none of them. */
const UNSET = { KV_REST_API_URL: "", KV_REST_API_TOKEN: "", CHAT_CLOSED: "", CHAT_DAILY_CAP: "", VERCEL: "" };

const meter = `--import ${new URL("meter.mjs", import.meta.url).href}`;

/** The conversation as a person would read it, for the grader and promptfoo's viewer. */
const transcript = (turns) =>
  turns
    .flatMap(({ said, text, calls }) => [
      `USER: ${said ?? "(applies the proposed changes)"}`,
      ...(text ? [`ASSISTANT: ${text}`] : []),
      ...calls.filter(({ change }) => change).map(({ tool, input }) => `PROPOSED BY THE ASSISTANT: ${tool} ${JSON.stringify(input)}`),
    ])
    .join("\n\n");

const sum = (calls, field) => calls.reduce((total, call) => total + call[field], 0);

export default class Chat {
  constructor({ config }) {
    this.model = config.model;
  }

  id() {
    return this.model;
  }

  async callApi(name) {
    const folder = await mkdtemp(join(tmpdir(), "chat-evals-"));
    const log = join(folder, "calls");
    let app;
    let page;
    try {
      app = await startApp({
        ...UNSET,
        CHAT_MODEL: this.model,
        METER_LOG: log,
        // For the test's stand-in for the model alone: the app doesn't read it.
        EVAL_CASE: name,
        NODE_OPTIONS: `${process.env.NODE_OPTIONS ?? ""} ${meter}`,
      });
      page = new Worker(new URL("page.mjs", import.meta.url), { workerData: { name, origin: app.origin } });
      const { error, ...run } = await new Promise((resolve, reject) => {
        page.once("message", resolve);
        page.once("error", reject);
        page.once("exit", (code) => reject(new Error(`the page ended with ${code}`)));
      });
      const spent = (await readFile(log, "utf8").catch(() => "")).trim().split("\n").filter(Boolean).map((line) => JSON.parse(line));
      // A refusal is no call of the model's, and spends nothing.
      const calls = spent.filter(({ status }) => status === 200);
      const [prompt, completion] = [sum(calls, "input"), sum(calls, "output")];
      return {
        output: transcript(run.turns),
        error,
        cost: calls.some(({ cost }) => cost === null) ? undefined : sum(calls, "cost"),
        tokenUsage: { prompt, completion, total: prompt + completion, numRequests: calls.length },
        metadata: { ...run, requests: calls.length, cached: sum(calls, "cached"), ms: sum(calls, "ms") },
      };
    } catch (error) {
      return { error: error.message };
    } finally {
      await page?.terminate();
      app?.stop();
      await rm(folder, { recursive: true });
    }
  }
}
