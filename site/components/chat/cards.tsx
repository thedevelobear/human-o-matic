import { Component, type ReactNode, useState } from "react";

import { kitName, needsApproval, proposal } from "../../lib/agentTools.ts";
import { type Call, toolOf } from "../../lib/chat.ts";
import { capital } from "../../lib/forms.js";
import { YOUR_CALL } from "../../lib/questions.js";
import { conversionLines, creativeLines, downloadName, remapLines } from "../../lib/review.js";
import type { Section } from "../../lib/types";
import { MAIN } from "../Page";
import { Roll } from "../manual/Roll";
import type { useAgent } from "./useAgent";

type Agent = ReturnType<typeof useAgent>;
interface Props {
  call: Call;
  agent: Agent;
  /** Whether it waits for the user. */
  live: boolean;
  /** Whether it is the last of its tool's, the one whose card is shown. */
  latest: boolean;
}

const BOX = "retro-box bg-cream rounded-2xl p-4 flex flex-col gap-3 items-start";
const QUIET = "font-mono text-xs text-ink/75";
/** A button a finger can hit: at least 44 px tall. */
const TALL = "retro-btn btn tall";

/** A part of the conversation, with a plain line in its place when it can't be drawn, so that an error
 * in one never takes the page, with the conversation and the file, away from the rest. */
export class Guarded extends Component<{ children: ReactNode }> {
  override state = { broken: false };

  static getDerivedStateFromError() {
    return { broken: true };
  }

  override render() {
    return this.state.broken ? (
      <p className={QUIET}>This part of the conversation couldn&apos;t be shown.</p>
    ) : (
      this.props.children
    );
  }
}

/** What a call that needs no card says, as it runs and once it has. */
const READS: Record<string, [runs: string, ran: string]> = {
  find_kits: ["Looking for the kit", "Looked for the kit"],
  get_sections: ["Reading the sections", "Read the sections"],
  render: ["Checking how it plays", "Checked how it plays"],
  kit_articulations: ["Reading the kit's sounds", "Read the kit's sounds"],
  remap: ["Moving the notes to the kit", "Moved the notes to the kit"],
  offer_download: ["Making the file", "Checked the file"],
};

/** A call of the agent's in the conversation: a card while it waits for the user or has something to
 * show, and a line once it is done. */
export function CallCard(props: Props) {
  const { call, live, latest } = props;
  const tool = toolOf(call);
  const changes = needsApproval(tool, call.input);
  if (call.state === "output-error" && !Object.hasOwn(props.agent.page.settled, call.toolCallId)) {
    return <p className={QUIET}>The assistant tried something it can&apos;t do here</p>;
  }
  if (call.state === "input-streaming") {
    return <p className={QUIET}>{changes ? "Preparing a change" : "Thinking"}</p>;
  }
  if (tool === "ask") {
    return <Question {...props} />;
  }
  if (changes) {
    return live ? <Approval {...props} /> : <Settled {...props} />;
  }
  const [runs, ran] = READS[tool] ?? [tool, tool];
  if (call.state === "output-error") {
    return (
      <p className={QUIET}>
        {runs}: {call.errorText}
      </p>
    );
  }
  if (call.state === "input-available") {
    return <p className={QUIET}>{runs}</p>;
  }
  if (tool === "get_sections" && latest) {
    return <Sections sections={call.output.sections} />;
  }
  if (tool === "offer_download" && latest && call.output.offered) {
    return <Download {...props} />;
  }
  return <p className={QUIET}>{ran}</p>;
}

function Lines({ lines }: { lines: string[] }) {
  return (
    <ul className="list-disc pl-5">
      {lines.map((line) => (
        <li key={line}>{line}</li>
      ))}
    </ul>
  );
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className={BOX}>
      <h3 className="font-display font-bold text-lg">{title}</h3>
      {children}
    </section>
  );
}

/** The agent's question, its answers as buttons, "your call" and a field for the user's own words. */
function Question({ call, agent, live }: Props) {
  const [own, setOwn] = useState("");
  const { question, options = [] }: { question: string; options?: string[] } = call.input ?? {};
  const choices = [...options.filter((option) => option.toLowerCase() !== YOUR_CALL), YOUR_CALL];
  const id = `own-${call.toolCallId}`;
  const reply = (said: string) => agent.answer(call, { answer: said });
  if (!live) {
    return (
      <div>
        <p>{question}</p>
        {call.state === "output-available" && <p className="font-bold">You: {call.output.answer}</p>}
      </div>
    );
  }
  return (
    <Card title="A question">
      <p>{question}</p>
      <div className="flex flex-wrap gap-2">
        {choices.map((choice) => (
          <button key={choice} type="button" className={TALL} onClick={() => reply(choice)}>
            {capital(choice)}
          </button>
        ))}
      </div>
      <form
        className="flex flex-wrap items-end gap-2 w-full"
        onSubmit={(event) => {
          event.preventDefault();
          reply(own.trim());
        }}
      >
        <div className="grow">
          <label htmlFor={id} className="font-bold text-sm">
            Or in your own words
          </label>
          <input id={id} type="text" value={own} onChange={(event) => setOwn(event.target.value)} />
        </div>
        <button type="submit" className={TALL} disabled={!own.trim()}>
          Answer
        </button>
      </form>
    </Card>
  );
}

/** A change the agent proposes, in the page's words, which runs only once the user applies it. */
function Approval({ call, agent }: Props) {
  const [own, setOwn] = useState("");
  const [applied, setApplied] = useState(false);
  const id = `instead-${call.toolCallId}`;
  return (
    <Card title="Proposed change">
      <Lines lines={proposal(toolOf(call), call.input, agent.page.song, agent.page.maps)} />
      <details className="w-full">
        <summary className="font-mono text-xs cursor-pointer">Details</summary>
        <pre className="font-mono text-xs whitespace-pre-wrap">{JSON.stringify(call.input, null, 2)}</pre>
      </details>
      <div className="w-full">
        <label htmlFor={id} className="font-bold text-sm">
          If not, what would you change? (optional)
        </label>
        <input
          id={id}
          type="text"
          value={own}
          disabled={applied}
          onChange={(event) => setOwn(event.target.value)}
        />
      </div>
      <div className="flex flex-wrap gap-3 self-end">
        <button type="button" className={TALL} disabled={applied} onClick={() => agent.decline(call, own)}>
          Not this
        </button>
        <button
          type="button"
          className={`next ${MAIN}`}
          disabled={applied}
          onClick={() => {
            setApplied(true);
            agent.run(call);
          }}
        >
          {applied ? "Applying" : "Apply"}
        </button>
      </div>
    </Card>
  );
}

/** A change the user has answered, or that was closed unanswered. */
function Settled({ call, agent }: Props) {
  const done = call.state === "output-available" && typeof call.output !== "string";
  return (
    <div className="text-sm">
      <p className="font-bold">
        {done ? "Applied" : "Not applied"}
        {call.state === "output-error" && `: ${call.errorText}`}
      </p>
      <Lines lines={agent.page.settled[call.toolCallId] ?? []} />
    </div>
  );
}

/** The sections as `get_sections` gives them, each one's facts and typical bar a click away. */
function Sections({ sections }: { sections: Section[] }) {
  const [start, setStart] = useState<number | null>(null);
  const shown = sections.find((section) => section.start === start);
  return (
    <Card title="Sections">
      <ol className="strip">
        {sections.map((section) => (
          <li key={section.start}>
            <button
              type="button"
              className={TALL}
              aria-pressed={section.start === start}
              onClick={() => setStart(section.start === start ? null : section.start)}
            >
              {section.group}: {section.label}
              {section.name && `, ${section.name}`}
            </button>
          </li>
        ))}
      </ol>
      {shown && <Shown section={shown} />}
    </Card>
  );
}

/** What a section plays, and its typical bar, which a silent one hasn't. */
export function Shown({ section }: { section: Section }) {
  return (
    <div className="w-full">
      <p className="mb-2">{capital(section.plays)}</p>
      {section.pattern && <Roll lines={section.pattern.lines} />}
    </div>
  );
}

/** The new file, saved only by the user's click, and what to listen for in it, until a call changes
 * the file, which is then no longer what the card says. */
function Download({ call, agent }: Props) {
  const { file, song, maps, downloads, busy } = agent.page;
  const { offered, summary } = call.output;
  const remapped = offered === "remapped";
  const kit = remapped ? summary.to_kit : call.output.to_kit;
  const listen: string[] = remapped
    ? remapLines(summary)
    : [...conversionLines(summary.conversion), ...creativeLines(summary.creative)];
  if (song.offered !== offered) {
    return <p className={QUIET}>The file offered here has changed since. Ask for it again to download it.</p>;
  }
  return (
    <Card title="Your new file">
      {file && <p className="font-mono text-sm">{downloadName(file.name, downloads + 1, offered)}</p>}
      <p>Drag it from your downloads onto the track with {kitName(maps, kit)} in your DAW.</p>
      {listen.length > 0 && (
        <div>
          <p className="font-bold">To listen for</p>
          <Lines lines={listen} />
        </div>
      )}
      <button type="button" className={MAIN} disabled={busy} onClick={() => agent.download(offered)}>
        Download the file
      </button>
    </Card>
  );
}
