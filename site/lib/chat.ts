// The chat's messages, for the page and its route alike: what leaves the page, what is left to run,
// what changes the song, and how many calls the user's last act has led to. It touches no DOM and no
// package, so `node --test` loads it.

import type { UIMessage, UIMessageChunk } from "ai";

import { MOST_TEXT } from "./limits.ts";
import type { Section } from "./types";

/** What the model and the engine know the user's file by: its name never leaves the page. */
export const FILE_NAME = "your file";

/** A call of a tool, as a part of the assistant's message holds it. */
export interface Call {
  type: string;
  /** Only on a call the route refused, such as one of a tool there isn't. */
  toolName?: string;
  toolCallId: string;
  state: "input-streaming" | "input-available" | "output-available" | "output-error";
  input?: any;
  output?: any;
  errorText?: string;
}

/** How many calls of the agent's since the user's last act the model is still asked after: past them,
 * the reply is that it took too many. A start, until the evals measure what the questions need (ADR
 * 0171). */
export const MOST_CALLS = 6;

/** The calls that change the session, each run only once the user applies it (ADR 0172). `render` is
 * one too when it keeps another take. */
const CHANGES = ["open_session", "update_sections", "set_hit_types", "set_style", "set_section_controls"];

export function needsApproval(tool: string, input: any): boolean {
  return CHANGES.includes(tool) || (tool === "render" && input?.take != null);
}

export function isCall(part: { type: string }): part is Call {
  return part.type.startsWith("tool-") || part.type === "dynamic-tool";
}

/** The calls of a message, in order. */
export function callsOf({ parts }: UIMessage): Call[] {
  return (parts as { type: string }[]).filter(isCall);
}

export function toolOf(call: Call): string {
  return call.toolName ?? call.type.slice("tool-".length);
}

/** How many calls the agent has made since the user last did something: wrote a message, or applied a
 * change, which then has its reply. */
export function callsSince(messages: UIMessage[]): number {
  const last = messages.findLastIndex(({ role }) => role === "user");
  const calls = messages.slice(last + 1).flatMap(callsOf);
  const applied = calls.findLastIndex((call) => needsApproval(toolOf(call), call.input) && call.state === "output-available");
  return calls.length - 1 - applied;
}

/** The calls waiting for an answer, which only the last message's do: once the user writes on, an
 * earlier one is closed. */
export function waiting(messages: UIMessage[]): Call[] {
  const last = messages.at(-1);
  return last?.role === "assistant" ? callsOf(last).filter(({ state }) => state === "input-available") : [];
}

/** The calls made before `call` in the same step of its reply, so before any of them had its answer. */
export function madeBefore(messages: UIMessage[], { toolCallId }: Call): Call[] {
  const isIt = (part: { type: string }) => isCall(part) && part.toolCallId === toolCallId;
  const parts: { type: string }[] = messages.findLast((message) => message.parts.some(isIt))?.parts ?? [];
  const before = parts.slice(0, parts.findLastIndex(isIt));
  return before.slice(before.findLastIndex(({ type }) => type === "step-start") + 1).filter(isCall);
}

/** Whether a `get_sections` gives another table than the one before it in the conversation, its bars,
 * groups and names alone, so one worth showing. */
export function newSections(messages: UIMessage[], call: Call): boolean {
  const reads = messages.flatMap(callsOf).filter((each) => toolOf(each) === "get_sections" && each.state === "output-available");
  const table = (read?: Call) =>
    JSON.stringify(read?.output.sections.map(({ start, bars, group, name }: Section) => [start, bars, group, name]));
  return table(call) !== table(reads[reads.indexOf(call) - 1]);
}

/** The messages with every call still unanswered closed with `why`, but `running`, whose answer is
 * to come, and one cut short as it was written left out, since the model can't be sent a call with
 * no answer. */
export function closed<Message extends UIMessage>(messages: Message[], why: string, running = ""): Message[] {
  return messages.map((message) => ({
    ...message,
    parts: message.parts
      .filter((part) => !isCall(part) || part.state !== "input-streaming")
      .map((part) =>
        isCall(part) && part.state === "input-available" && part.toolCallId !== running ? { ...part, state: "output-error", errorText: why } : part,
      ) as Message["parts"],
  }));
}

/** A reply's stream, with another ID for each call whose own the conversation already has. A
 * model may count its calls from 0 in each reply, and the page and the SDK tell them apart by it
 * alone. */
export function ownIds(messages: UIMessage[]): TransformStream<UIMessageChunk, UIMessageChunk> {
  const taken = new Set(messages.flatMap(callsOf).map(({ toolCallId }) => toolCallId));
  const ids = new Map<string, string>();
  return new TransformStream({
    transform(part, reply) {
      if (part.type === "start-step") {
        ids.clear();
      }
      if (!("toolCallId" in part)) {
        reply.enqueue(part);
        return;
      }
      const { toolCallId: given } = part;
      if (part.type === "tool-input-start" || !ids.has(given)) {
        // Short, and letters and digits alone, since a provider may refuse an ID not like its own.
        const id = taken.has(given) ? crypto.randomUUID().replaceAll("-", "").slice(0, 9) : given;
        ids.set(given, id);
        taken.add(id);
      }
      reply.enqueue({ ...part, toolCallId: ids.get(given)! });
    },
  });
}

/** The tools whose replies have a line or more for each section, so grow with the song. */
const LONG = ["get_sections", "update_sections", "set_section_controls", "render", "offer_download"];
const OLDER =
  "an older reply, left out: get_sections gives the sections and their controls as they are now, and render what they give";

/** The replies of LONG that a later one of the same tool stands for. Those made since the user's
 * last message, the one at `said`, are kept, and otherwise those of the last step with the tool, since
 * the model may not have told the user of them yet. Of `get_sections`, which gives every section, only the last is. */
function older(messages: UIMessage[], said: number): Set<unknown> {
  const old = new Set<unknown>();
  const kept = new Map<string, { step: number; calls: Call[] }>();
  let step = 0;
  for (const [at, { parts }] of messages.entries()) {
    step += 1;
    for (const part of parts as { type: string }[]) {
      if (part.type === "step-start") {
        // All of them since that message count as one.
        step += at > said ? 0 : 1;
      } else if (isCall(part) && part.output && LONG.includes(toolOf(part))) {
        const tool = toolOf(part);
        const before = kept.get(tool);
        if (before?.step === step && tool !== "get_sections") {
          before.calls.push(part);
        } else {
          before?.calls.forEach((call) => old.add(call));
          kept.set(tool, { step, calls: [part] });
        }
      }
    }
  }
  return old;
}

/** `value` with `change` made to each text in it. */
function texts(value: unknown, change: (text: string) => string): unknown {
  if (typeof value === "string") {
    return change(value);
  }
  if (Array.isArray(value)) {
    return value.map((each) => texts(each, change));
  }
  return value && typeof value === "object"
    ? Object.fromEntries(Object.entries(value).map(([key, each]) => [key, texts(each, change)]))
    : value;
}

/** The messages as they leave the page: every call closed, the `names` of the files attached
 * replaced wherever the user typed one, a note in place of each older long reply, and the model's
 * reasoning only since the user's last message, where it may still be at work on it. A name's accents may be letters of their own, as a Mac writes some, so both sides are put in
 * one form, and the longest name goes first, since it may hold another. A text of the user's that the
 * longer "your file" takes past the route's limit is cut there. */
export function outgoing(messages: UIMessage[], names: string[]): UIMessage[] {
  const said = messages.findLastIndex(({ role }) => role === "user");
  const old = older(messages, said);
  const short = messages.map((message, at) => ({
    ...message,
    parts: message.parts
      .filter(({ type }) => type !== "reasoning" || at > said)
      .map((part) => (old.has(part) ? { ...part, output: { note: OLDER } } : part)) as UIMessage["parts"],
  }));
  const sent = closed(short, "not run: the user wrote the next message instead");
  const patterns = names
    .map((name) => name.normalize())
    .toSorted((one, other) => other.length - one.length)
    .map((name) => new RegExp(name.replace(/[\\^$.*+?()[\]{}|]/g, "\\$&"), "gi"));
  const masked = (text: string) =>
    patterns.reduce((left, pattern) => left.replace(pattern, FILE_NAME), text.normalize());
  return (texts(sent, masked) as UIMessage[]).map((message) =>
    message.role === "user"
      ? { ...message, parts: message.parts.map((part) => (part.type === "text" ? { ...part, text: part.text.slice(0, MOST_TEXT) } : part)) }
      : message,
  );
}
