// The shapes forms.js and questions.js give, for the components that draw them.

/** A control's value, and controls by name, as the engine takes them. */
export type Value = string | number | boolean;
export type Controls = Record<string, Value>;
/** What the page's inputs hold, by name: a checkbox's true or false, and any other's text. */
export type Values = Record<string, string | boolean>;

export interface Option {
  value: string;
  label: string;
}

/** A field of a form, or a group of them, a list to read or a button, by its `type`. */
export interface Field {
  type: string;
  name?: string;
  label?: string;
  legend?: string;
  hint?: string;
  value?: string;
  checked?: boolean;
  required?: boolean;
  min?: number;
  max?: number;
  step?: number | string;
  options?: Option[];
  fields?: Field[];
  items?: string[];
}

/** A track of `gp_tracks`: its first guess is what plays it, but a drum track has none. */
export interface GpTrack {
  name: string;
  drums: boolean;
  guess: string | null;
}

/** A question of a round. */
export interface Tab {
  id: string;
  kind: string | null;
  label: string;
  question: string;
  plays?: string;
  pattern?: string[];
  sections?: number[];
  rows: string[];
  answers: { label: string; description: string }[];
  hand: Field[];
}

/** A round's answers: the one chosen of each question, the controls moved, of "Set it by hand" by
 * question and of Fine-tune, and the Ramp questions that joined it. */
export interface Draft {
  answered: Record<string, number>;
  hand: Record<string, Controls>;
  fine: Controls;
  ramps: Tab[];
}

/** A section of `get_sections`. */
export interface Section {
  start: number;
  bars: number;
  label: string;
  group: string;
  name: string;
  plays: string;
  /** Its most typical bar, which a silent section hasn't. */
  pattern: { lines: string[] } | null;
  take: number;
  questions: string[];
  controls: Controls;
}
