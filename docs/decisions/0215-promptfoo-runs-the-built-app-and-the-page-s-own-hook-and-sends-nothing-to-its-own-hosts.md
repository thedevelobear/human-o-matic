# 0215. promptfoo runs the built app and the page's own hook on the real engine, and sends nothing to its own hosts

- **Status:** Proposed
- **Date:** 2026-12-26

- The eval suite is in `site/evals/`, run by hand with `pnpm run evals` in `site/`, with promptfoo 0.128.0, a dev dependency of the app. No CI job runs it against a model.
- **What runs in a case:** the built app, as `next start` serves it, with `CHAT_MODEL` the case's model and no store, so none of the site's limits; and the page's hook, `useAgent.ts`, by the app's React in a thread, on the engine under Pyodide, with a simulated user who types and applies as a person does. So the prompt, the tools, the route's checks and the page's rules are the site's, and nothing of them is written again for the suite.
- **The output** is the conversation, which the grader and promptfoo's viewer read. Every call, its arguments, its order and whether it ran are in the result's `metadata`, which the checks read.
- **Checks in code** hold whatever they can, six of them in every case. A rubric, for what they can't, is graded by `openai/gpt-5-mini`, on the free list and none of the candidates.
- **The figures** are the gateway's own, read from the end of each of its replies in the app's server: tokens, cost and time. The grader's cost isn't in them.
- **The model** is a setting of the run: `EVAL_MODELS`, IDs with commas between, in place of the config's candidates.
- **The key:** Node loads the app's local settings file into the runner, for the grader, and `next start` loads it itself. No code of the suite reads that file, and no result holds the key, which a test checks with a made-up one.
- **What a run writes** is in `site/evals/results/`, gitignored, promptfoo's own database too.
- **What a run sends:** promptfoo needs no account. Its telemetry, on by default, its check for updates, its sharing and its remote generation are off. With telemetry off it still sends one event that says so, with an ID of the computer's, so `offline.mjs` refuses every request of promptfoo's process to its own hosts.
- A dependency of promptfoo's, esbuild, has an install script. It is refused in `pnpm-workspace.yaml`, and esbuild works without it.
- `tests/web/evals.test.mjs` runs the suite in CI with stand-ins for the model, so with no key and no credit: an agent that keeps to the policy passes every case, and one that breaks each case's rule passes none.

**Why:** A provider that called the model itself would hold a second copy of the page's rules for what runs, what waits and what is sent, and would measure that copy. The whole of the app costs a few seconds a case.

**Consequences:** The app has to be built before a run, and again after a change of the prompt. promptfoo brings some 500 packages, which every install of `site/` downloads, CI's and the host's too.
