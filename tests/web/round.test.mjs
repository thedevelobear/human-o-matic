// A round as it stands on screen (ADRs 0124 and 0168), on the pure module the manual page draws it
// from: its draft holds the answers chosen and the controls moved alone, it is drawn again from that
// draft as it was, Fine-tune's controls not moved follow the answers, and a question that comes up
// joins it marked new.

import assert from "node:assert/strict";
import { test } from "node:test";

import { choose, draftOf, followed, joined, moveFine, moveHand, skips, startRound } from "../../site/lib/round.ts";

const slider = (name, value, more = {}) => ({ type: "range", name, label: name, min: 0, max: 1, step: 0.05, value, ...more });
const tab = (id, kind = "energy") => ({
  id,
  kind,
  question: `${id}?`,
  answers: [{ label: "quiet" }, { label: "loud" }, { label: "Your call" }],
  hand: [slider("energy", 0.5), slider("groove", 0.3)],
});
const round = () => ({
  key: "A",
  id: "group-0",
  tabs: [tab("one"), tab("two")],
  fineTune: [slider("energy", 0.52), slider("tightness", 0.8), { type: "checkbox", name: "skip", label: "skip", checked: false }],
});

test("a round starts with every question your call, its controls at their values and nothing to send", () => {
  const drawn = startRound(round());

  assert.deepEqual(draftOf(drawn), { answered: { one: 2, two: 2 }, hand: {}, fine: {}, ramps: [] });
  // As the slider holds it, on its nearest step.
  assert.equal(drawn.fine.values.energy, "0.5");
});

test("its draft holds the controls moved alone, in the fields' order, and draws it again as it was", () => {
  let drawn = choose(startRound(round()), "two", 3);
  drawn = moveHand(drawn, "two", "groove", "0.6");
  drawn = moveHand(drawn, "two", "energy", "0.9");
  drawn = moveFine(drawn, "tightness", "0.7");
  const draft = draftOf(drawn);
  const again = startRound(round(), draft);

  assert.deepEqual(draft.answered, { one: 2, two: 3 });
  assert.deepEqual(draft.hand, { two: { energy: 0.9, groove: 0.6 } });
  assert.deepEqual(Object.keys(draft.hand.two), ["energy", "groove"]);
  assert.deepEqual(draft.fine, { tightness: 0.7 });
  assert.deepEqual(draftOf(again), draft);
  assert.equal(again.hand.two.values.groove, "0.6");
});

test("Fine-tune's controls not moved follow the answers, and one moved stays", () => {
  const drawn = followed(moveFine(startRound(round()), "tightness", "0.7"), { energy: 0.91, tightness: 0.2 });

  assert.deepEqual([drawn.fine.values.energy, drawn.fine.values.tightness], ["0.9", "0.7"]);
  assert.deepEqual(draftOf(drawn).fine, { tightness: 0.7 });
});

test("a section left as it is sends that alone of Fine-tune, until it is unticked", () => {
  const moved = moveFine(startRound(round()), "tightness", "0.7");
  const left = moveFine(moved, "skip", true);

  assert.ok(skips(left));
  assert.deepEqual(draftOf(left).fine, { skip: true });
  assert.deepEqual(draftOf(moveFine(left, "skip", false)).fine, { tightness: 0.7, skip: false });
});

test("a question that comes up joins the round, new until it is answered, and the answers before stay", () => {
  const before = choose(startRound(round()), "one", 0);
  const after = joined(before, [tab("ramp-4", "ramp")]);

  assert.deepEqual(after.tabs.map(({ id }) => id), ["one", "two", "ramp-4"]);
  assert.deepEqual(after.fresh, ["ramp-4"]);
  assert.deepEqual(draftOf(after).answered, { one: 0, two: 2, "ramp-4": 2 });
  assert.deepEqual(draftOf(after).ramps.map(({ id }) => id), ["ramp-4"]);
  assert.deepEqual(choose(after, "ramp-4", 1).fresh, []);
});
