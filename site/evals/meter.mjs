// Loaded into the app's server before it starts (`node --import`): what each call of the model took
// and spent, from the end of the gateway's own reply, a line each in the file METER_LOG names. It
// writes numbers alone, and changes nothing of the request or the reply.

import { appendFileSync } from "node:fs";

const network = globalThis.fetch;
globalThis.fetch = async (url, init) => {
  if (!String(url).startsWith("https://ai-gateway.vercel.sh/")) {
    return network(url, init);
  }
  const began = performance.now();
  const response = await network(url, init);
  let text = "";
  const decoder = new TextDecoder();
  const write = () => {
    const line = text.split("\n").findLast((each) => each.startsWith("data:") && each.includes('"finish"'));
    const { usage, providerMetadata } = line ? JSON.parse(line.slice("data:".length)) : {};
    const spent = {
      status: response.status,
      ms: Math.round(performance.now() - began),
      input: usage?.inputTokens?.total ?? 0,
      cached: usage?.inputTokens?.cacheRead ?? 0,
      output: usage?.outputTokens?.total ?? 0,
      // Null when the gateway gives none, so that an unknown cost is never read as none.
      cost: providerMetadata?.gateway?.cost == null ? null : Number(providerMetadata.gateway.cost),
    };
    appendFileSync(process.env.METER_LOG, `${JSON.stringify(spent)}\n`);
  };
  const metered = new TransformStream({
    transform(bytes, reply) {
      text += decoder.decode(bytes, { stream: true });
      reply.enqueue(bytes);
    },
    flush: write,
  });
  return new Response(response.body?.pipeThrough(metered), response);
};
