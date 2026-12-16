import {
  ToolLoopAgent,
  type ToolSet,
  createAgentUIStream,
  createUIMessageStream,
  createUIMessageStreamResponse,
  isStepCount,
  jsonSchema,
  tool,
} from "ai";
import { z } from "zod";

import { MOST_CALLS, callsSince, ownIds } from "../../../lib/chat.ts";
import { PAGE_TOOLS } from "../../../lib/pageTools.ts";
import agent from "./agent.json";

const HEADERS = { "Cache-Control": "no-store" };
const TOO_MANY = "That took too many steps; say what to do next.";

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

/** An error's status from the gateway, if it has one. Of several tries, the last one's. */
function statusOf(error: unknown): number | undefined {
  const { statusCode, lastError } = (error ?? {}) as { statusCode?: number; lastError?: unknown };
  return statusCode ?? (lastError ? statusOf(lastError) : undefined);
}

/** The gateway's own type of an error, such as `customer_verification_required`, which the SDK's error
 * has only in its cause. Nothing but a plain identifier, so never a key or a sentence. */
function typeOf(error: unknown): string {
  const { cause, lastError } = (error ?? {}) as { cause?: { data?: { error?: { type?: unknown } } }; lastError?: unknown };
  const type = cause?.data?.error?.type;
  return typeof type === "string" && /^[a-z]+(_[a-z]+)*$/.test(type) ? type : lastError ? typeOf(lastError) : "";
}

/** What the chat says of an error, never in the provider's own words, which may name the key. */
function inWords(error: unknown): string {
  switch (statusOf(error)) {
    case 401:
      return "The assistant can't reach its provider: the server's key is missing or isn't accepted.";
    case 403:
      return "The assistant's provider refused: its account needs a payment method, or may not use the model the server names.";
    case 404:
      return "The assistant can't start: its provider has no model of the name the server gives.";
    case 402:
    case 429:
      return "The assistant's provider takes no more requests for now. Wait a minute and try again.";
    default:
      return "The assistant couldn't answer. Try again.";
  }
}

/** `text` as the assistant's reply, in a step of its own, so the page sends nothing back by itself. */
function says(text: string): Response {
  const stream = createUIMessageStream({
    execute: ({ writer }) => {
      writer.write({ type: "start-step" });
      writer.write({ type: "text-start", id: "refusal" });
      writer.write({ type: "text-delta", id: "refusal", delta: text });
      writer.write({ type: "text-end", id: "refusal" });
      writer.write({ type: "finish-step" });
    },
  });
  return createUIMessageStreamResponse({ stream, headers: HEADERS });
}

/** One request of the chat: the conversation from the page, and the agent's reply, streamed, until
 * it ends or calls a tool. It keeps nothing, and logs an error's name, status and type alone. */
export async function POST(request: Request): Promise<Response> {
  const origin = request.headers.get("origin");
  if (!origin || !URL.canParse(origin) || new URL(origin).host !== request.headers.get("host")) {
    return refused(403, "The assistant answers only this site's own page.");
  }
  const model = process.env.CHAT_MODEL;
  if (!model) {
    return refused(503, "The assistant isn't set up: the server names no model for it.");
  }
  try {
    const { messages } = await request.json();
    if (callsSince(messages) > MOST_CALLS) {
      return says(TOO_MANY);
    }
    const stream = await createAgentUIStream({
      agent: new ToolLoopAgent({
        model,
        instructions: agent.instructions,
        tools,
        stopWhen: isStepCount(MOST_CALLS),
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
    return createUIMessageStreamResponse({ stream: stream.pipeThrough(ownIds(messages)), headers: HEADERS });
  } catch {
    return refused(400, "The assistant couldn't read the conversation. Reload the page to start again.");
  }
}
