// Runs the suite and prints each model's figures (the M9 plan's section 11, ADR 0216). `pnpm run evals`
// starts it with the app's settings, for the grader's key, and passes what follows it to promptfoo,
// such as `--repeat 3` or `--filter-pattern ramp`. EVAL_MODELS names the models, with commas, in place
// of the config's candidates. Everything it writes is in `results/`, which git ignores.

import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { CASES } from "./cases.mjs";
import { accepted, figures } from "./report.mjs";

const here = fileURLToPath(new URL(".", import.meta.url));
const results = process.env.EVAL_RESULTS ?? join(here, "results");
const output = join(results, `${new Date().toISOString().replaceAll(":", "-").slice(0, 19)}.json`);
mkdirSync(results, { recursive: true });

const cli = join(here, "../node_modules/promptfoo/dist/src/entrypoint.js");
const quiet = ["TELEMETRY", "UPDATE", "SHARING", "REMOTE_GENERATION"].map((what) => [`PROMPTFOO_DISABLE_${what}`, "1"]);
const { error } = spawnSync(
  process.execPath,
  ["--import", new URL("offline.mjs", import.meta.url).href, cli, "eval", "-c", join(here, "promptfooconfig.mjs"), "-o", output, "--no-table", ...process.argv.slice(2)],
  {
    stdio: "inherit",
    env: { ...process.env, ...Object.fromEntries(quiet), PROMPTFOO_CONFIG_DIR: join(results, "promptfoo"), PROMPTFOO_CACHE_ENABLED: "false" },
  },
);
if (error) {
  throw error;
}

const models = figures(JSON.parse(readFileSync(output, "utf8")).results.results);
console.table(Object.fromEntries(models.map(({ model, table }) => [model, table])));
for (const run of models) {
  const why = accepted(run, CASES.length);
  console.log(why ? `${run.model}: not accepted, ${why}` : `${run.model}: accepted`);
  run.failed.forEach((line) => console.log(`  ${line}`));
}
console.log(`\nResults: ${output}`);
