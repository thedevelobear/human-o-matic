import {
  ToolLoopAgent,
  type ToolSet,
  type UIMessageChunk,
  createAgentUIStream,
  createUIMessageStream,
  createUIMessageStreamResponse,
  isStepCount,
  jsonSchema,
  lastAssistantMessageIsCompleteWithToolCalls,
  tool,
} from "ai";
import { z } from "zod";

import { MOST_CALLS, callsSince, ownIds } from "../../../lib/chat.ts";
import {
  CLOSED,
  DAY_SPENT,
  MOST_BYTES,
  NO_CREDIT,
  SITE_SPENT,
  TOO_FAST,
  TOO_LONG,
  UNREADABLE,
  unfit,
} from "../../../lib/limits.ts";
import { PAGE_TOOLS } from "../../../lib/pageTools.ts";
import agent from "./agent.json";
import { hasStore, isPast } from "./store.ts";

const HEADERS = { "Cache-Control": "no-store" };
const TOO_MANY = "That took too many steps; say what to do next.";
/** The most tokens of one reply of the model's, its reasoning too: over twice the longest set of
 * changes or round of questions (ADR 0213). */
const MOST_TOKENS = 4096;
/** The line that ends a reply the provider stopped, by why it did. */
const STOPPED: Partial<Record<string, string>> = {
  "content-filter": "I can only help with the feel of drum MIDI.",
  length: "That reply was too long, so it was cut short. Say how to go on.",
};
const UNCOUNTED = "The assistant can't count its requests right now. Try again in a minute.";
/** The names this computer has for itself, where the chat runs with no store. */
const LOCAL = ["127.0.0.1", "localhost"];

/** The agent's tools, none with an `execute`: each call goes to the page, which runs it on the
 * engine there (ADR 0144). The MCP server's are as `build_site.py` writes them (ADR 0157), their
 * schemas checked here too, so that a call that doesn't fit goes back to the model. */
const tools: ToolSet = {
  ...Object.fromEntries(
    agent.tools.map(({ name, description, schema }) => {
      const parser = z.fromJSONSchema(schema as unknown as Parameters<typeof z.fromJSONSchema>[0]);
      const validate = (value: unknown) => {
        const { success, error } = parser.safeParse(value);
        return success ? { success, value } : { success, error };
      };
      return [name, tool({ description, inputSchema: jsonSchema(schema as object, { validate }) })];
    }),
  ),
  ...PAGE_TOOLS,
};

/** A refusal, in the words the chat shows. */
function refused(status: number, why: string): Response {
  return new Response(why, { status, headers: { ...HEADERS, "Content-Type": "text/plain; charset=utf-8" } });
}

/** An error's status from the gateway, if it has one. */
function statusOf(error: unknown): number | undefined {
  return ((error ?? {}) as { statusCode?: number }).statusCode;
}

/** The gateway's own type of an error, such as `customer_verification_required`, which the SDK's error
 * has only in its cause. Nothing but a plain identifier, so never a key or a sentence. */
function typeOf(error: unknown): string {
  const { cause } = (error ?? {}) as { cause?: { data?: { error?: { type?: unknown } } } };
  const type = cause?.data?.error?.type;
  return typeof type === "string" && /^[a-z]+(_[a-z]+)*$/.test(type) ? type : "";
}

/** A limit found past, or a store that didn't answer, once the reply has begun: its message is the
 * chat's own words. */
class Refusal extends Error {
  override name = "Refusal";
}

/** What the chat says of an error, never in the provider's own words, which may name the key. */
function inWords(error: unknown): string {
  if (error instanceof Refusal) {
    return error.message;
  }
  switch (statusOf(error)) {
    case 401:
      return "The assistant can't reach its provider: the server's key is missing or isn't accepted.";
    case 403:
      return "The assistant's provider refused: its account needs a payment method, or may not use the model the server names.";
    case 404:
      return "The assistant can't start: its provider has no model of the name the server gives.";
    case 402:
      return NO_CREDIT;
    case 429:
      return "The assistant's provider takes no more requests for now. Wait a minute and try again.";
    default:
      return "The assistant couldn't answer. Try again.";
  }
}

/** `text` in a step of its own of the reply, so the page sends nothing back by itself. */
const step = (text: string): UIMessageChunk[] => [
  { type: "start-step" },
  { type: "text-start", id: "refusal" },
  { type: "text-delta", id: "refusal", delta: text },
  { type: "text-end", id: "refusal" },
  { type: "finish-step" },
];

/** `text` as the assistant's reply. */
function says(text: string): Response {
  const stream = createUIMessageStream({ execute: ({ writer }) => step(text).forEach((part) => writer.write(part)) });
  return createUIMessageStreamResponse({ stream, headers: HEADERS });
}

/** A reply's stream, ended by a line that says so when the provider refused to write it, or cut it
 * at its most tokens. */
function whyStopped(): TransformStream<UIMessageChunk, UIMessageChunk> {
  return new TransformStream({
    transform(part, reply) {
      const why = part.type === "finish" && STOPPED[part.finishReason ?? ""];
      if (why) {
        step(why).forEach((each) => reply.enqueue(each));
      }
      reply.enqueue(part);
    },
  });
}

/** What the chat says once `who` is past one of `limits`, each with its words, the first one alone
 * counted then, or "" when they are past none. A store that can't be asked refuses too, since nothing else holds the credit. */
async function overLimit(who: string, limits: Partial<Record<Parameters<typeof isPast>[0], string>>): Promise<string> {
  try {
    for (const [limit, why] of Object.entries(limits)) {
      if (await isPast(limit as Parameters<typeof isPast>[0], who)) {
        return why;
      }
    }
    return "";
  } catch (error) {
    // Its name alone: its message may have the store's address or an answer of its own.
    console.error(`chat: the limits' store: ${error instanceof Error ? error.name : "error"}`);
    return UNCOUNTED;
  }
}

const refusedBy = (why: string) => refused(why === UNCOUNTED ? 503 : 429, why);

/** One request of the chat: the conversation from the page, and the agent's reply, streamed, until
 * it ends or calls a tool. It keeps nothing but the counts of its limits (ADR 0211), and logs an
 * error's name, status and type alone. */
export async function POST(request: Request): Promise<Response> {
  const origin = request.headers.get("origin");
  if (!origin || !URL.canParse(origin) || new URL(origin).host !== request.headers.get("host")) {
    return refused(403, "The assistant answers only this site's own page.");
  }
  if (process.env.CHAT_CLOSED) {
    return refused(503, CLOSED);
  }
  // Vercel sets VERCEL, so a request there that says it is to this computer isn't believed.
  if (!hasStore() && (process.env.VERCEL || !LOCAL.includes(new URL(origin).hostname))) {
    console.error("chat: closed, since there is no store for its limits");
    return refused(503, CLOSED);
  }
  const model = process.env.CHAT_MODEL;
  if (!model) {
    return refused(503, "The assistant isn't set up: the server names no model for it.");
  }
  // The host's own header, which it writes over whatever the client gives.
  const client = request.headers.get("x-forwarded-for") ?? "unknown";
  const over = await overLimit(client, { requests: TOO_FAST, day: DAY_SPENT });
  if (over) {
    return refusedBy(over);
  }
  try {
    const body = await request.text();
    if (Buffer.byteLength(body) > MOST_BYTES) {
      return refused(413, TOO_LONG);
    }
    const { messages } = JSON.parse(body);
    const why = unfit(messages);
    if (why) {
      return refused(400, why);
    }
    // Only the replies to its calls, which the page sends by itself, are no message.
    const answers = lastAssistantMessageIsCompleteWithToolCalls({ messages });
    const overMessages = answers ? "" : await overLimit(client, { messages: TOO_FAST });
    if (overMessages) {
      return refusedBy(overMessages);
    }
    if (callsSince(messages) > MOST_CALLS) {
      return says(TOO_MANY);
    }
    const stream = await createAgentUIStream({
      agent: new ToolLoopAgent({
        model,
        instructions: agent.instructions,
        tools,
        stopWhen: isStepCount(MOST_CALLS),
        // A refusal, of the gateway's or the provider's, is shown and never asked again.
        maxRetries: 0,
        maxOutputTokens: MOST_TOKENS,
        // Just before each call of the model, so that the site's cap counts them all, and them alone.
        prepareStep: async () => {
          const overSite = await overLimit("all", { site: SITE_SPENT });
          if (overSite) {
            throw new Refusal(overSite);
          }
          return undefined;
        },
        // In place of the SDK's own, which logs the whole error, the conversation in it.
        onError: ({ error }) => {
          const name = error instanceof Error ? error.name : "error";
          console.error(`chat: ${name} ${statusOf(error) ?? "with no status"} ${typeOf(error)}`.trimEnd());
        },
      }),
      uiMessages: messages,
      abortSignal: request.signal,
      onError: inWords,
      // What was wrong with a call is the model's to read, in its own history.
      redactToolErrors: false,
    });
    return createUIMessageStreamResponse({ stream: stream.pipeThrough(ownIds(messages)).pipeThrough(whyStopped()), headers: HEADERS });
  } catch {
    return refused(400, UNREADABLE);
  }
}
