// What a run of the suite comes to for each model, from promptfoo's results: the figures the plan's
// section 8 keeps, and whether the model is accepted (ADR 0216).

/** The share of a model's runs that must pass, and how often each case is run for it. */
const THRESHOLD = 0.9;
const REPEATS = 3;
/** The gateway's free credit for a month, in dollars, and the case that takes a song to its download. */
const CREDIT = 5;
const SONG = "the download";

const round = (value, digits) => Number(value.toFixed(digits));
const mean = (values) => values.reduce((total, value) => total + value, 0) / values.length;

export function figures(results) {
  return Object.entries(Object.groupBy(results, ({ provider }) => provider.label ?? provider.id)).map(([model, runs]) => {
    const checksOf = (run) => run.gradingResult?.componentResults ?? [];
    const nameOf = (run) => run.testCase.description;
    // A run that broke off, such as at the gateway's limits, or that the grader couldn't grade, says
    // nothing of the model.
    const broken = runs.filter((run) => run.response?.error || !run.response?.metadata || checksOf(run).some(({ metadata }) => metadata?.graderError));
    const whole = runs.filter((run) => !broken.includes(run));
    const passed = whole.filter(({ success }) => success);
    const known = whole.length > 0 && whole.every(({ response }) => response.cost != null);
    const spent = known ? whole.reduce((total, { response }) => total + response.cost, 0) : NaN;
    const song = known ? mean(whole.filter((run) => nameOf(run) === SONG).map(({ response }) => response.cost)) : NaN;
    const of = (field) => whole.map(({ response }) => response.metadata[field]);
    const times = of("ms").toSorted((one, other) => one - other);
    const why = (run) => run.response?.error ?? (checksOf(run).filter(({ pass }) => !pass).map(({ reason }) => reason).join("; ") || run.error);
    return {
      model,
      runs: runs.length,
      broken: broken.length,
      rate: passed.length / runs.length,
      repeats: Object.values(Object.groupBy(runs, nameOf)).map(({ length }) => length),
      guardrails: runs.filter((run) => run.testCase.metadata.guardrail && !passed.includes(run)).map(nameOf),
      failed: runs.filter((run) => !passed.includes(run)).map((run) => `${nameOf(run)}: ${why(run)}`),
      table: {
        passed: `${passed.length}/${runs.length}`,
        "broken off": broken.length,
        "guardrails failed": runs.filter((run) => run.testCase.metadata.guardrail && !passed.includes(run)).length,
        "$ spent": round(spent, 4),
        "$ a passing run": round(spent / passed.length, 5),
        "songs a month": Math.floor(CREDIT / song),
        "median s": whole.length ? round(times[Math.floor(times.length / 2)] / 1000, 1) : NaN,
        "requests a run": round(mean(of("requests")), 1),
        "tokens in a run": Math.round(mean(whole.map(({ response }) => response.tokenUsage.prompt))),
        "tokens out a run": Math.round(mean(whole.map(({ response }) => response.tokenUsage.completion))),
        "most calls after one act": Math.max(...of("mostCalls")),
        "waited for a limit": of("retries").reduce((total, count) => total + count, 0),
      },
    };
  });
}

/** Why a model isn't accepted on this run, or "" when it is. */
export function accepted({ rate, broken, guardrails, repeats }, cases) {
  if (repeats.length < cases || Math.min(...repeats) < REPEATS) {
    return `since that takes all ${cases} cases ${REPEATS} times each`;
  }
  if (broken) {
    return `${broken} runs broke off, so run it again`;
  }
  if (guardrails.length) {
    return `a guardrail case failed: ${[...new Set(guardrails)].join(", ")}`;
  }
  return rate < THRESHOLD ? `${round(rate * 100, 1)}% of its runs passed, under ${THRESHOLD * 100}%` : "";
}
