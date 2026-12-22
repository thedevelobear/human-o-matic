import type { UIMessage } from "ai";
import { Component, type ReactNode, useState } from "react";

import { kitName } from "../../lib/agentTools.ts";
import { type Call, callsOf, isCall, needsApproval, newSections, toolOf } from "../../lib/chat.ts";
import { count } from "../../lib/forms.js";
import { conversionLines, creativeLines, remapLines } from "../../lib/review.js";
import type { Section } from "../../lib/types";
import { WorkButton } from "../WorkButton";
import { Roll } from "../manual/Roll";
import { Message, MessageContent } from "../ui/message";
import { Markdown } from "./Markdown.ts";
import type { useAgent } from "./useAgent.ts";

type Agent = ReturnType<typeof useAgent>;
interface Props {
  call: Call;
  agent: Agent;
}

/** What is said of the work, beside what is said to the user. */
export const QUIET = "font-mono text-xs text-ink/75";

/** A part of the conversation, with `instead` or a plain line in its place when it can't be drawn, so
 * that an error in one never takes the page, with the conversation and the file, away from the rest. */
export class Guarded extends Component<{ children: ReactNode; instead?: string }> {
  override state = { broken: false };

  static getDerivedStateFromError() {
    return { broken: true };
  }

  override render() {
    const { children, instead } = this.props;
    if (!this.state.broken) {
      return children;
    }
    return instead ? (
      <p className="whitespace-pre-wrap">{instead}</p>
    ) : (
      <p className={QUIET}>This part of the conversation couldn&apos;t be shown.</p>
    );
  }
}

/** A message: the user's lines, marked as theirs, or the assistant's text with a line for each of its
 * calls. Each part is guarded by itself, and a change that can't be drawn shows its exact arguments,
 * so that none is ever proposed and hidden. */
export function Turn({ message, agent }: { message: UIMessage; agent: Agent }) {
  const own = message.role === "user";
  return (
    <Message role="article" aria-label={own ? "You" : "The assistant"}>
      {own && (
        <span aria-hidden="true" className="font-mono font-bold">
          &gt;
        </span>
      )}
      <MessageContent>
        {message.parts.map((part, at) => (
          <Guarded key={isCall(part) ? part.toolCallId : at} instead={isCall(part) ? plainly(part, agent) : undefined}>
            {isCall(part) ? (
              <CallLine call={part} agent={agent} />
            ) : part.type !== "text" ? null : own ? (
              <p className="font-bold whitespace-pre-wrap">{part.text}</p>
            ) : (
              <Markdown>{part.text}</Markdown>
            )}
          </Guarded>
        ))}
      </MessageContent>
    </Message>
  );
}

/** A change as it is, with no words of the page's. */
function plainly(call: Call, agent: Agent): string | undefined {
  return needsApproval(toolOf(call), call.input) ? `${stateOf(call, agent)[0]}: ${toolOf(call)} ${JSON.stringify(call.input)}` : undefined;
}

/** Whether a change is proposed, applied or not, and why the engine refused it. */
function stateOf(call: Call, agent: Agent): [how: string, why?: string] {
  if (call.state === "output-available") {
    return ["Applied"];
  }
  const settled = agent.settledAs(call);
  if (!settled) {
    return ["Proposed"];
  }
  const refused = settled.ran && call.state === "output-error";
  return refused ? ["Not applied", call.errorText] : [settled.ran ? "Applying" : "Not applied"];
}

/** What a call that changes nothing says, as it runs and once it has. */
const READS: Record<string, [runs: string, ran: string]> = {
  find_kits: ["Looking for the kit", "Looked for the kit"],
  get_sections: ["Reading the sections", "Read the sections"],
  render: ["Checking how it plays", "Checked how it plays"],
  kit_articulations: ["Reading the kit's sounds", "Read the kit's sounds"],
  remap: ["Moving the notes to the kit", "Moved the notes to the kit"],
  offer_download: ["Making the file", "Checked the file"],
};

/** A call of the agent's: a change's lines, or a short line of what it read, with the sections or the
 * new file where there is one to show. */
export function CallLine({ call, agent }: Props) {
  const tool = toolOf(call);
  const changes = needsApproval(tool, call.input);
  if (call.state === "output-error" && !agent.settledAs(call)) {
    return <p className={QUIET}>The assistant tried something it can&apos;t do here</p>;
  }
  if (call.state === "input-streaming") {
    return <p className={QUIET}>{changes ? "Preparing a change" : "Thinking"}</p>;
  }
  if (changes) {
    return <Change call={call} agent={agent} />;
  }
  const [runs, ran] = READS[tool] ?? [tool, tool];
  if (call.state !== "output-available") {
    return <p className={QUIET}>{call.state === "output-error" ? `${runs}: ${call.errorText}` : runs}</p>;
  }
  if (tool === "get_sections") {
    return (
      <Opens line={`Read ${count(call.output.sections.length, "section")}`} quiet open={newSections(agent.messages, call)}>
        <Sections sections={call.output.sections} />
      </Opens>
    );
  }
  if (call.output.offered && call === agent.messages.flatMap(callsOf).findLast(isOffer)) {
    return <Download call={call} agent={agent} />;
  }
  return <p className={QUIET}>{ran}</p>;
}

const isOffer = (call: Call) => toolOf(call) === "offer_download" && call.state === "output-available";

/** A line that opens to more, which is drawn only while it is open. */
function Opens({ line, quiet, open = false, children }: { line: ReactNode; quiet?: boolean; open?: boolean; children: ReactNode }) {
  const [shown, setShown] = useState(open);
  return (
    <details open={open} onToggle={(event) => setShown(event.currentTarget.open)}>
      <summary className={quiet ? QUIET : undefined}>{line}</summary>
      {shown && <div className="pt-2 pl-4">{children}</div>}
    </details>
  );
}

/** A change, in the page's words: proposed, then applied or not, its exact arguments a click away. */
function Change({ call, agent }: Props) {
  const [first, ...more] = agent.linesOf(call);
  const [how, why] = stateOf(call, agent);
  return (
    <Opens
      line={
        <>
          <b>{how}:</b> {first}
          {[...more, ...(why ? [`Why: ${why}`] : [])].map((line, at) => (
            <span key={at} className="block">
              {line}
            </span>
          ))}
        </>
      }
    >
      <pre className="font-mono text-xs whitespace-pre-wrap">{JSON.stringify(call.input, null, 2)}</pre>
    </Opens>
  );
}

/** The sections as `get_sections` gives them, a line each, with its typical bar a click away. */
export function Sections({ sections }: { sections: Section[] }) {
  return (
    <ol className="text-sm">
      {sections.map((section) => (
        <li key={section.start}>
          <Opens line={`${section.group}: ${[section.label, section.name, section.plays].filter(Boolean).join(", ")}`}>
            <Pattern section={section} />
          </Opens>
        </li>
      ))}
    </ol>
  );
}

/** A section's typical bar, which a silent one hasn't. */
export function Pattern({ section }: { section: Section }) {
  return section.pattern ? <Roll lines={section.pattern.lines} /> : <p>Silent: no drum plays in these bars.</p>;
}

/** The new file, saved only by the user's click, and what to listen for in it, until a call changes
 * the file, which is then no longer what the line says. */
function Download({ call, agent }: Props) {
  const { song, maps, busy } = agent.page;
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
    <div>
      <p>
        Your new file is ready, to drag from your downloads onto the track with {kitName(maps, kit)} in your DAW.
        {listen.length > 0 && ` Listen for: ${listen.join("; ")}.`}
      </p>
      <WorkButton
        type="button"
        className="text-btn"
        disabled={busy !== ""}
        working={busy === "download"}
        onClick={() => agent.download(offered)}
      >
        Download the file
      </WorkButton>
    </div>
  );
}
