// The chat's tools as the page runs them (the M9 plan's section 5): which the agent may call and
// with which arguments, what the page adds itself, the approval card's words, written from the
// arguments alone, and what the page keeps of the engine's replies. It touches no DOM and reaches
// the engine only through the function it is given, so `node --test` loads it.

import { FILE_NAME } from "./chat.ts";
import { batch, capital, count, kitOptions, remapAnswers } from "./forms.js";
import { described } from "./questions.js";
import { barsLabel } from "./review.js";
import type { Values } from "./types";

type Args = Record<string, unknown>;
/** A reply of the engine, its own JSON, whose shape depends on the call. */
type Reply = any;
/** One call of the worker API: its reply, or `{error}`, with the file's bytes beside it when `file`
 * says so. */
export type Engine = (call: string, args: object, file?: boolean) => Promise<Reply>;

/** The engine's calls the agent may make, each with the arguments it may give: agent.json's, which
 * a test holds these to, and the page's own `kit_articulations`. Any other argument is dropped. */
export const CALLS: Record<string, string[]> = {
  open_session: ["from_map", "to_map", "bpm", "track"],
  get_sections: [],
  update_sections: ["ops"],
  set_hit_types: ["hit_types", "grids", "unmapped", "substitutions"],
  set_style: ["style", "seed", "tightness"],
  set_section_controls: ["controls", "section_ids", "note"],
  render: ["section_ids", "take"],
  remap: ["from_map", "to_map", "track", "unmapped", "substitutions"],
  kit_articulations: ["map"],
};
/** The calls that change the session, each run only once the user applies its card. `render` is one
 * too when it keeps another take. */
const CHANGES = ["open_session", "update_sections", "set_hit_types", "set_style", "set_section_controls"];

const NO_FILE = "no MIDI file is attached: ask the user to attach one";
const NO_REMAP = "nothing is remapped yet: call remap first";
const NO_SESSION = "no song is open: call open_session first";

/** A section as every section table gives it. */
interface Listed {
  start: number;
  bars: number;
  label: string;
  group: string;
}

/** What the page has learned of the attached file from the engine's replies. */
export interface Song {
  session: string | null;
  /** The arguments it was last opened with, which a tempo or a track is added to. */
  opened: Args;
  toKit: string;
  sections: Listed[];
  /** The requests open, and whether a remap asked them, not the session. */
  decisions: Reply[];
  remapping: boolean;
  /** The last remap's arguments, and its summary once every note is placed. */
  remap: { args: Args; summary: Reply | null } | null;
  /** Which file was last offered for download, "humanized" or "remapped", until a call changes it and
   * its card no longer describes it. */
  offered: string | null;
}

export const noSong: Song = {
  session: null,
  opened: {},
  toKit: "",
  sections: [],
  decisions: [],
  remapping: false,
  remap: null,
  offered: null,
};

export function needsApproval(tool: string, input: Reply): boolean {
  return CHANGES.includes(tool) || (tool === "render" && input?.take != null);
}

/** Whether a call waits for the user: a change for its card, and a question for its answer. The page
 * runs any other by itself. */
export function waitsForUser(tool: string, input: Reply): boolean {
  return tool === "ask" || needsApproval(tool, input);
}

/** The engine's call for a tool of the agent's, or why there is none: its own arguments alone, and
 * the session or the file, which the page puts in. */
export function engineCall(tool: string, input: Reply, song: Song, hasFile: boolean) {
  const names = Object.hasOwn(CALLS, tool) && CALLS[tool];
  if (!names) {
    return { error: `there is no tool ${tool}` };
  }
  const args: Args = Object.fromEntries(names.filter((name) => input?.[name] != null).map((name) => [name, input[name]]));
  if (tool === "open_session" || tool === "remap") {
    return hasFile ? { call: tool, args: { ...args, name: FILE_NAME }, file: true } : { error: NO_FILE };
  }
  if (tool === "kit_articulations") {
    return { call: tool, args };
  }
  return song.session ? { call: tool, args: { ...args, session_id: song.session } } : { error: NO_SESSION };
}

/** `song` with what the reply to a call changes of it. */
export function learned(before: Song, call: string, args: Args, reply: Reply): Song {
  const changed = call === "remap" ? "remapped" : needsApproval(call, args) ? "humanized" : null;
  const song = before.offered === changed ? { ...before, offered: null } : before;
  if (call === "open_session") {
    const opened = { opened: args, decisions: reply.decisions, remapping: false };
    return reply.session_id
      ? { ...noSong, ...opened, session: reply.session_id, toKit: reply.to_kit, sections: reply.sections }
      : { ...song, ...opened };
  }
  if (call === "remap") {
    const summary = reply.decisions.length ? null : reply.summary;
    return { ...song, decisions: reply.decisions, remapping: true, remap: { args, summary } };
  }
  const sections = call === "get_sections" || call === "update_sections" ? { sections: reply.sections } : {};
  const asked = reply.decisions && { decisions: reply.decisions, remapping: false };
  return { ...song, ...sections, ...asked };
}

/** Run a tool of the agent's: what it returns to the agent, or `{error}`, and `song` as it then is. */
export async function runTool(
  tool: string,
  input: Reply,
  { engine, song, hasFile }: { engine: Engine; song: Song; hasFile: boolean },
): Promise<{ output: Reply; song: Song }> {
  if (tool === "find_kits") {
    const maps = await engine("list_maps", {});
    return { output: maps.error ? maps : { kits: closestKits(maps, String(input?.query ?? "")) }, song };
  }
  if (tool === "offer_download") {
    return offer(input?.kind, { engine, song });
  }
  const made = engineCall(tool, input, song, hasFile);
  if (made.error !== undefined) {
    return { output: { error: made.error }, song };
  }
  const reply = await engine(made.call, made.args, made.file);
  return { output: reply, song: reply.error ? song : learned(song, made.call, made.args, reply) };
}

/** What an offer of a download returns: what to listen for in the file, or the requests still open,
 * which leave nothing to download. */
async function offer(kind: unknown, { engine, song }: { engine: Engine; song: Song }) {
  if (kind === "remapped") {
    const summary = song.remap?.summary;
    const why = song.remap ? "the remap waits for its requests: call remap with every answer so far" : NO_REMAP;
    return summary
      ? { output: { offered: kind, summary }, song: { ...song, offered: kind } }
      : { output: { error: why }, song };
  }
  if (!song.session) {
    return { output: { error: NO_SESSION }, song };
  }
  const reply = await engine("render", { session_id: song.session });
  if (reply.error) {
    return { output: reply, song };
  }
  const next = learned(song, "render", {}, reply);
  if (reply.decisions.length) {
    return { output: { decisions: reply.decisions }, song: next };
  }
  const { conversion, creative } = reply.summary;
  const sections = reply.sections.map(({ label, says }: Reply) => ({ label, says }));
  return {
    output: { offered: "humanized", to_kit: song.toKit, summary: { conversion, creative }, sections },
    song: { ...next, offered: "humanized" },
  };
}

// The kits.

const plain = (text: string) => text.toLowerCase().replace(/[^a-z0-9]/g, "");
const pairs = (text: string) => new Set(Array.from(text).slice(1).map((char, at) => text[at] + char));

/** How alike two names are, by the pairs of letters they share: 0 to 1, spaces, case and
 * punctuation apart. */
function alike(one: string, other: string): number {
  const [a, b] = [pairs(plain(one)), pairs(plain(other))];
  return a.size + b.size ? (2 * [...a].filter((pair) => b.has(pair)).length) / (a.size + b.size) : 0;
}

const MOST_KITS = 5;

/** The kits of `list_maps` closest to what the user calls theirs, the closest first: by the
 * library's name, its kit's, or the name's initials, such as "SD3". */
export function closestKits(maps: Reply, query: string): { map: string; name: string }[] {
  const names = Object.fromEntries(maps.libraries.map(({ id, name }: Reply) => [id, name]));
  return kitOptions(maps, false)
    .map(({ value, label }: { value: string; label: string }) => {
      const [library = ""] = value.split("/");
      const name: string = names[library];
      const initials = name.replace(/(\p{L})\p{L}*\W*/gu, "$1");
      return { map: value, name: label, score: Math.max(...[name, label, library, initials].map((each) => alike(query, each))) };
    })
    .filter(({ score }: { score: number }) => score > 1 / 3)
    .sort((a: { score: number }, b: { score: number }) => b.score - a.score)
    .slice(0, MOST_KITS)
    .map(({ map, name }: { map: string; name: string }) => ({ map, name }));
}

/** A kit's name as the page shows it, for `library/kit` or `library`, and the text itself for one
 * the page doesn't know. */
export function kitName(maps: Reply | null, map: unknown): string {
  const options: { value: string; label: string }[] = maps ? kitOptions(maps, false) : [];
  return options.find(({ value }) => value === map || value === `${map}/default`)?.label ?? String(map);
}

// The cards' words.

const listed = (items: string[]) => (items.length > 1 ? `${items.slice(0, -1).join(", ")} and ${items.at(-1)}` : String(items));
const quoted = (text: unknown) => `"${String(text)}"`;
const bar = (from0: unknown) => `bar ${Number(from0) + 1}`;

/** The sections of `starts`, a repeat group's together: "B, bars 9 to 24 and bars 41 to 56", or the
 * whole song for none given. */
function sectionsLabel(starts: unknown, sections: Listed[]): string {
  if (!Array.isArray(starts)) {
    return "the whole song";
  }
  const groups = new Map<string, string[]>();
  for (const start of starts) {
    const found = sections.find((section) => section.start === start);
    const group = found ? `${found.group}, ` : "";
    groups.set(group, [...(groups.get(group) ?? []), found ? barsLabel(found.start, found.bars) : `the section at ${bar(start)}`]);
  }
  return [...groups].map(([group, labels]) => group + listed(labels)).join("; ") || "no section";
}

/** A set of controls in words, none left out, a switch by what it does and one taken back saying so,
 * and an empty set too. */
function controlWords(controls: Args): string {
  const switches: Record<string, [on: string, off: string]> = {
    skip: ["left as it came in", "no longer left as it came in"],
    creative: ["lets it add notes", "adds no notes"],
  };
  const words = Object.entries(controls)
    .map(([name, value]) => {
      if (value == null) {
        return `${described({ [name]: "" }).trim()} taken back`;
      }
      return typeof value === "boolean" ? (switches[name]?.[value ? 0 : 1] ?? `${name} ${value}`) : described({ [name]: value });
    })
    .join(", ");
  return words || "no control";
}

const placed = (what: string, to: unknown) =>
  to == null ? `${what}: answer taken back` : to === "drop" ? `${what}: left out` : `${what}: played as ${to}`;

function answerWords({ hit_types, grids, unmapped, substitutions }: Reply): string[] {
  return [
    ...Object.entries<Reply>(hit_types ?? {}).map(([family, bounds]) => {
      if (bounds === null) {
        return `${capital(family)}: answer taken back`;
      }
      const { soft_below, accent_from } = bounds;
      const said = [
        soft_below != null && `soft below velocity ${soft_below}`,
        accent_from != null && `accents from velocity ${accent_from}`,
      ].filter(Boolean);
      return `${capital(family)}: ${said.join(", ") || "every note normal"}`;
    }),
    ...Object.entries<string | null>(grids ?? {}).map(([at, grid]) => {
      const [inBar, beat] = at.split(",").map(Number);
      return `${capital(bar(inBar))}, beat ${beat! + 1}: ${grid == null ? "answer taken back" : `read as ${grid.replace("_", " ")}`}`;
    }),
    ...Object.entries(unmapped ?? {}).map(([pitch, to]) => placed(`Note ${pitch}`, to)),
    ...Object.entries(substitutions ?? {}).map(([source, to]) => placed(capital(source), to)),
  ];
}

const OPS: Record<string, (op: Reply) => string> = {
  split: ({ at }) => `Start a section at ${bar(at)}`,
  merge: ({ start }) => `Join the section at ${bar(start)} to the one before it`,
  move: ({ start, to }) => `Move the start of the section at ${bar(start)} to ${bar(to)}`,
  rename: ({ start, name, group }) =>
    `Name the section at ${bar(start)}: ` +
    [name != null && `name ${quoted(name)}`, group != null && `group ${quoted(group)}`].filter(Boolean).join(", "),
};

const track = (number: unknown) => `the drums on track ${number}`;

/** What a call does, a line each, in the page's own words from its arguments alone, so the user
 * approves what will run, whatever the model says of it. */
export function proposal(tool: string, input: Reply, song: Song, maps: Reply | null): string[] {
  const lines = argumentWords(tool, input, song, maps);
  return lines.length ? lines : ["Change nothing"];
}

/** An argument counts unless it is null or left out: 0, false and an empty text each do something. */
function argumentWords(tool: string, input: Reply, song: Song, maps: Reply | null): string[] {
  const { from_map, to_map, bpm } = input;
  switch (tool) {
    case "open_session":
      return [
        `Open your file, made for ${kitName(maps, from_map)}, to play through ${kitName(maps, to_map ?? from_map)}` +
          (bpm != null ? `, at ${bpm} BPM` : "") +
          (input.track != null ? `, ${track(input.track)}` : ""),
        ...(song.session ? ["It starts the song over: every answer and change so far is dropped"] : []),
      ];
    case "remap":
      return [
        `Move your file from ${kitName(maps, from_map)} to ${kitName(maps, to_map)}` +
          (input.track != null ? `, ${track(input.track)}` : ""),
        ...answerWords(input),
      ];
    case "update_sections":
      return input.ops.map((op: Reply) => OPS[op.op]?.(op) ?? JSON.stringify(op));
    case "set_hit_types":
      return answerWords(input);
    case "set_style":
      return [
        input.style != null && `Drummer: ${input.style}`,
        input.tightness != null && `Set the whole song: ${described({ tightness: input.tightness })}`,
        input.seed != null && `Play the whole song in another take, seed ${input.seed}`,
      ].filter((line) => line !== false);
    case "set_section_controls":
      return [
        `Set ${sectionsLabel(input.section_ids, song.sections)}: ${controlWords(input.controls)}`,
        ...(input.note != null ? [input.note === "" ? "Erase the note kept before" : `Keep the note ${quoted(input.note)}`] : []),
      ];
    default:
      return [`Play ${sectionsLabel(input.section_ids, song.sections)} as take ${input.take}`];
  }
}

// The requests' forms.

/** The call that answers the open requests with the forms' values: the song opened again with a
 * tempo or a track, every answer of a remap so far, or set_hit_types. */
export function formCall(song: Song, values: Values): { tool: string; input: Args } {
  if (song.remapping) {
    return { tool: "remap", input: remapAnswers(song.remap!.args, song.decisions, values) };
  }
  const { call, args } = batch(song.decisions, values);
  return { tool: call, input: call === "open_session" ? { ...song.opened, ...args } : args };
}

/** What the agent is told a form set, in the user's message, since no call of its own did. */
export function formMessage(lines: string[], decisions: Reply[]): string {
  const left = decisions.length ? `Still open: ${count(decisions.length, "request")}.` : "No request is left open.";
  return `From the form: ${lines.join(". ")}. ${left}`;
}

/** What a declined call returns to the agent, with what the user typed, if anything. */
export function declined(said: string): string {
  return `the user declined${said ? `. They said: ${quoted(said)}` : ""}`;
}
