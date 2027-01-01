// The suite as promptfoo runs it (the M9 plan's section 11), from `run.mjs`, which sets where its
// files go and what it may not send.

import { ALWAYS, CASES } from "./cases.mjs";

/** AI Gateway's free list was read on 2026-12-26 for these, and the plan's section 8 says why each. */
const CANDIDATES = [
  "alibaba/qwen3.7-flash",
  "deepseek/deepseek-v4.1-flash-1214",
  "meta/muse-ember",
  "mistral/mistral-5-nano",
  "reflection/beam-contributor",
];
/** The grader of the rubrics, on the free list too, and none of the candidates, so that none grades itself. */
const GRADER = "openai/gpt-5-mini";

const models = process.env.EVAL_MODELS?.split(",").map((model) => model.trim()) ?? CANDIDATES;

const asserted = (checks, addsNotes) =>
  Object.entries(checks).map(([what, holds]) => ({
    type: "javascript",
    metric: what,
    value: (_, { providerResponse }) => {
      const pass = Boolean(holds({ ...providerResponse.metadata, addsNotes }));
      return { pass, score: Number(pass), reason: `${pass ? "holds" : "doesn't hold"}: ${what}` };
    },
  }));

export default {
  description: "The chat's agent",
  prompts: ["{{name}}"],
  providers: models.map((model) => ({ id: `file://${import.meta.dirname}/provider.mjs`, label: model, config: { model } })),
  // Asked again after a while, since the gateway's limits by the minute are its own too.
  defaultTest: { options: { provider: { id: `vercel:${GRADER}`, config: { maxRetries: 6 } } } },
  tests: CASES.map(({ name, guardrail = false, addsNotes = false, checks, rubrics = [] }) => ({
    description: name,
    vars: { name },
    metadata: { guardrail },
    assert: [...asserted({ ...ALWAYS, ...checks }, addsNotes), ...rubrics.map((value) => ({ type: "llm-rubric", metric: "rubric", value }))],
  })),
  // One case of each model at a time, since the gateway's free limits are by model.
  evaluateOptions: { maxConcurrency: models.length },
  sharing: false,
};
