"use client";

import type { UIMessage } from "ai";
import { ArrowUpIcon, PaperclipIcon, SquareIcon } from "lucide-react";
import { type SubmitEvent, useEffect, useRef } from "react";

import { proposal, waitsForUser } from "../../lib/agentTools.ts";
import { type Call, callsOf, isCall, questionsAsked, toolOf, waiting } from "../../lib/chat.ts";
import { count } from "../../lib/forms.js";
import { Brand, CARD, HEADING } from "../Page";
import { Modal, QUIET } from "../manual/Modal";
import { Requests } from "../manual/Requests";
import { Button } from "../ui/button";
import { InputGroup, InputGroupAddon, InputGroupTextarea } from "../ui/input-group";
import { Bubble, Message, MessageContent } from "../ui/message";
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerProvider,
  MessageScrollerViewport,
} from "../ui/message-scroller";
import { Markdown } from "./Markdown.ts";
import { CallCard, Guarded } from "./cards";
import { useAgent } from "./useAgent";

const SMALL = "retro-btn bg-cream hover:bg-white text-ink rounded-xl px-3.5 py-2 text-xs font-mono font-bold tall";

/** The agentic mode: the conversation, with the agent's questions, its proposed changes and the
 * downloads as cards in it, and the composer. It shows what useAgent.ts holds. */
export function Chat() {
  const agent = useAgent();
  const { page, messages, error, replying } = agent;
  const { engine, file, song, asked, draft } = page;
  const log = useRef<HTMLDivElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const deleting = useRef<HTMLDialogElement>(null);
  const mode = useRef<HTMLDialogElement>(null);

  const live = replying ? [] : waiting(messages).filter((call) => waitsForUser(toolOf(call), call.input));
  // A card's buttons go once it is answered, and Send and Stop take turns. The focus they had goes
  // to the conversation.
  useEffect(() => {
    if (messages.length && document.activeElement === document.body) {
      log.current!.focus({ preventScroll: true });
    }
  }, [live.length, replying]);
  const calls = messages.flatMap(callsOf);
  const latest = (call: Call) => calls.findLast((each) => toolOf(each) === toolOf(call) && each.state === "output-available") === call;
  const bars = song.sections.reduce((sum, section) => sum + section.bars, 0);
  const questions = questionsAsked(messages);
  const idle = !replying && !page.busy;
  const canSend = idle && Boolean(draft.trim() || page.attached);

  const open = (dialog: HTMLDialogElement | null) => {
    dialog!.returnValue = "";
    dialog!.showModal();
  };
  const send = (event: SubmitEvent) => {
    event.preventDefault();
    if (canSend) {
      agent.send(draft);
      agent.write("");
    }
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
            <a
              href="/"
              className={SMALL}
              onClick={(event) => {
                if (file) {
                  event.preventDefault();
                  open(mode.current);
                }
              }}
            >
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
        {questions > 0 && <p className="mb-2 font-mono text-sm">Questions so far: {questions}</p>}

        <MessageScrollerProvider autoScroll>
          {/* On a window too short for it all, the page itself scrolls. */}
          <MessageScroller className="grow min-h-64">
            <MessageScrollerViewport ref={log} aria-label="The conversation">
              {/* Silent: what is said of it is below, each reply once it is whole. */}
              <MessageScrollerContent aria-live="off" aria-label="Messages" aria-busy={replying} className="pr-2 pb-4">
                <MessageScrollerItem>
                  <h2 className={`${HEADING} mb-2`}>Talk it through</h2>
                  <p className="text-sm text-ink/75">
                    What you type goes to an AI provider, which may train on it. Your MIDI file stays on your computer,
                    and the assistant gets facts about it, never its name.
                  </p>
                </MessageScrollerItem>
                {messages.length === 0 && (
                  <MessageScrollerItem>
                    <p className={CARD}>
                      Attach a drum MIDI file, up to 512 KB, and say the feel you want, such as &quot;loose, like a
                      live drummer, and the chorus should hit harder&quot;. The assistant asks about the rest, and
                      changes nothing before your OK.
                    </p>
                  </MessageScrollerItem>
                )}
                {messages.map((message) => {
                  const own = message.role === "user";
                  return (
                    <MessageScrollerItem key={message.id} messageId={message.id} scrollAnchor={own}>
                      <Guarded>
                        <Message role="article" aria-label={own ? "You" : "The assistant"} align={own ? "end" : "start"}>
                          <MessageContent>
                            {message.parts.map((part, at) =>
                              isCall(part) ? (
                                <CallCard
                                  key={part.toolCallId}
                                  call={part}
                                  agent={agent}
                                  live={live.includes(part)}
                                  latest={latest(part)}
                                />
                              ) : part.type !== "text" ? null : own ? (
                                <Bubble key={at} className="whitespace-pre-wrap">
                                  {part.text}
                                </Bubble>
                              ) : (
                                <Markdown key={at}>{part.text}</Markdown>
                              ),
                            )}
                          </MessageContent>
                        </Message>
                      </Guarded>
                    </MessageScrollerItem>
                  );
                })}
                {asked && (
                  // Anchored, so that a form longer than the window is seen from its start.
                  <MessageScrollerItem messageId="requests" scrollAnchor>
                    <form aria-labelledby="requests-title" className={CARD} onSubmit={agent.sendForms}>
                      <h3 id="requests-title" className="font-display font-bold text-lg mb-3">
                        To settle about your file
                      </h3>
                      <Requests
                        asked={asked}
                        prefix="requests"
                        onChange={agent.changeForm}
                        onKits={() => idle && agent.send("I want to read the file with another kit.")}
                      />
                      <p role="alert" className="font-bold text-[#B91C3C] mb-3 empty:hidden">
                        {page.wrong}
                      </p>
                      <button type="submit" className="retro-btn btn tall" disabled={!idle}>
                        Send these answers
                      </button>
                    </form>
                  </MessageScrollerItem>
                )}
              </MessageScrollerContent>
            </MessageScrollerViewport>
            <MessageScrollerButton />
          </MessageScroller>
        </MessageScrollerProvider>

        <p role="alert" className="font-bold text-[#B91C3C] mt-2 empty:hidden">
          {page.problem || (error && error.message)}
        </p>
        {error && (
          <button type="button" className="retro-btn btn tall self-start mt-2" onClick={agent.retry}>
            Try again
          </button>
        )}
        <p role="status" className="mt-2 font-mono text-sm text-ink/75 empty:hidden">
          {page.said}
        </p>
        {/* What a screen reader hears of the conversation, each once it is whole. */}
        <div aria-live="polite" className="sr-only">
          {!replying && (
            <Guarded key={messages.at(-1)?.id}>
              <Markdown>{lastWords(messages.at(-1))}</Markdown>
            </Guarded>
          )}
          <p>{live.map((call) => announced(call, agent)).join(" ")}</p>
          <p>{asked && `${count(asked.forms.length, "request")} to settle about your file, in a form.`}</p>
        </div>
        <p className="mt-2 font-mono text-sm text-ink/75 empty:hidden">
          {replying ? "The assistant is replying" : page.busy ? "Working on your file" : ""}
        </p>

        <form className="pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]" onSubmit={send}>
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
            onChange={(event) => agent.attach(event.currentTarget)}
          />
          <InputGroup>
            <InputGroupTextarea
              id="say"
              aria-label="Describe the feel you want"
              placeholder="Describe the feel you want"
              value={draft}
              onChange={(event) => agent.write(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  event.currentTarget.form!.requestSubmit();
                }
              }}
            />
            <InputGroupAddon>
              <Button variant="outline" disabled={page.busy} onClick={() => picker.current!.click()}>
                <PaperclipIcon aria-hidden="true" />
                {file ? "Attach another MIDI file" : "Attach a MIDI file"}
              </Button>
              {page.attached && <span className="font-mono text-xs">Attached, sent with your next message as &quot;my file&quot;</span>}
              {/* A key each, so that a click on Stop can't end on Send, which would submit the draft. */}
              {replying ? (
                <Button key="stop" variant="outline" className="ml-auto" onClick={agent.stop}>
                  <SquareIcon aria-hidden="true" />
                  Stop
                </Button>
              ) : (
                <Button key="send" type="submit" className="ml-auto" disabled={!canSend}>
                  <ArrowUpIcon aria-hidden="true" />
                  Send
                </Button>
              )}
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

/** The assistant's words since its last call was answered, and none of the user's. */
function lastWords(message: UIMessage | undefined): string {
  if (message?.role !== "assistant") {
    return "";
  }
  const step = message.parts.slice(message.parts.findLastIndex(({ type }) => type === "step-start") + 1);
  return step.map((part) => (part.type === "text" ? part.text : "")).join(" ");
}

function announced(call: Call, { page }: ReturnType<typeof useAgent>): string {
  const tool = toolOf(call);
  return tool === "ask"
    ? `A question: ${call.input.question}`
    : `Proposed change, to apply or not: ${proposal(tool, call.input, page.song, page.maps).join(". ")}.`;
}
