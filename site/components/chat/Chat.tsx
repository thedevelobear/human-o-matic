"use client";

import type { UIMessage } from "ai";
import { ArrowUpIcon, PaperclipIcon, SquareIcon } from "lucide-react";
import { type MouseEvent, type SubmitEvent, useEffect, useRef } from "react";

import { count } from "../../lib/forms.js";
import { MANUAL_WORKS, MOST_MESSAGES, MOST_TEXT } from "../../lib/limits.ts";
import { Brand, HEADING } from "../Page";
import { WorkButton } from "../WorkButton";
import { Modal, QUIET } from "../manual/Modal";
import { Requests } from "../manual/Requests";
import { Spinner } from "../manual/icons";
import type { Asked } from "../manual/useManual";
import { Button } from "../ui/button";
import { InputGroup, InputGroupAddon, InputGroupTextarea } from "../ui/input-group";
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerProvider,
  MessageScrollerViewport,
  useMessageScroller,
} from "../ui/message-scroller";
import { Markdown } from "./Markdown.ts";
import { Guarded, Turn } from "./Turn";
import { useAgent } from "./useAgent.ts";

/** Why changes that the user applied wait for another Enter, whatever before them changed their lines. */
const AGAIN = "The changes left now read differently, so check them. ";
const SMALL = "retro-btn bg-cream hover:bg-white text-ink rounded-xl px-3.5 py-2 text-xs font-mono font-bold tall";

/** How many messages before a conversation's last the page starts to say how many are left. */
const FEW = 3;

/** The agentic mode, which shows what useAgent.ts holds. */
export function Chat() {
  return <Conversation agent={useAgent()} />;
}

/** The conversation as a transcript, with the changes the agent proposes, the sections and the new
 * file as lines of it, and the composer, whose Enter sends what is typed or applies what is proposed. */
export function Conversation({ agent }: { agent: ReturnType<typeof useAgent> }) {
  const { page, messages, error, replying, proposed } = agent;
  const { engine, file, song, asked, draft } = page;
  const log = useRef<HTMLDivElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const deleting = useRef<HTMLDialogElement>(null);
  const mode = useRef<HTMLDialogElement>(null);

  const bars = song.sections.reduce((sum, section) => sum + section.bars, 0);
  const idle = !replying && !page.busy;
  const doing = replying ? "The assistant is replying" : page.busy ? "Working on your file" : "";
  const sending = replying || page.busy === "reply";
  const attaching = page.busy === "attach";
  // Once the agent has asked in words, and not beside changes that may answer it.
  const form = replying || proposed.length ? null : asked;
  const left = MOST_MESSAGES - messages.filter(({ role }) => role === "user").length;

  // Stop goes as the reply ends, and the requests' form once it is sent. The focus they had goes to
  // the conversation, and not to the composer, where the Enter meant for Stop would apply a change.
  useEffect(() => {
    if (messages.length && document.activeElement === document.body) {
      log.current!.focus({ preventScroll: true });
    }
  }, [form, replying]);

  const open = (dialog: HTMLDialogElement | null) => {
    dialog!.returnValue = "";
    dialog!.showModal();
  };
  /** Leave for another page, after asking when there is a file to lose. */
  const leave = (event: MouseEvent) => {
    if (file) {
      event.preventDefault();
      open(mode.current);
    }
  };
  /** To the composer, so that a round goes on from the keyboard, but on a touch screen, whose own
   * keyboard would come up over the conversation. */
  const toComposer = () => matchMedia("(pointer: fine)").matches && composer.current!.focus();
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    toComposer();
    agent.enter();
  };

  return (
    <div className="w-full max-w-4xl h-dvh mx-auto px-4 sm:px-6 pt-6 sm:pt-8 flex flex-col">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-4">
        {/* On a phone the file's name takes the brand's place, to leave the height to the conversation. */}
        <div className={file ? "max-sm:sr-only" : undefined}>
          <Brand />
        </div>
        <div className="flex flex-wrap items-center gap-3 max-sm:grow max-sm:justify-between">
          {file && (
            <p className="font-mono text-sm min-w-0">
              {file.name}
              {bars > 0 && `, ${count(bars, "bar")}`}
            </p>
          )}
          <button type="button" popoverTarget="chat-menu" className={`menu ${SMALL}`}>
            Menu
          </button>
          {/* In the header on a wide screen, and behind the button on a phone. */}
          <div id="chat-menu" popover="auto">
            <a href="/" className={SMALL} onClick={leave}>
              Change mode
            </a>
            {file && (
              <button type="button" className={SMALL} onClick={() => open(deleting.current)}>
                Delete my file now
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="grow min-h-0 flex flex-col">
        <MessageScrollerProvider autoScroll>
          {/* On a window too short for it all, the page itself scrolls. */}
          <MessageScroller className="grow min-h-64">
            <MessageScrollerViewport ref={log} aria-label="The conversation">
              {/* Silent: what is said of it is below, each reply once it is whole. */}
              <MessageScrollerContent aria-live="off" aria-label="Messages" aria-busy={replying} className="pr-2 pb-4">
                <MessageScrollerItem>
                  <h2 className={`${HEADING} mb-2`}>Talk it through</h2>
                  {messages.length > 0 ? (
                    <p className="text-sm text-ink/75">
                      What you type goes to an AI provider, which may train on it. Your MIDI file stays on your
                      computer, and the assistant gets facts about it, such as its tracks&apos; names. Our host may keep
                      request logs.
                    </p>
                  ) : (
                    <Notice />
                  )}
                </MessageScrollerItem>
                {messages.length === 0 && (
                  <MessageScrollerItem>
                    <p>
                      Attach a drum MIDI file, up to 512 KB, and say the feel you want, such as &quot;loose, like a
                      live drummer, and the chorus should hit harder&quot;. The assistant asks about the rest, and
                      changes nothing before your OK.
                    </p>
                  </MessageScrollerItem>
                )}
                {messages.map((message) => (
                  <MessageScrollerItem key={message.id} messageId={message.id} scrollAnchor={message.role === "user"}>
                    <Guarded>
                      <Turn message={message} agent={agent} />
                    </Guarded>
                  </MessageScrollerItem>
                ))}
                {form && (
                  <MessageScrollerItem messageId="requests">
                    <Guarded key={form.at}>
                      <RequestsForm agent={agent} asked={form} idle={idle} />
                    </Guarded>
                  </MessageScrollerItem>
                )}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>

        <p id="chat-problem" role="alert" className="font-bold text-[#B91C3C] mt-2 empty:hidden scroll-my-4">
          {page.problem || (error && error.message)}
        </p>
        {error &&
          (error.message.endsWith(MANUAL_WORKS) ? (
            <a href="/manual/" className="retro-btn btn tall self-start mt-2" onClick={leave}>
              Work manually
            </a>
          ) : (
            <button type="button" className="retro-btn btn tall self-start mt-2" onClick={agent.retry}>
              Try again
            </button>
          ))}
        <p role="status" className="mt-2 font-mono text-sm text-ink/75 empty:hidden">
          {page.said}
        </p>
        {/* What the page does, as the row over the composer shows it (ADR 0209). */}
        <p role="status" className="sr-only">
          {doing}
        </p>
        {/* What a screen reader hears of the conversation, each once it is whole. */}
        <div aria-live="polite" className="sr-only">
          {!replying && (
            <Guarded key={messages.at(-1)?.id}>
              <Markdown>{lastWords(messages.at(-1))}</Markdown>
            </Guarded>
          )}
          <p>
            {proposed.length > 0 &&
              `${agent.again ? AGAIN : ""}Proposed: ${proposed.flatMap(agent.linesOf).join(". ")}. ` +
                "To apply all of it, press Enter in the empty message field, or its Apply button. " +
                "If not, write what to change."}
          </p>
          <p>{form && "You can also answer about your file in a form, the last thing in the conversation."}</p>
        </div>

        <form className="pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]" onSubmit={submit}>
          {engine.phase !== "ready" && (
            <p className="font-mono text-xs text-ink/75 mb-2">
              {engine.text}{" "}
              {engine.phase === "failed" && (
                <button type="button" className="underline" onClick={() => location.reload()}>
                  Reload the page
                </button>
              )}
            </p>
          )}
          <input
            ref={picker}
            type="file"
            accept=".mid,.midi"
            aria-label="Your MIDI file"
            hidden
            onChange={(event) => {
              toComposer();
              agent.attach(event.currentTarget);
            }}
          />
          {/* Stop is here and not in the box below, so that Apply never comes up under a click meant for it.
              The row stays when it is empty, so that the conversation doesn't move as a reply ends. */}
          {messages.length > 0 && (
            <div className="mb-2 min-h-11 flex items-center gap-3 font-mono text-sm text-ink/75">
              {doing ? (
                <p>{doing}</p>
              ) : proposed.length > 0 && (
                <p className="font-bold text-ink">
                  {agent.again && AGAIN}
                  {agent.next === "send" ? (
                    "Sending this applies none of the changes"
                  ) : (
                    <>
                      <span className="pointer-coarse:hidden">Enter to apply, or say what to change</span>
                      <span className="hidden pointer-coarse:inline">Tap Apply, or say what to change</span>
                    </>
                  )}
                </p>
              )}
              {replying && (
                <Button variant="outline" onClick={agent.stop}>
                  <SquareIcon aria-hidden="true" />
                  Stop
                </Button>
              )}
            </div>
          )}
          {left <= FEW && (
            <p className="mb-2 font-mono text-xs text-ink/75">
              {left > 0 ? `${count(left, "message")} left in this conversation` : "No message left in this conversation"}
            </p>
          )}
          <InputGroup>
            <InputGroupTextarea
              ref={composer}
              id="say"
              aria-label="Describe the feel you want"
              placeholder="Describe the feel you want"
              maxLength={MOST_TEXT}
              value={draft}
              onChange={(event) => agent.write(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  // A key held down says nothing of what came up since.
                  if (!event.repeat) {
                    event.currentTarget.form!.requestSubmit();
                  }
                }
              }}
            />
            <InputGroupAddon>
              <Button
                variant="outline"
                disabled={page.busy !== ""}
                aria-busy={attaching || undefined}
                onClick={() => picker.current!.click()}
              >
                {attaching ? <Spinner /> : <PaperclipIcon aria-hidden="true" />}
                {file ? "Attach another file" : "Attach a MIDI file"}
              </Button>
              {page.attached && <span className="font-mono text-xs">Attached, sent with your next message as &quot;my file&quot;</span>}
              <Button type="submit" className="ml-auto" disabled={!agent.next} aria-busy={sending || undefined}>
                {sending ? <Spinner /> : <ArrowUpIcon aria-hidden="true" />}
                {idle && proposed.length > 0 && agent.next !== "send" ? "Apply" : "Send"}
              </Button>
            </InputGroupAddon>
          </InputGroup>
        </form>
      </main>

      <Modal
        ref={deleting}
        id="delete"
        title="Delete your file now?"
        danger
        describedBy="delete-what"
        buttons={[
          { value: "keep", label: "Keep my file", className: QUIET },
          { value: "delete", label: "Yes, delete it", className: "bg-[#E2587A]" },
        ]}
        onClose={(value) => value === "delete" && agent.deleteFile()}
      >
        <div className="modal-body">
          <p id="delete-what" className="text-sm text-ink/80">
            This ends the engine, which holds your file and everything made from it, and clears this conversation from
            the page. What you typed has already gone to the AI provider.
          </p>
        </div>
      </Modal>
      <Modal
        ref={mode}
        id="mode"
        title="Change mode?"
        describedBy="mode-what"
        buttons={[
          { value: "stay", label: "Stay here", className: QUIET },
          { value: "change", label: "Yes, change mode", className: "iridescent-pill" },
        ]}
        // In place of this page in the history, so Back can't bring the file's page back.
        onClose={(value) => value === "change" && location.replace("/")}
      >
        <div className="modal-body">
          <p id="mode-what" className="text-sm text-ink/80">
            This page drops your file, the conversation and everything made from them, and the mode you choose starts
            without them.
          </p>
        </div>
      </Modal>
    </div>
  );
}

/** What leaves the user's computer in this mode, in full, before their first message (the M9 plan's
 * section 10). */
function Notice() {
  return (
    <div className="text-sm text-ink/75 grid gap-2">
      <p>
        In the agentic mode, your MIDI file stays on your computer: the engine runs in your browser. What you type, and
        facts the engine reads from your song, such as its sections, its tempo, its tracks&apos; names and a one-bar
        drum pattern of each section, are sent through our server to Vercel&apos;s AI Gateway and an AI provider, which writes the assistant&apos;s
        replies.
      </p>
      <p>
        The AI provider may keep your messages and those song facts and use them to train its models, under its own
        terms. We keep none of it. Don&apos;t type anything personal.
      </p>
      <p>
        Your IP address is kept for a minute to a day to limit how often the chat can be used. The manual mode sends
        none of this. In both modes, our host may keep request logs, under its own policy.
      </p>
    </div>
  );
}

/** The open requests' form, for a list too long to answer in words: closed until the user opens it,
 * since the agent has asked the same in its message. */
export function RequestsForm({ agent, asked, idle }: { agent: ReturnType<typeof useAgent>; asked: Asked; idle: boolean }) {
  const { scrollToMessage } = useMessageScroller();
  return (
    // Seen from its start, where the scroller would follow it to its end.
    <details onToggle={(event) => event.currentTarget.open && scrollToMessage("requests", { align: "start" })}>
      <summary className="font-bold">Answer in a form</summary>
      <form aria-label="About your file" className="pt-2 pl-4" onSubmit={agent.sendForms}>
        <Requests
          asked={asked}
          prefix="requests"
          onChange={agent.changeForm}
          onKits={() => idle && agent.send("I want to read the file with another kit.")}
        />
        <p id="chat-wrong" role="alert" className="font-bold text-[#B91C3C] mb-3 empty:hidden scroll-my-4">
          {agent.page.wrong}
        </p>
        <WorkButton
          type="submit"
          className="retro-btn btn tall"
          disabled={!idle}
          working={agent.page.busy === "answers"}
        >
          Send these answers
        </WorkButton>
      </form>
    </details>
  );
}

/** The assistant's words since its last call was answered, and none of the user's. */
function lastWords(message: UIMessage | undefined): string {
  if (message?.role !== "assistant") {
    return "";
  }
  const step = message.parts.slice(message.parts.findLastIndex(({ type }) => type === "step-start") + 1);
  return step.map((part) => (part.type === "text" ? part.text : "")).join(" ");
}
