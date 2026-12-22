import { type SubmitEvent, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import {
  GROUP_CONTROLS,
  SONG_CONTROLS,
  batch,
  capital,
  count,
  fineTune,
  form,
  kitOptions,
  mostRamp,
  remapAnswers,
  sectionEdit,
} from "../../lib/forms.js";
import { engineState } from "../../lib/loading.js";
import {
  answerLines,
  applyRound,
  cameUp,
  echo,
  groupCalls,
  groupControls,
  groupTabs,
  keptAfterEdit,
  membersOf,
  rampTabs,
  resolvedOf,
  roundsAfterEdit,
  shownGroup,
  shownSong,
  signature,
  songCalls,
  songControls,
  songTabs,
} from "../../lib/questions.js";
import { downloadName } from "../../lib/review.js";
import { type Round, draftOf, followed, joined, startRound, startValues } from "../../lib/round";
import type { Controls, Draft, Field, GpTrack, Option, Section, Tab, Values } from "../../lib/types";
import { showError } from "../showError";

export const STEPS = ["file", "kits", "check", "drummer", "sections", "review", "download"] as const;
export type Step = (typeof STEPS)[number];
export const TABS = ["reperform", "remap", "guitarpro"] as const;
export type TabName = (typeof TABS)[number];
/** A tab whose file comes from one kit and is played by another. */
export type KitsTab = Exclude<TabName, "guitarpro">;
/** The choice that leaves a Guitar Pro track out of the zip. */
export const SKIP = "skip";
/** The Guitar Pro tab's two forms: a .gp to MIDI files, and MIDI files to a .gp. */
export type GpForm = "toMidi" | "toGp";
/** A row's type that is a drum kit, chosen beside it. Any other is a guitar's ID, "bass" or "other". */
export const DRUMS = "drums";

// What a download is, by its extension. A .gp is a zip that no browser should name as one.
const TYPES = { mid: "audio/midi", zip: "application/zip", gp: "application/octet-stream" };
// How long a download's Blob URL lives after the download starts, and the toast stays.
const REVOKE_MS = 10_000;
const TOAST_MS = 6_000;

/** A reply of the engine, its own JSON, whose shape depends on the call. */
type Reply = any;

/** A round's answers, and once applied, its signature, its echo's lines, its answers in words for
 * the review, when it was applied, by `applies`, and its names, short and whole. */
interface Kept {
  draft?: Draft;
  applied?: string;
  said?: string[];
  lines?: string[];
  at?: number;
  name?: string;
  title?: string;
}

/** The forms of the engine's open requests, and what their inputs hold. */
export interface Asked {
  /** Counts the times they were drawn, each afresh. */
  at: number;
  forms: { message: string; fields: Field[] }[];
  values: Values;
}

/** A round drawn, and how many times one was, so that each time starts afresh. */
export interface Drawn {
  at: number;
  round: Round;
}

/** A remap's answers so far, which each call sends again, its open requests and its summary once
 * every note is placed (ADR 0133). It is new for a file or kits chosen afresh. */
const remapAfresh = () => ({
  // Told apart by this, since what it holds changes.
  id: Symbol("remap"),
  answers: {} as Reply,
  decisions: [] as Reply[],
  asked: null as Asked | null,
  summary: null as Reply | null,
  done: false,
  saved: "",
});

/** The Guitar Pro tab's own file, apart from the MIDI file, and what plays each of its tracks, each
 * record by the track's index (ADR 0189). */
const gpAfresh = () => ({
  // New for a file or an instrument chosen afresh, which makes any reply under way stale.
  id: Symbol("gp"),
  file: null as { name: string; bytes: Uint8Array } | null,
  tracks: [] as GpTrack[],
  guitars: [] as Option[],
  /** Each track's instrument, SKIP, or "" while a drum track has none. */
  choices: [] as string[],
  answers: {} as Record<number, Reply>,
  decisions: {} as Record<number, Reply[]>,
  asked: {} as Record<number, Asked>,
  /** Why a track's guitar can't play it. */
  refused: {} as Record<number, string>,
  /** The last `gp_to_midi`, once every note is placed. */
  made: null as Reply | null,
  saved: "",
});

/** A row of the Guitar Pro tab's other form: a MIDI file, the track it goes in, what played it and in
 * which tuning, and what its last conversion asked or refused of it (ADR 0194). Its `key`, which no
 * other row of the visit takes, names its inputs. */
const rowAfresh = (key: number) => ({
  key,
  file: null as { name: string; bytes: Uint8Array } | null,
  /** Its track's name as typed, and as last settled, which its answers were given under. */
  track: "",
  named: "",
  /** DRUMS, a guitar's ID, "bass" or "other", or "" until one is chosen. */
  type: "",
  kit: "",
  tuning: "",
  answers: {} as Reply,
  decisions: [] as Reply[],
  asked: null as Asked | null,
  refused: "",
  /** Whether it was sent with no file. */
  missing: false,
});
export type GpRow = ReturnType<typeof rowAfresh>;

/** A change of the song's from a bar, counted from 1 as a DAW's ruler counts it: a time signature,
 * such as "5/4", or a tempo in BPM (ADR 0208). Its `key`, as a row's, names its inputs. */
const changeAfresh = (key: number) => ({
  key,
  bar: "",
  kind: "time" as "time" | "tempo",
  value: "",
  /** Why it can't be sent as it is, and the field that says so. */
  problem: null as { field: "bar" | "value"; text: string } | null,
});
export type GpChange = ReturnType<typeof changeAfresh>;

/** Whether a change moves the bar lines: a time signature, once it has one. */
const moves = ({ kind, value }: GpChange) => kind === "time" && value !== "";

const UNITS = [1, 2, 4, 8, 16, 32];
const TIME = /^\s*(\d+)\s*\/\s*(\d+)\s*$/;

/** Why each change can't be sent, by its key: a time signature Guitar Pro doesn't take, a tempo from
 * bar 1, which is the BPM's, or a second of one kind from one bar. */
function changeProblems(changes: GpChange[]) {
  const problems: Record<number, GpChange["problem"]> = {};
  const seen = new Set<string>();
  for (const { key, bar, kind, value } of changes) {
    const [, beats, unit] = (kind === "time" && TIME.exec(value)) || [];
    const at = `${kind} ${Number(bar)}`;
    if (kind === "time" && !(Number(beats) >= 1 && Number(beats) <= 32 && UNITS.includes(Number(unit)))) {
      problems[key] = { field: "value", text: "A time signature is 1 to 32 beats, /, then 1, 2, 4, 8, 16 or 32, such as 5/4." };
    } else if (kind === "tempo" && Number(bar) === 1) {
      problems[key] = { field: "bar", text: "Bar 1's tempo is the BPM above: change it there." };
    } else if (seen.has(at)) {
      const what = kind === "time" ? "time signature" : "tempo";
      problems[key] = { field: "bar", text: `Another change gives bar ${Number(bar)}'s ${what} already.` };
    }
    seen.add(at);
  }
  return problems;
}

/** The other form: MIDI files, a row each, their tempo and the song's changes, apart from the page's
 * MIDI file and the form's .gp. */
const toGpAfresh = () => ({
  // New for any change to a row, the tempo or a change, which makes any reply under way stale.
  id: Symbol("to-gp"),
  bpm: "",
  changes: [] as GpChange[],
  rows: [] as GpRow[],
  /** The last `midi_to_gp`, once every note is placed. */
  made: null as Reply | null,
  saved: "",
});

/** What a row keeps when it changes: what it is, and nothing that came of it. */
const kept = ({ key, file, track, type, kit, tuning }: GpRow): GpRow => ({
  ...rowAfresh(key),
  ...{ file, track, type, kit, tuning },
});

const stem = (name = "") => name.replace(/\.midi?$/i, "");

/** What the page holds of one MIDI file, from choosing it to deleting it. */
const fresh = () => ({
  file: null as { name: string; bytes: Uint8Array } | null,
  /** The tempo and track given, for opening it. */
  open: {} as Record<string, number>,
  session: null as string | null,
  bars: 0,
  toKit: null as string | null,
  decisions: [] as Reply[],
  check: null as Asked | null,
  table: [] as Section[],
  /** The last `get_sections`, and how many times the sections were drawn, each afresh. */
  sections: null as Reply | null,
  sectionsDrawn: 0,
  defaults: {} as Controls,
  song: {} as Controls,
  /** The session's style, which the Drummer step's "your call" keeps. */
  drummer: "",
  seed: 0,
  /** Each round's answers, "song" or a group's. */
  rounds: {} as Record<string, Kept>,
  applies: 0,
  /** The round each step shows, and the one on screen, which moving on applies. */
  drawn: {} as { song?: Drawn; group?: Drawn },
  round: null as "song" | "group" | null,
  /** The controls each round's answers set at its last send, by section. */
  sent: {} as Reply,
  /** The groups whose rounds were sent, all of the song as opened. */
  groupsAsked: new Set<string>(),
  /** The questions asked. */
  asked: new Set<string>(),
  selected: 0,
  /** The last `render`, and its sections and summary as the review shows them. */
  said: [] as Reply[],
  summary: null as Reply | null,
  reviewed: false,
  downloads: 0,
  reached: "file" as Step,
  remap: remapAfresh(),
});

const started = () => ({
  ...fresh(),
  engine: engineState({}),
  tab: "reperform" as TabName,
  step: "file" as Step,
  // What the page says, each line with a count, so the same words twice are read twice.
  status: { text: "", at: 0 },
  problem: { text: "", at: 0 },
  deleted: "",
  saved: "",
  lastApplied: "Nothing applied yet",
  toast: { title: "", body: "", shown: false },
  gp: gpAfresh(),
  gpForm: "toMidi" as GpForm,
  toGp: toGpAfresh(),
  /** The guitars and the bass a row can be, with their tunings, from the worker's `gp_instruments`. */
  instruments: null as Reply | null,
  /** The kit chosen last for a Guitar Pro drum track or row, the next one's first guess. */
  drumKit: "",
  /** The Blob URLs of this visit's downloads. */
  urls: [] as string[],
  /** The Ramp questions a round just applied brought up. */
  cameUp: [] as Tab[],
  /** What each button works on, by the button's name, and what that was as it started (ADR 0209). */
  working: {} as Record<string, { about: () => unknown; asked: unknown }>,
  kits: { from: [] as Option[], to: [] as Option[] },
  /** The kits chosen on each tab, and whether the one to play it was, no longer following the
   * other. */
  chosen: {
    reperform: { from: "", to: "", apart: false },
    remap: { from: "", to: "", apart: false },
  },
  /** The vocabulary's rows at their starting points, from the worker's `presets` call. */
  presets: null as Reply | null,
});

export type Page = ReturnType<typeof started>;

const WAITING = "Some notes still wait for an answer: see step 3, Check.";

const focus = (selector: string, options?: FocusOptions) => document.querySelector<HTMLElement>(selector)?.focus(options);

export function groupsOf(sections: Section[]): string[] {
  return [...new Set(sections.map((section) => section.group))];
}

/** A group's name, by its first section: its letter, bars and what it plays. */
export function groupTitle(sections: Reply, group: string): string {
  const [first] = membersOf(sections, group);
  return `${group}: ${first.label}, ${first.plays}`;
}

/** The page's flow, from choosing a file to the download, over the engine in a Web Worker (ADR
 * 0100), called one call at a time (ADR 0114). The engine starts loading as the page opens. The
 * page never sees a note and stores nothing: the chosen file's bytes stay in this page's memory and
 * the worker's until "Delete my file now" ends the worker, or the page is left. Each round's
 * answers stay a draft in this page's memory until the song is opened again, and a round is
 * applied when the user moves on from it (ADR 0124). Its second tab, Remap, moves the file to
 * another kit through the same worker, with no session (ADR 0131), and its third turns a Guitar Pro
 * file of its own into MIDI files the same way (ADR 0189). */
export function useManual() {
  const [page, setPage] = useState(started);
  // What the page holds now, for a function that has waited on the engine since it was drawn.
  const now = useRef(page);
  const worker = useRef<Worker>(undefined);
  const waiting = useRef(new Map<number, (reply: { out?: string | Uint8Array; error?: string }) => void>());
  const calls = useRef(0);
  const draws = useRef(0);
  const rowKeys = useRef(0);
  // Whether the page is moving on, so a second click can't apply a round twice.
  const moving = useRef(false);
  const toastTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const applied = useRef<HTMLDialogElement>(null);
  const more = useRef<HTMLDialogElement>(null);
  const deleting = useRef<HTMLDialogElement>(null);
  const mode = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    startEngine();
    loadKits();
    return () => worker.current?.terminate();
  }, []);

  function set(changes: Partial<Page>) {
    now.current = { ...now.current, ...changes };
    setPage(now.current);
  }

  /** `set`, with the page drawn before it returns, for what then scrolls or moves focus in it. */
  function draw(changes: Partial<Page>) {
    flushSync(() => set(changes));
  }

  // The engine.

  /** Start the engine afresh, ending one that runs, and forgetting every call it hasn't answered. */
  function startEngine() {
    worker.current?.terminate();
    waiting.current = new Map();
    worker.current = new Worker("/engine/worker.js", { type: "module" });
    worker.current.onerror = () => loading(engineState({ failed: "this browser couldn't start it" }));
    worker.current.onmessage = ({ data }) => {
      if ("progress" in data || "failed" in data) {
        loading(engineState(data));
      } else {
        waiting.current.get(data.id)?.(data);
        waiting.current.delete(data.id);
      }
    };
  }

  /** The loading view alone while the engine loads, with its real progress, and the page in its
   * place once it is ready (ADR 0125). */
  function loading(engine: Page["engine"]) {
    draw({ engine });
    if (engine.phase === "ready") {
      say(engine.text);
      focus("#file-title");
    }
  }

  const theFile = (): unknown => now.current.file;
  const theGp = (): unknown => now.current.gp.id;
  const theToGp = (): unknown => now.current.toGp.id;
  const theRemap = (): unknown => now.current.remap.id;

  /** Whether `button` works: not once what it works on has changed, as its reply is then dropped. */
  function works(button: string): boolean {
    const work = now.current.working[button];
    return work !== undefined && work.about() === work.asked;
  }

  /** `task`, with `button` shown as working until it is done, unless it works already. */
  async function work(button: string, task: () => Promise<void>, about = theFile) {
    if (works(button)) {
      return;
    }
    const mine = { about, asked: about() };
    set({ working: { ...now.current.working, [button]: mine } });
    try {
      await task();
    } finally {
      const { [button]: last, ...others } = now.current.working;
      if (last === mine) {
        set({ working: others });
      }
    }
  }

  /** One call of the worker API: its reply, a download's bytes, or `{error}`. A reply about a file
   * the user has since changed or deleted, or for the Guitar Pro tab, whose calls give `theGp`, an
   * instrument, is dropped, with whatever waited for it. */
  function ask(call: string, args: object = {}, bytes?: Uint8Array, about = theFile): Promise<Reply> {
    const asked = about();
    return new Promise((resolve) => {
      const id = calls.current++;
      waiting.current.set(id, ({ out, error }) => {
        if (call === "list_maps" || about() === asked) {
          resolve(error ? { error } : out instanceof Uint8Array ? out : JSON.parse(out!));
        }
      });
      worker.current!.postMessage({ id, request: { call, args }, file: bytes });
    });
  }

  /** Whether `reply` is an error, which it shows in place of what the status said. */
  function failed(reply: Reply): boolean {
    if (reply.error) {
      say("");
      problem(reply.error);
    }
    return Boolean(reply.error);
  }

  /** Whether `reply` holds requests still open, so nothing rendered, which it shows. */
  function waits(reply: Reply): boolean {
    const open = Boolean(reply.decisions?.length);
    if (open) {
      problem(WAITING);
    }
    return open;
  }

  function say(text: string) {
    set({ status: { text, at: now.current.status.at + 1 } });
  }

  /** Say an error, or none, and scroll to it: to `mark`, where it is marked at a `field`, which takes
   * the focus, or to the alert line (ADR 0210). */
  function problem(text: string, mark = "#problem", field?: string) {
    const said = { problem: { text, at: now.current.problem.at + 1 } };
    if (!text) {
      set(said);
      return;
    }
    draw(said);
    if (field) {
      focus(field, { preventScroll: true });
    }
    showError(mark);
  }

  /** What the page has just applied, in the toast for a while and in the status line. */
  function toast(title: string, body: string) {
    say(`${title}. ${body}`);
    set({ toast: { title, body, shown: true } });
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => set({ toast: { ...now.current.toast, shown: false } }), TOAST_MS);
  }

  /** "Last applied", in the top bar: the round applied last, by a short name. */
  function nameApplied() {
    const [last] = Object.values(now.current.rounds)
      .filter(({ said }) => said)
      .sort((a, b) => b.at! - a.at!);
    set({ lastApplied: last ? `Last applied: ${capital(last.name!)}` : "Nothing applied yet" });
  }

  /** Open `dialog` at the top of what its body holds, with no choice made in it yet. */
  function openDialog(dialog: HTMLDialogElement | null) {
    dialog!.returnValue = "";
    dialog!.showModal();
    dialog!.querySelector(".modal-body")!.scrollTop = 0;
  }

  /** A round's names: short, for "Last applied" and the toast, and whole, for its dialog. */
  function namesOf(key: string) {
    if (key === "song") {
      return { name: "the drummer", title: "The drummer" };
    }
    const [first] = membersOf(now.current.sections, key);
    return { name: `${first.label} (${key})`, title: groupTitle(now.current.sections, key) };
  }

  // The tabs.

  /** Show one of the page's tabs, the status and alert lines they share emptied of what another
   * said. */
  function showTab(tab: TabName, focusing = false) {
    draw({ tab });
    nameApplied();
    say("");
    problem("");
    if (focusing) {
      focus(`#${tab}-tab`);
    }
  }

  // The steps.

  /** Show `step` alone, scroll to the top of it, its status and alert lines included, and move focus
   * to its heading. */
  function show(step: Step) {
    draw({ step });
    document.querySelector("main")!.scrollIntoView({ block: "start" });
    document.querySelector<HTMLElement>(`#${step}-title`)!.focus({ preventScroll: true });
  }

  const ENTER: Partial<Record<Step, () => Promise<void>>> = {
    check: drawCheck,
    drummer: drawDrummer,
    sections: drawSections,
    review: drawReview,
  };

  async function go(step: Step) {
    if (STEPS.indexOf(step) > STEPS.indexOf(now.current.reached)) {
      set({ reached: step });
    }
    problem("");
    set({ round: null });
    show(step);
    const enter = ENTER[step];
    if (enter) {
      await work(`enter-${step}`, enter);
    }
  }

  /** Leave the round on screen, applying it, then `then()` if the page may move on, as the work of
   * `button`: a round that fails to apply, or that `stay` keeps for a Ramp question it brought up,
   * stays. */
  async function moveOn(button: string, stay: boolean, then: () => Promise<void>) {
    if (moving.current) {
      return;
    }
    moving.current = true;
    try {
      await work(button, async () => {
        if (await leave(stay)) {
          await then();
        }
      });
    } finally {
      moving.current = false;
    }
  }

  /** The round on screen, or null. */
  function shown(): Round | null {
    const { round, drawn } = now.current;
    return (round && drawn[round]?.round) ?? null;
  }

  /** Apply the round on screen if it was never applied or has changed since (ADR 0124), and say
   * whether the page may move on from it. */
  async function leave(stay: boolean): Promise<boolean> {
    const round = shown();
    const kept = round && now.current.rounds[round.key];
    // A round an edit has just forgotten, still on screen until it is drawn again, has no draft.
    if (!kept) {
      return true;
    }
    const { key, tabs } = round;
    const send = (given: Tab[], draft: Draft) => {
      sayRound("Applying your answers");
      return key === "song" ? sendSong(given, draft) : sendGroup(key, given, draft);
    };
    // applyRound's types take it from its default, none.
    const due = (key === "song" ? () => [] : dueRamps) as () => never[];
    const done = await applyRound({ tabs, draft: kept.draft, applied: kept.applied, send, due, stay });
    if (done.error !== undefined) {
      sayRound(`Not applied: ${done.error}. Your answers are kept, to apply when you move on.`);
      return false;
    }
    if (done.said !== undefined) {
      const applies = now.current.applies + 1;
      const lines = answerLines(tabs, now.current.rounds[key]?.draft);
      const names = namesOf(key);
      keep(key, { applied: done.applied, said: done.said, lines, at: applies, ...names });
      set({ applies });
      nameApplied();
      if (done.move) {
        toast(`Applied: ${capital(names.name)}`, "What it set is under “Last applied”, at the top.");
      }
    }
    if (done.move) {
      return true;
    }
    // A Ramp question both of whose groups are now asked about joins this round (ADR 0108), which
    // stays for it, and is applied with it when the user moves on again; a dialog says so.
    const came = done.joined as Tab[];
    update(joined(shown()!, came));
    sayRound(`✓ Applied. ${cameUp(came).title}, below: it applies when you move on.`);
    draw({ cameUp: came });
    openDialog(more.current);
    return false;
  }

  /** Scroll to the first question that came up and move focus to its answer. */
  function answerCameUp() {
    const box = document.querySelector(`#group-round [data-tab="${now.current.cameUp[0]!.id}"]`)!;
    box.scrollIntoView({ block: "center" });
    box.querySelector<HTMLElement>(":scope > .choice > input:checked")!.focus({ preventScroll: true });
  }

  function keep(key: string, changes: Kept) {
    const { rounds } = now.current;
    set({ rounds: { ...rounds, [key]: { ...rounds[key], ...changes } } });
  }

  /** The line the round on screen shows in place of whether it is applied. */
  function sayRound(said: string) {
    const round = shown();
    if (round) {
      place({ ...round, said });
    }
  }

  function place(round: Round) {
    const { drawn } = now.current;
    const where = round.key === "song" ? "song" : "group";
    set({ drawn: { ...drawn, [where]: { at: drawn[where]?.at ?? 0, round } } });
  }

  /** Keep a round as the user changed it: its draft, and Fine-tune's controls not moved yet
   * showing what its answers now give. */
  function update(round: Round) {
    const draft = draftOf(round);
    const values =
      round.key === "song"
        ? shownSong(round.tabs, draft, songContext())
        : shownGroup(round.tabs, draft, groupContext(round.key));
    place(followed(round, values));
    keep(round.key, { draft });
  }

  /** Draw the round of `key` from its draft, as the round on screen. */
  function drawRound(round: Pick<Round, "key" | "id" | "tabs" | "fineTune">) {
    const where = round.key === "song" ? "song" : "group";
    const drawn = { at: ++draws.current, round: startRound(round, now.current.rounds[round.key]?.draft) };
    set({ drawn: { ...now.current.drawn, [where]: drawn }, round: where });
    update(drawn.round);
  }

  // 1. Choose a file.

  /** Take `file` as the page's one MIDI file, from `picker`, or dropped, so the other tab's picker
   * lets go of the file it showed. */
  async function choose(file: File | undefined, picker?: HTMLInputElement) {
    if (!file) {
      return;
    }
    if (!/\.midi?$/i.test(file.name)) {
      problem(`${file.name} isn't a .mid or .midi file`);
      return;
    }
    const bytes = new Uint8Array(await file.arrayBuffer());
    if (works("open")) {
      say("");
    }
    // The downloads count this visit's, so another file, or the same again, never takes a name
    // given before; only "Delete my file now" starts the count again.
    startOver({ downloads: now.current.downloads, file: { name: file.name, bytes } });
    problem("");
    set({ deleted: "" });
    letGo("#midi, #remap-midi", picker);
    nameApplied();
  }

  /** Hold nothing of the file before, whose calls never come back to open the kits or move on. */
  function startOver(changes: Partial<Page>) {
    moving.current = false;
    set({ ...fresh(), step: "file", ...changes });
  }

  /** Empty each of the file pickers `pickers` but `picker`. */
  function letGo(pickers: string, picker?: HTMLInputElement) {
    for (const other of document.querySelectorAll<HTMLInputElement>(pickers)) {
      if (other !== picker) {
        other.value = "";
      }
    }
  }

  // 2. Kits.

  async function loadKits() {
    const maps = await ask("list_maps");
    if (failed(maps)) {
      return;
    }
    const kits = { from: kitOptions(maps, true), to: kitOptions(maps, false) };
    const first = { from: kits.from[0]!.value, to: kits.to[0]!.value, apart: false };
    set({ kits, chosen: { reperform: first, remap: first } });
  }

  /** Choose a kit of `tab`: the kit to play the file follows the one it came from until it is
   * chosen itself. A remap's answers are for the kits they were given with, so it starts afresh. */
  function chooseKit(tab: KitsTab, side: "from" | "to", kit: string) {
    const { chosen } = now.current;
    const { apart } = chosen[tab];
    const kits = side === "to" ? { to: kit, apart: true } : apart ? { from: kit } : { from: kit, to: kit };
    set({ chosen: { ...chosen, [tab]: { ...chosen[tab], ...kits } } });
    if (tab === "remap") {
      set({ remap: remapAfresh() });
    }
  }

  function kitsOf(tab: KitsTab) {
    const { from, to } = now.current.chosen[tab];
    return { from_map: from, to_map: to };
  }

  function kitName(kit: string | null): string | null {
    return now.current.kits.to.find(({ value }) => value === kit)?.label ?? kit;
  }

  /** Open the chosen file in a new session, with the kits chosen and any tempo or track given. */
  async function openSong() {
    const { file, open } = now.current;
    say("Opening the song");
    const kits = kitsOf("reperform");
    await ask("reset");
    const reply = await ask("open_session", { name: file!.name, ...kits, ...open }, file!.bytes);
    if (failed(reply)) {
      return;
    }
    const session: string | null = reply.session_id ?? null;
    const table: Section[] = reply.sections ?? [];
    set({
      session,
      table,
      bars: reply.summary?.bars ?? 0,
      toKit: reply.to_kit ?? null,
      rounds: {},
      sent: {},
      groupsAsked: new Set(),
      decisions: reply.decisions,
      reached: "kits",
    });
    if (session) {
      countAsked("kits");
    }
    nameApplied();
    say(session ? `Opened: ${reply.summary.bars} bars in ${table.length} sections.` : "");
    await go("check");
  }

  /** Count questions as asked, each once. */
  function countAsked(...questions: string[]) {
    set({ asked: new Set([...now.current.asked, ...questions]) });
  }

  // 3. Check, one batch.

  /** Each open request's form, an unmapped note's choices the articulations of the kit that read
   * it. */
  async function requestForms(decisions: Reply[], about = theFile): Promise<Asked> {
    const forms: Asked["forms"] = [];
    for (const request of decisions) {
      const unmapped = request.kind === "unmapped_notes";
      const extra = unmapped ? await ask("kit_articulations", { map: request.details.kit }, undefined, about) : {};
      forms.push({ message: request.message, fields: form(request, extra.error ? {} : extra) });
    }
    return { at: ++draws.current, forms, values: startValues(forms.flatMap(({ fields }) => fields)) };
  }

  async function drawCheck() {
    set({ check: await requestForms(now.current.decisions) });
  }

  function answerCheck(name: string, value: string | boolean) {
    const { check } = now.current;
    set({ check: { ...check!, values: { ...check!.values, [name]: value } } });
  }

  async function confirmCheck() {
    const { check, decisions, open, session } = now.current;
    if (!decisions.length) {
      countAsked("check");
      await go("drummer");
      return;
    }
    const { call, args } = batch(decisions, check!.values);
    if (call === "open_session") {
      set({ open: { ...open, ...args } });
      await work("open", openSong);
      return;
    }
    const reply = await ask(call, { session_id: session, ...args });
    if (failed(reply)) {
      return;
    }
    set({ decisions: reply.decisions });
    if (reply.decisions.length) {
      await drawCheck();
      return;
    }
    countAsked("check");
    await go("drummer");
  }

  // 4. Drummer, the song-wide round.

  function remember(styled: Reply) {
    set({ defaults: styled.defaults, drummer: styled.style, song: styled.controls, seed: styled.seed });
  }

  /** The vocabulary's rows, asked of the worker once. */
  async function vocabulary(): Promise<Reply | null> {
    if (!now.current.presets) {
      const reply = await ask("presets");
      set({ presets: failed(reply) ? null : reply });
    }
    return now.current.presets;
  }

  function songContext() {
    const { presets, song, defaults, drummer, sent } = now.current;
    return { presets, song, defaults, style: drummer, before: sent.song ?? [] };
  }

  async function drawDrummer() {
    const styled = await ask("set_style", { session_id: now.current.session });
    if (failed(styled)) {
      return;
    }
    const presets = await vocabulary();
    if (!presets) {
      return;
    }
    remember(styled);
    const resolved = { ...styled.defaults, ...styled.controls, style: styled.style };
    drawRound({
      key: "song",
      id: "song",
      tabs: songTabs(presets, resolved) as Tab[],
      fineTune: fineTune(SONG_CONTROLS, resolved) as Field[],
    });
  }

  /** Send the song-wide round's draft: its style as it stands, its answers, and of Fine-tune the
   * controls moved. Gives the echo, or the failed reply. */
  async function sendSong(tabs: Tab[], draft: Draft) {
    const { controls, set: names } = songControls(tabs, draft, songContext());
    const replies: Reply[] = [];
    for (const { call, args } of songCalls(controls as Reply, now.current.drummer)) {
      const reply = await ask(call, { session_id: now.current.session, ...args });
      if (failed(reply)) {
        return reply;
      }
      replies.push(reply);
    }
    const [styled, tuned] = replies;
    remember({ ...styled, controls: tuned.song.controls });
    // shortcut: groups applied before keep the rows they took over the song's tightness and feel
    // then; apply them again here if they should follow a later song-wide answer.
    set({ sent: { ...now.current.sent, song: names } });
    countAsked(...tabs.map((tab) => tab.id));
    const { table } = now.current;
    const firsts = groupsOf(table).map((group) => table.find((section) => section.group === group)!.start);
    return echo(replies, firsts as Reply);
  }

  // 5. Sections, their edits and each repeat group's round.

  /** Draw the sections, with the one that starts at `start` selected, or the first if none does. */
  async function drawSections(start = now.current.selected) {
    const reply = await ask("get_sections", { session_id: now.current.session });
    if (failed(reply) || !(await vocabulary())) {
      return;
    }
    const sections: Section[] = reply.sections;
    const selected = sections.some((section) => section.start === start) ? start : sections[0]!.start;
    set({ sections: reply, sectionsDrawn: ++draws.current, table: sections, selected, seed: reply.seed });
    drawGroup();
  }

  function selectedSection(): Section {
    const { sections, selected } = now.current;
    return sections.sections.find((section: Section) => section.start === selected);
  }

  function groupContext(group: string) {
    const { presets, sections, defaults, sent } = now.current;
    const members = membersOf(sections, group);
    return { presets, song: sections.controls, defaults, members, before: sent[group] ?? {} };
  }

  function drawGroup() {
    const { sections, presets, defaults, rounds, drawn } = now.current;
    const { group } = selectedSection();
    const members: Section[] = membersOf(sections, group);
    const questions = groupTabs(sections, group, presets, defaults) as Tab[];
    if (!questions.length) {
      // A group whose sections ask nothing has no round: they play no notes.
      set({ round: null, drawn: { ...drawn, group: undefined } });
      return;
    }
    const resolved = resolvedOf(members[0], sections.controls, defaults);
    const most = Math.max(...members.map((section) => mostRamp(section.bars)));
    // Its Ramp tabs, kept in its draft, then any Ramp question due that no round shows yet.
    const ramps = rounds[group]?.draft?.ramps ?? [];
    drawRound({
      key: group,
      id: `group-${groupsOf(sections.sections).indexOf(group)}`,
      tabs: [...questions, ...ramps, ...dueRamps()],
      fineTune: fineTune(GROUP_CONTROLS, resolved, most) as Field[],
    });
  }

  /** The Ramp tabs due, both of whose groups are asked about (ADR 0108), that no round's draft
   * holds yet. */
  function dueRamps(): Tab[] {
    const { rounds, sections, groupsAsked, presets, defaults } = now.current;
    const held = new Set(Object.values(rounds).flatMap(({ draft }) => (draft?.ramps ?? []).map((tab) => tab.id)));
    const due = rampTabs(sections, groupsAsked, presets, defaults) as Tab[];
    return due.filter((tab) => !held.has(tab.id));
  }

  /** Send a group's round's draft. Gives the echo, or the failed reply. */
  async function sendGroup(group: string, tabs: Tab[], draft: Draft) {
    const { controls, set: names } = groupControls(tabs, draft, groupContext(group));
    const replies: Reply[] = [];
    for (const { call, args } of groupCalls(controls)) {
      const reply = await ask(call, { session_id: now.current.session, ...args });
      if (failed(reply)) {
        return reply;
      }
      replies.push(reply);
    }
    const { sent, groupsAsked } = now.current;
    set({ sent: { ...sent, [group]: names }, groupsAsked: new Set([...groupsAsked, group]) });
    countAsked(...tabs.map((tab) => tab.id));
    // The sections as they now are, which say what ramp questions are due.
    const reply = await ask("get_sections", { session_id: now.current.session });
    if (!failed(reply)) {
      set({ sections: reply });
    }
    return echo(replies);
  }

  /** Draw the sections afresh with the one that starts at `start` selected, then move focus. */
  async function pick(start: number, selector: string) {
    await drawSections(start);
    draw({});
    focus(selector);
  }

  async function edit(op: "split" | "merge" | "move" | "rename", fields: HTMLFormElement) {
    const section = selectedSection();
    const values = Object.fromEntries(new FormData(fields));
    const change = sectionEdit(op, section, values);
    const reply = await ask("update_sections", { session_id: now.current.session, ops: [change] });
    if (failed(reply)) {
      return;
    }
    const { sections } = now.current.sections;
    set({
      sent: keptAfterEdit(now.current.sent, sections, reply.sections),
      rounds: roundsAfterEdit(now.current.rounds, sections, reply.sections),
    });
    const before = sections[sections.findIndex(({ start }: Section) => start === section.start) - 1];
    const start = { merge: before?.start, move: change.to }[op as string] ?? section.start;
    say(`The sections are changed: ${reply.sections.length} sections.`);
    await pick(start, '#section-strip [aria-pressed="true"]');
  }

  async function anotherTake() {
    const { start, label, take } = selectedSection();
    const reply = await ask("render", { session_id: now.current.session, section_ids: [start], take: take + 1 });
    if (failed(reply) || waits(reply)) {
      return;
    }
    say(`Take ${take + 1} of ${label}.`);
    await pick(start, "#another-take");
  }

  async function songTake() {
    const styled = await ask("set_style", { session_id: now.current.session, seed: now.current.seed + 1 });
    if (failed(styled)) {
      return;
    }
    remember(styled);
    say(`A new take of the song, seed ${styled.seed}.`);
  }

  function nextGroup() {
    const { sections } = now.current.sections;
    const groups = groupsOf(sections);
    const next = groups[groups.indexOf(selectedSection().group) + 1];
    return pick(sections.find((section: Section) => section.group === next).start, "#group-title");
  }

  // 6. Review.

  async function drawReview() {
    set({ said: [], reviewed: false });
    const reply = await ask("render", { session_id: now.current.session });
    if (failed(reply) || waits(reply)) {
      return;
    }
    set({ said: reply.sections, summary: reply.summary, reviewed: true });
  }

  /** Go back to the round of `key` to change its answers. */
  function changeAnswers(key: string) {
    if (key === "song") {
      return moveOn(`answers-${key}`, false, () => go("drummer"));
    }
    set({ selected: membersOf(now.current.sections, key)[0].start });
    return moveOn(`answers-${key}`, false, () => go("sections"));
  }

  // 7. Download.

  async function download() {
    const out = await ask("download", { session_id: now.current.session });
    if (!(out instanceof Uint8Array)) {
      if (!failed(out) && !waits(out)) {
        problem("The engine gave no file; start over.");
      }
      return;
    }
    set({ saved: `Saved as ${save(out, "humanized")}.` });
  }

  /** Give the browser `bytes` to save, named after the file `name` they were `made` of and this
   * visit's count, by a Blob URL revoked 10 seconds after the download starts (ADR 0121). Gives the
   * name. */
  function save(
    bytes: Uint8Array,
    made: "humanized" | "remapped" | "converted",
    name = now.current.file!.name,
    ext: keyof typeof TYPES = "mid",
  ): string {
    const downloads = now.current.downloads + 1;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([bytes as BlobPart], { type: TYPES[ext] }));
    link.download = downloadName(name, downloads, made, ext);
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), REVOKE_MS);
    set({ downloads, urls: [...now.current.urls, link.href] });
    return link.download;
  }

  // Remap, the second tab: a file, its kits, the requests that came up and the download. It keeps no
  // session, so each call sends the file with every answer so far (ADRs 0131 and 0133).

  /** The remap's arguments: the file's name, its kits and every answer so far. */
  function remapArgs() {
    const { file, remap } = now.current;
    return { name: file!.name, ...kitsOf("remap"), ...remap.answers };
  }

  function changeRemap(changes: Partial<Page["remap"]>) {
    set({ remap: { ...now.current.remap, ...changes } });
  }

  function answerRemap(name: string, value: string | boolean) {
    const { asked } = now.current.remap;
    changeRemap({ asked: { ...asked!, values: { ...asked!.values, [name]: value } } });
  }

  /** Remap the file with the answers given so far, and show the requests still open, or what to
   * listen for and the download. */
  async function remapSong() {
    const { file, remap } = now.current;
    changeRemap({ answers: remapAnswers(remap.answers, remap.decisions, remap.asked?.values ?? {}) });
    say("Remapping the file");
    const reply = await ask("remap", remapArgs(), file!.bytes);
    // A kit chosen while the engine worked, after either call, has started the remap afresh, and
    // what came back is of what came before, so none of it is shown. A file chosen since drops it.
    if (now.current.remap.id !== remap.id) {
      return;
    }
    if (failed(reply)) {
      return;
    }
    const asked = await requestForms(reply.decisions);
    if (now.current.remap.id !== remap.id) {
      return;
    }
    const open: number = reply.decisions.length;
    draw({
      remap: { ...now.current.remap, decisions: reply.decisions, summary: reply.summary ?? null, asked, done: !open },
    });
    if (open) {
      say(`${count(open, "question")} came up: answer below, then remap.`);
      return;
    }
    const { written, dropped, to_kit: toKit } = reply.summary;
    const left = dropped ? `, ${count(dropped, "note")} left out` : "";
    say(`Remapped: ${count(written, "note")} in ${kitName(toKit)}${left}.`);
    focus("#remap-get");
  }

  async function downloadRemap() {
    const { file, remap } = now.current;
    const out = await ask("remap", { ...remapArgs(), download: true }, file!.bytes);
    if (now.current.remap.id !== remap.id) {
      return;
    }
    if (!(out instanceof Uint8Array)) {
      if (!failed(out)) {
        problem("The engine gave no file; start over.");
      }
      return;
    }
    changeRemap({ saved: `Saved as ${save(out, "remapped")}.` });
  }

  // Guitar Pro, the third tab: a .gp of its own, what plays each track, the requests that came up and
  // the zip of MIDI files. Like a remap, it keeps no session, and each call sends the file with every
  // answer so far (ADRs 0189 and 0190).

  function changeGp(changes: Partial<Page["gp"]>) {
    set({ gp: { ...now.current.gp, ...changes } });
  }

  /** Take `file` as the tab's one file, from `picker`, or dropped, and show its tracks, each with the
   * first guess at what plays it. */
  async function chooseGp(file: File | undefined, picker?: HTMLInputElement) {
    if (!file) {
      return;
    }
    if (!/\.gp$/i.test(file.name)) {
      problem(`${file.name} isn't a .gp file: save it as one in Guitar Pro 7 or later`);
      return;
    }
    const bytes = new Uint8Array(await file.arrayBuffer());
    set({ gp: { ...gpAfresh(), file: { name: file.name, bytes } }, deleted: "" });
    letGo("#gp-score", picker);
    problem("");
    await work("gp-score", () => readTracks(file.name, bytes), theGp);
  }

  async function readTracks(name: string, bytes: Uint8Array) {
    say("Reading the file");
    const reply = await ask("gp_tracks", { name }, bytes, theGp);
    if (failed(reply)) {
      return;
    }
    const tracks: GpTrack[] = reply.tracks;
    const choices = tracks.map(({ guess }) => guess ?? now.current.drumKit);
    const guitars = reply.guitars.map(({ id, name }: { id: string; name: string }) => ({ value: id, label: name }));
    changeGp({ tracks, guitars, choices });
    say(`${count(tracks.length, "track")}: choose what plays each, then convert.`);
  }

  /** Choose what plays a track. What was asked or answered about it was for what played it before. A
   * kit is also the guess for the drum tracks that have none yet. */
  function chooseInstrument(track: number, instrument: string) {
    const { gp, drumKit } = now.current;
    const kit = gp.tracks[track]!.drums && instrument !== SKIP ? instrument : drumKit;
    const choices = gp.choices.map((choice, at) => (at === track ? instrument : choice || kit));
    const others = <T>(all: Record<number, T>): Record<number, T> => {
      const { [track]: _, ...kept } = all;
      return kept;
    };
    const { answers, decisions, asked, refused } = gp;
    changeGp({
      id: Symbol("gp"),
      choices,
      answers: others(answers),
      decisions: others(decisions),
      asked: others(asked),
      refused: others(refused),
      made: null,
      saved: "",
    });
    set({ drumKit: kit });
    say("");
    problem("");
  }

  function answerGp(track: number, name: string, value: string | boolean) {
    const { asked } = now.current.gp;
    const each = asked[track]!;
    changeGp({ asked: { ...asked, [track]: { ...each, values: { ...each.values, [name]: value } } } });
  }

  /** The conversion's arguments: the file's name, and what plays each track that isn't skipped, with
   * every answer so far. */
  function gpArgs() {
    const { file, choices, answers } = now.current.gp;
    const played = choices.flatMap((instrument, at) =>
      instrument === SKIP ? [] : [[at, { instrument, ...answers[at] }]],
    );
    return { name: file!.name, choices: Object.fromEntries(played) };
  }

  /** Convert the song with the answers given so far, and show the tracks to choose another instrument
   * for and the requests still open, or what was changed and the download. */
  async function convertGp() {
    const { gp } = now.current;
    const answers = { ...gp.answers };
    for (const [at, { values }] of Object.entries(gp.asked)) {
      answers[Number(at)] = remapAnswers(answers[Number(at)] ?? {}, gp.decisions[Number(at)]!, values);
    }
    changeGp({ answers });
    problem("");
    say("Converting the song");
    const reply = await ask("gp_to_midi", gpArgs(), gp.file!.bytes, theGp);
    if (failed(reply)) {
      return;
    }
    const decisions: Page["gp"]["decisions"] = {};
    const asked: Page["gp"]["asked"] = {};
    for (const { track, requests } of reply.decisions) {
      decisions[track] = requests;
      asked[track] = await requestForms(requests, theGp);
    }
    const refused: Page["gp"]["refused"] = Object.fromEntries(
      reply.refused.map(({ track, why }: { track: number; why: string }) => [track, why]),
    );
    const open = Object.values(decisions).flat().length;
    const [first] = Object.keys(refused);
    const made = open || first ? null : reply;
    draw({ gp: { ...now.current.gp, decisions, asked, refused, made } });
    say(
      made
        ? `Converted: ${count(reply.files, "MIDI file")}.`
        : open
          ? `${count(open, "question")} came up: answer below, then convert.`
          : "",
    );
    if (first) {
      const said = `${count(reply.refused.length, "track")} can't be played as chosen: choose another instrument below.`;
      problem(said, `#gp-track-${first}-refused`, `#gp-track-${first}`);
    }
    if (made) {
      focus("#gp-get");
    }
  }

  async function downloadGp() {
    const out = await ask("gp_to_midi", { ...gpArgs(), download: true }, now.current.gp.file!.bytes, theGp);
    if (!(out instanceof Uint8Array)) {
      if (!failed(out)) {
        problem("The engine gave no file; start over.");
      }
      return;
    }
    changeGp({ saved: `Saved as ${save(out, "converted", now.current.gp.file!.name, "zip")}.` });
  }

  // MIDI to Guitar Pro, the tab's other form: a row for each MIDI file, its track and what played it,
  // the requests and refusals under their rows, and one .gp. Each call sends every row's file, one
  // after another, with every answer so far (ADR 0194).

  /** Show one of the tab's forms, each keeping what it holds while the other is shown. */
  function showGpForm(form: GpForm) {
    set({ gpForm: form });
    say("");
    problem("");
    if (form === "toGp") {
      loadInstruments();
    }
  }

  async function loadInstruments() {
    if (now.current.instruments) {
      return;
    }
    const reply = await ask("gp_instruments", {}, undefined, () => null);
    if (!failed(reply)) {
      set({ instruments: reply });
    }
  }

  function changeToGp(changes: Partial<Page["toGp"]>) {
    set({ toGp: { ...now.current.toGp, ...changes } });
  }

  /** `changes` to the form, which drop the result, a reply still to come, and what was said of them. */
  function unmake(changes: Partial<Page["toGp"]>) {
    changeToGp({ id: Symbol("to-gp"), ...changes, made: null, saved: "" });
    say("");
    problem("");
  }

  /** The rows, with no result. The tracks `touched` lose their unclear beats' answers and the questions
   * of each of their rows, since a row joined or left them or changed what they hold. Where the files
   * `moved`, one chosen or gone, every other track loses those answers too, and its question about
   * them: a file with no time signature takes the others' (ADR 0195), so its bar lines may move. */
  function changeRows(rows: GpRow[], touched: string[], moved = false) {
    const afresh = rows.map((row) => {
      const mine = touched.includes(row.named);
      if (!mine && !moved) {
        return row;
      }
      const { grids: _, ...answers } = row.answers;
      // The engine asks about a track's beats only once its kits' questions are answered, so alone.
      const asks = mine || row.decisions.some(({ kind }) => kind === "ambiguous_bars");
      return { ...row, answers, ...(asks && { decisions: [], asked: null }) };
    });
    unmake({ rows: afresh });
  }

  function addRow() {
    loadInstruments();
    const key = rowKeys.current++;
    changeRows([...now.current.toGp.rows, rowAfresh(key)], []);
    // Drawn, so that it can take the focus.
    draw({});
    focus(`#to-gp-${key}-clip`);
  }

  function removeRow(key: number) {
    const { rows } = now.current.toGp;
    const gone = rows.find((row) => row.key === key);
    changeRows(
      rows.filter((row) => row !== gone),
      gone ? [gone.named] : [],
      true,
    );
  }

  /** Change the row `key`, which drops its answers and what was asked or refused of it, and settles
   * its name. */
  function changeRow(key: number, changes: Partial<GpRow>) {
    const { rows } = now.current.toGp;
    const before = rows.find((row) => row.key === key);
    if (!before) {
      return;
    }
    const after = { ...kept(before), ...changes };
    const changed = rows.map((row) => (row === before ? { ...after, named: after.track } : row));
    changeRows(changed, [before.named, after.track], "file" in changes);
  }

  /** A row's track name as it is typed, which drops the result alone: a name it passes through on
   * the way is no change to that track. */
  function nameRow(key: number, track: string) {
    const rows = now.current.toGp.rows.map((row) => (row.key === key ? { ...row, track } : row));
    unmake({ rows });
  }

  /** Each name typed since it was last settled, as a change to its row, once the form is sent: left,
   * its field moves nothing on the page under the pointer. Convert's click settles them, drawn
   * before the browser checks the form's fields, so a question they drop isn't asked first. */
  function settleNames() {
    const { rows } = now.current.toGp;
    const renamed = rows.filter(({ track, named }) => track !== named);
    if (renamed.length) {
      const changed = rows.map((row) => (renamed.includes(row) ? { ...kept(row), named: row.track } : row));
      changeRows(changed, renamed.flatMap(({ track, named }) => [track, named]));
    }
  }

  /** Take `file` as the row's, its name the track's until another is given. */
  async function chooseRowFile(key: number, file: File | undefined) {
    if (!file) {
      return;
    }
    if (!/\.midi?$/i.test(file.name)) {
      problem(`${file.name} isn't a .mid or .midi file`);
      return;
    }
    const bytes = new Uint8Array(await file.arrayBuffer());
    const row = now.current.toGp.rows.find((each) => each.key === key);
    const named = !row?.track || row.track === stem(row.file?.name);
    changeRow(key, { file: { name: file.name, bytes }, ...(named && { track: stem(file.name) }) });
    set({ deleted: "" });
  }

  /** What played a row: a drum kit takes the last one chosen, and a guitar or the bass its standard
   * tuning. */
  function chooseRowType(key: number, type: string) {
    const { instruments, drumKit, toGp } = now.current;
    const strung = type === "bass" ? instruments?.bass : instruments?.guitars.find(({ id }: Reply) => id === type);
    const kit = toGp.rows.find((row) => row.key === key)?.kit || drumKit;
    changeRow(key, { type, kit: type === DRUMS ? kit : "", tuning: strung?.standard ?? "" });
  }

  /** A row's kit, which also fills the drum rows that have none. */
  function chooseRowKit(key: number, kit: string) {
    changeRow(key, { kit });
    const rows = now.current.toGp.rows.map((row) => (row.type === DRUMS && !row.kit ? { ...row, kit } : row));
    changeToGp({ rows });
    set({ drumKit: kit });
  }

  function answerRow(key: number, name: string, value: string | boolean) {
    const rows = now.current.toGp.rows.map(({ asked, ...row }) => ({
      ...row,
      asked: row.key === key && asked ? { ...asked, values: { ...asked.values, [name]: value } } : asked,
    }));
    changeToGp({ rows });
  }

  function setBpm(bpm: string) {
    unmake({ bpm });
  }

  /** The song's changes, with no result, and none of their problems. Where the bar lines `moved`,
   * every track loses its unclear beats' answers and the questions of each of its rows, as a row
   * changed drops its track's, and every row what was refused of it, which names a bar as they
   * counted it; a tempo drops the result alone, as the BPM does. */
  function changeChanges(changes: GpChange[], moved: boolean) {
    const cleared = changes.map((change) => ({ ...change, problem: null }));
    unmake({ changes: cleared });
    if (moved) {
      const rows = now.current.toGp.rows.map((row) => ({ ...row, refused: "" }));
      changeRows(rows, rows.map(({ named }) => named));
    }
  }

  function addChange() {
    const key = rowKeys.current++;
    changeChanges([...now.current.toGp.changes, changeAfresh(key)], false);
    // Drawn, so that it can take the focus.
    draw({});
    focus(`#to-gp-change-${key}-bar`);
  }

  function removeChange(key: number) {
    const { changes } = now.current.toGp;
    const gone = changes.find((change) => change.key === key);
    changeChanges(
      changes.filter((change) => change !== gone),
      gone !== undefined && moves(gone),
    );
  }

  /** Change the change `key`: another kind starts with no value. */
  function changeChange(key: number, changes: Partial<GpChange>) {
    const before = now.current.toGp.changes.find((change) => change.key === key);
    if (!before) {
      return;
    }
    const after = { ...before, ...changes, ...(changes.kind && changes.kind !== before.kind && { value: "" }) };
    const all = now.current.toGp.changes.map((change) => (change === before ? after : change));
    changeChanges(all, moves(before) || moves(after));
  }

  /** The conversion's arguments: the tempo, the song's changes, each by its bar from 0, and each row's
   * file by its name and size, its track, what played it and every answer so far. */
  function toGpArgs() {
    const { bpm, rows, changes } = now.current.toGp;
    const given = (kind: string, read: (value: string) => unknown) =>
      Object.fromEntries(changes.filter((change) => change.kind === kind).map(({ bar, value }) => [Number(bar) - 1, read(value)]));
    const times = given("time", (value) => value.split("/").map(Number));
    const bpms = given("tempo", Number);
    return {
      bpm: Number(bpm),
      ...(changes.some(({ kind }) => kind === "time") && { times }),
      ...(changes.some(({ kind }) => kind === "tempo") && { bpms }),
      rows: rows.map(({ file, track, type, kit, tuning, answers }) => ({
        ...{ name: file!.name, size: file!.bytes.length, track },
        instrument: type === DRUMS ? kit : type,
        ...(tuning && { tuning }),
        ...answers,
      })),
    };
  }

  /** Every row's file, one after another, as `midi_to_gp` takes them. */
  function toGpBytes(): Uint8Array {
    const files = now.current.toGp.rows.map(({ file }) => file!.bytes);
    const all = new Uint8Array(files.reduce((sum, { length }) => sum + length, 0));
    files.reduce((at, bytes) => (all.set(bytes, at), at + bytes.length), 0);
    return all;
  }

  /** Convert the rows with the answers given so far, and show the rows to change and the requests
   * still open, each under its row, or what was changed and the download. */
  async function convertToGp(event: SubmitEvent) {
    event.preventDefault();
    settleNames();
    const { toGp } = now.current;
    const problems = changeProblems(toGp.changes);
    const wrong = toGp.changes.find(({ key }) => problems[key]);
    if (wrong) {
      draw({ toGp: { ...toGp, changes: toGp.changes.map((change) => ({ ...change, problem: problems[change.key] ?? null })) } });
      const id = `#to-gp-change-${wrong.key}`;
      const said = `${count(Object.keys(problems).length, "change")} can't be made as given: see below.`;
      problem(said, `${id}-problem`, `${id}-${problems[wrong.key]!.field}`);
      return;
    }
    const missing = toGp.rows.find(({ file }) => !file);
    if (missing) {
      changeToGp({ rows: toGp.rows.map((row) => ({ ...row, missing: !row.file })) });
      const clip = `#to-gp-${missing.key}-clip`;
      problem(`Choose a MIDI file for row ${toGp.rows.indexOf(missing) + 1}.`, `${clip}-problem`, clip);
      return;
    }
    await work("to-gp-run", sendRows, theToGp);
  }

  async function sendRows() {
    const { toGp } = now.current;
    const rows = toGp.rows.map((row) =>
      row.asked ? { ...row, answers: remapAnswers(row.answers, row.decisions, row.asked.values) } : row,
    );
    changeToGp({ rows });
    problem("");
    say("Converting the files");
    const reply = await ask("midi_to_gp", toGpArgs(), toGpBytes(), theToGp);
    if (failed(reply)) {
      return;
    }
    const asked: Record<number, Asked> = {};
    for (const { row, requests } of reply.decisions) {
      asked[row] = await requestForms(requests, theToGp);
    }
    const refused: Record<number, string> = Object.fromEntries(
      reply.refused.map(({ row, why }: { row: number; why: string }) => [row, why]),
    );
    const answered = now.current.toGp.rows.map((row, at) => ({
      ...row,
      decisions: reply.decisions.find((each: Reply) => each.row === at)?.requests ?? [],
      asked: asked[at] ?? null,
      refused: refused[at] ?? "",
    }));
    const open = answered.flatMap(({ decisions }) => decisions).length;
    const first = answered.find((row) => row.refused);
    const made = open || first ? null : reply;
    draw({ toGp: { ...now.current.toGp, rows: answered, made } });
    say(
      made
        ? `Converted: ${count(reply.tracks, "track")} in one Guitar Pro file.`
        : open
          ? `${count(open, "question")} came up: answer below, then convert.`
          : "",
    );
    if (first) {
      // An Other row has no tuning to choose.
      const tuned = answered.some(({ refused, tuning }) => refused && tuning);
      const another = tuned ? "tuning or type" : "type";
      const said = `${count(reply.refused.length, "row")} can't be played as chosen: choose another ${another} below.`;
      problem(said, `#to-gp-${first.key}-refused`, `#to-gp-${first.key}-${first.tuning ? "tuning" : "type"}`);
    }
    if (made) {
      focus("#to-gp-get");
    }
  }

  async function downloadToGp() {
    const out = await ask("midi_to_gp", { ...toGpArgs(), download: true }, toGpBytes(), theToGp);
    if (!(out instanceof Uint8Array)) {
      if (!failed(out)) {
        problem("The engine gave no file; start over.");
      }
      return;
    }
    const [{ file }] = now.current.toGp.rows as [GpRow];
    changeToGp({ saved: `Saved as ${save(out, "converted", file!.name, "gp")}.` });
  }

  // Delete my file now, each tab's.

  function deleteFile() {
    now.current.urls.forEach((url) => URL.revokeObjectURL(url));
    const { file, gp, toGp, chosen } = now.current;
    const { reperform, remap } = chosen;
    const held = [file, gp.file, ...toGp.rows.map((row) => row.file)].filter(Boolean).length;
    startOver({
      engine: engineState({}),
      saved: "",
      chosen: { reperform: { ...reperform, apart: false }, remap: { ...remap, apart: false } },
      gp: gpAfresh(),
      toGp: toGpAfresh(),
      urls: [],
    });
    letGo('input[type="file"]');
    startEngine();
    // Starting again from step 1, as the dialog says, on the first tab.
    showTab("reperform");
    show("file");
    // Apart from the status, which the new engine's progress takes over, until a file is chosen.
    const [gone, them] = held > 1 ? ["files are", "them"] : ["file is", "it"];
    set({ deleted: `Your ${gone} deleted: the engine that held ${them} has ended, and starts again.` });
  }

  /** A form's `task` as the work of its `button`, its fields sent by no page load. */
  const sends = (button: string, task: () => Promise<void>, about = theFile) => (event: SubmitEvent) => {
    event.preventDefault();
    return work(button, task, about);
  };

  return {
    page,
    works,
    dialogs: { applied, more, deleting, mode },
    openDialog,
    showTab,
    moveOn,
    go,
    update,
    answerCameUp,
    choose,
    chooseKit,
    kitName,
    openSong: sends("open", openSong),
    answerCheck,
    confirmCheck: sends("confirm", confirmCheck),
    pick,
    edit: (op: Parameters<typeof edit>[0], event: SubmitEvent<HTMLFormElement>) =>
      sends(op, () => edit(op, event.currentTarget))(event),
    anotherTake: () => work("another-take", anotherTake),
    songTake: () => work("song-take", songTake),
    nextGroup,
    changeAnswers,
    download: () => work("get", download),
    answerRemap,
    remapSong: sends("remap-run", remapSong, theRemap),
    downloadRemap: () => work("remap-get", downloadRemap, theRemap),
    chooseGp,
    chooseInstrument,
    answerGp,
    convertGp: sends("gp-run", convertGp, theGp),
    downloadGp: () => work("gp-get", downloadGp, theGp),
    showGpForm,
    addRow,
    removeRow,
    chooseRowFile,
    chooseRowType,
    chooseRowKit,
    nameRow,
    settleNames: () => flushSync(settleNames),
    chooseTuning: (key: number, tuning: string) => changeRow(key, { tuning }),
    answerRow,
    setBpm,
    addChange,
    removeChange,
    changeChange,
    convertToGp,
    downloadToGp: () => work("to-gp-get", downloadToGp, theToGp),
    deleteFile,
  };
}

/** The line a round shows: applied or not yet; what it applied is behind "Last applied". */
export function stateOf(kept: Kept | undefined, round: Round): string {
  return kept?.applied === signature(round.tabs, kept?.draft)
    ? "✓ Applied"
    : "Not applied yet: applies when you move on.";
}
