// A round of questions as it stands on screen (ADR 0124): the answer chosen of each question, "your
// call" until another is, what its controls hold, and which of them were moved, since only those
// are sent (ADR 0120). It sends nothing: its answers are a draft, which the page keeps on every
// change and applies when the user moves on. It touches no DOM, so `node --test` loads it.

import { touchedControls } from "./forms.js";
import type { Controls, Draft, Field, Tab, Value, Values } from "./types";

/** The last answer of every question, which opens its own controls under it. */
export const BY_HAND = {
  label: "Set it by hand",
  description: "this question's controls, from where the section is now",
};

export interface Round {
  /** "song", or its group. */
  key: string;
  /** What its elements' ids start with. */
  id: string;
  tabs: Tab[];
  /** The questions that came up since it was drawn, until they are answered. */
  fresh: string[];
  fineTune: Field[];
  answered: Record<string, number>;
  /** What "Set it by hand"'s controls hold and which were moved, by question. */
  hand: Record<string, { values: Values; moved: string[] }>;
  /** The same of Fine-tune's. */
  fine: { values: Values; moved: string[] };
  /** What it says in place of whether it is applied, until its next change. */
  said: string | null;
}

/** `value` as a slider holds it: within its ends, on its nearest step. */
function snapped({ min = 0, max = 1, step = 1 }: Field, value: number): string {
  const size = Number(step);
  const near = min + Math.round((Math.min(Math.max(value, min), max) - min) / size) * size;
  return String(Number(near.toFixed(String(step).split(".")[1]?.length ?? 0)));
}

/** `value` as the field's input holds it. */
function held(field: Field, value: Value | undefined): string | boolean {
  if (field.type === "checkbox") {
    return value === true;
  }
  return field.type === "range" ? snapped(field, Number(value)) : String(value ?? "");
}

/** What the inputs of `fields` hold before any change. */
export function startValues(fields: Field[]): Values {
  return Object.fromEntries(
    fields.flatMap((field) => {
      if (field.fields) {
        return Object.entries(startValues(field.fields));
      }
      const first = field.type === "select" ? field.options?.[0]?.value : undefined;
      const value = field.type === "checkbox" ? field.checked : (field.value ?? first);
      return field.name && field.type !== "button" ? [[field.name, held(field, value)]] : [];
    }),
  );
}

/** What the inputs of `fields` hold with `values` over it, but for the names in `skip`. */
function over(holds: Values, fields: Field[], values: Controls, skip: string[] = []): Values {
  const changed = fields.filter(({ name = "" }) => name in values && !skip.includes(name));
  return { ...holds, ...Object.fromEntries(changed.map((field) => [field.name, held(field, values[field.name!])])) };
}

function controls(fields: Field[], moved: Controls = {}) {
  return { values: over(startValues(fields), fields, moved), moved: Object.keys(moved) };
}

/** A round as drawn from the answers of its `draft`, or with none given yet. */
export function startRound(
  { key, id, tabs, fineTune }: Pick<Round, "key" | "id" | "tabs" | "fineTune">,
  draft?: Draft,
): Round {
  const chosen = (tab: Tab) => {
    const kept = draft?.answered[tab.id] ?? -1;
    return kept >= 0 && kept <= tab.answers.length ? kept : tab.answers.length - 1;
  };
  return {
    key,
    id,
    tabs,
    fresh: [],
    fineTune,
    answered: Object.fromEntries(tabs.map((tab) => [tab.id, chosen(tab)])),
    hand: Object.fromEntries(tabs.map((tab) => [tab.id, controls(tab.hand, draft?.hand[tab.id])])),
    fine: controls(fineTune, draft?.fine),
    said: null,
  };
}

/** Whether the round leaves its section as it is, which leaves Fine-tune's other controls nothing
 * to set. */
export function skips(round: Round): boolean {
  return round.fine.values.skip === true;
}

/** The round's draft: the controls moved in the fields' order, so the same values give the same
 * draft, and of Fine-tune's none but `skip` while it is ticked. */
export function draftOf(round: Round): Draft {
  const moved = (fields: Field[], of: { values: Values; moved: string[] }): Controls =>
    touchedControls(
      of.values,
      fields.map(({ name = "" }) => name).filter((name) => of.moved.includes(name)),
    );
  const hand = round.tabs
    .map((tab) => [tab.id, moved(tab.hand, round.hand[tab.id]!)] as const)
    .filter(([, set]) => Object.keys(set).length);
  const open = skips(round) ? round.fineTune.filter(({ name }) => name === "skip") : round.fineTune;
  return {
    answered: Object.fromEntries(round.tabs.map((tab) => [tab.id, round.answered[tab.id]!])),
    hand: Object.fromEntries(hand),
    fine: moved(open, round.fine),
    ramps: round.tabs.filter((tab) => tab.kind === "ramp"),
  };
}

/** The round with Fine-tune's controls not moved yet showing `values`, what its answers give. */
export function followed(round: Round, values: Controls): Round {
  const { fine, fineTune } = round;
  return { ...round, fine: { ...fine, values: over(fine.values, fineTune, values, fine.moved) } };
}

function move(of: { values: Values; moved: string[] }, name: string, value: string | boolean) {
  return { values: { ...of.values, [name]: value }, moved: [...new Set([...of.moved, name])] };
}

/** The round with a control of Fine-tune moved. */
export function moveFine(round: Round, name: string, value: string | boolean): Round {
  return { ...round, said: null, fine: move(round.fine, name, value) };
}

/** The round with a question's answer chosen. A question that came up is new until then. */
export function choose(round: Round, tab: string, index: number): Round {
  const fresh = round.fresh.filter((id) => id !== tab);
  return { ...round, said: null, fresh, answered: { ...round.answered, [tab]: index } };
}

/** The round with a control of a question's "Set it by hand" moved. */
export function moveHand(round: Round, tab: string, name: string, value: string | boolean): Round {
  const fresh = round.fresh.filter((id) => id !== tab);
  return { ...round, said: null, fresh, hand: { ...round.hand, [tab]: move(round.hand[tab]!, name, value) } };
}

/** The round with the questions `tabs` joining it at its end, each marked new. */
export function joined(round: Round, tabs: Tab[]): Round {
  const { answered, hand } = startRound({ ...round, tabs });
  return {
    ...round,
    tabs: [...round.tabs, ...tabs],
    fresh: [...round.fresh, ...tabs.map((tab) => tab.id)],
    answered: { ...round.answered, ...answered },
    hand: { ...round.hand, ...hand },
  };
}
