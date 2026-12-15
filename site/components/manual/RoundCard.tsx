import { useState } from "react";

import { capital } from "../../lib/forms.js";
import { BY_HAND, type Round, choose, moveFine, moveHand, skips } from "../../lib/round";
import type { Tab } from "../../lib/types";
import { FieldInput, Fields } from "./Fields";
import { Roll } from "./Roll";

interface Props {
  round: Round;
  /** Whether its answers are applied, in words. */
  state: string;
  onChange: (round: Round) => void;
}

/** A round of questions on one card (ADR 0124), then its Fine-tune and a line that says whether
 * it is applied. It sends nothing: it hands the page the round as changed. */
export function RoundCard({ round, state, onChange }: Props) {
  // Open from the start when a control was moved before, and then as the user leaves it.
  const [open] = useState(round.fine.moved.length > 0);
  const skip = skips(round);
  return (
    <>
      <div>
        {round.tabs.map((tab) => (
          <Question key={tab.id} tab={tab} round={round} onChange={onChange} />
        ))}
      </div>
      <details open={open}>
        <summary>Fine-tune: every control of this round</summary>
        <div className="fine-tune">
          {round.fineTune.map((field) => (
            <FieldInput
              key={field.name}
              field={field}
              prefix={`${round.id}-fine`}
              values={round.fine.values}
              disabled={skip && field.name !== "skip"}
              onChange={(name, value) => onChange(moveFine(round, name, value))}
            />
          ))}
        </div>
      </details>
      <p className="state" role="status">
        {round.said ?? state}
      </p>
    </>
  );
}

/** A question: a fieldset of numbered native radios with their one-line descriptions, the last of
 * which, "Set it by hand", opens the question's own controls under it. */
function Question({ tab, round, onChange }: { tab: Tab } & Omit<Props, "state">) {
  const name = `${round.id}-${tab.id}`;
  const chosen = round.answered[tab.id];
  return (
    <fieldset className="answers" data-tab={tab.id}>
      <legend>
        {round.fresh.includes(tab.id) && (
          <>
            <span className="badge">New</span>{" "}
          </>
        )}
        {capital(tab.question)}
      </legend>
      {tab.plays && <p>{capital(tab.plays)}</p>}
      {tab.pattern && <Roll lines={tab.pattern} />}
      {[...tab.answers, BY_HAND].map(({ label, description }, index) => (
        <div key={index} className="choice">
          <input
            type="radio"
            id={`${name}-${index}`}
            name={name}
            value={index}
            checked={index === chosen}
            aria-describedby={`${name}-${index}-about`}
            onChange={() => onChange(choose(round, tab.id, index))}
          />
          <label htmlFor={`${name}-${index}`}>{`${index + 1}. ${capital(label)}`}</label>
          <p id={`${name}-${index}-about`} className="hint">
            {capital(description)}
          </p>
          {index === tab.answers.length && (
            <>
              <span className="badge" aria-hidden="true">
                Manual
              </span>
              <div className="hand" hidden={index !== chosen}>
                <Fields
                  fields={tab.hand}
                  prefix={name}
                  values={round.hand[tab.id]!.values}
                  onChange={(control, value) => onChange(moveHand(round, tab.id, control, value))}
                />
              </div>
            </>
          )}
        </div>
      ))}
    </fieldset>
  );
}
