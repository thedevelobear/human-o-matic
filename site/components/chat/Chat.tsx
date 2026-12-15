"use client";

import type { UIMessage } from "ai";
import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { proposal, waitsForUser } from "../../lib/agentTools.ts";
import { type Call, callsOf, isCall, questionsAsked, toolOf, waiting } from "../../lib/chat.ts";
import { count } from "../../lib/forms.js";
import { Brand, CARD, HEADING, MAIN } from "../Page";
import { Modal, QUIET } from "../manual/Modal";
import { Requests } from "../manual/Requests";
import { CallCard } from "./cards";
import { useAgent } from "./useAgent";

const SMALL = "retro-btn bg-cream hover:bg-white text-ink rounded-xl px-3.5 py-2 text-xs font-mono font-bold tall";

/** The agentic mode: the conversation, with the agent's questions, its proposed changes and the
 * downloads as cards in it, and the composer. It shows what useAgent.ts holds. */
export function Chat() {
  const agent = useAgent();
  const { page, messages, error, replying } = agent;
  const { engine, file, song, asked } = page;
  const [draft, setDraft] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const deleting = useRef<HTMLDialogElement>(null);
  const mode = useRef<HTMLDialogElement>(null);

  // Keep the end of the conversation in view, unless the user has scrolled up to read, and always
  // once they write.
  const atEnd = useRef(true);
  useEffect(() => {
    const look = () => {
      atEnd.current = window.innerHeight + window.scrollY > document.documentElement.scrollHeight - 120;
    };
    window.addEventListener("scroll", look, { passive: true });
    return () => window.removeEventListener("scroll", look);
  }, []);
  const live = replying ? [] : waiting(messages).filter((call) => waitsForUser(toolOf(call), call.input));
  useEffect(() => {
    if (messages.length && (atEnd.current || messages.at(-1)!.role === "user")) {
      window.scrollTo(0, document.documentElement.scrollHeight);
    }
  }, [messages, live.length, asked?.at, error]);
  // A card's buttons go once it is answered. The focus they had goes to the conversation.
  useEffect(() => {
    if (messages.length && document.activeElement === document.body) {
      log.current!.focus({ preventScroll: true });
    }
  }, [live.length]);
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
      setDraft("");
    }
  };

  return (
    <div className="w-full max-w-4xl min-h-screen mx-auto px-4 sm:px-6 pt-6 sm:pt-8 flex flex-col">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <Brand />
        <div className="flex flex-wrap items-center gap-3">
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

      <main className="grow flex flex-col">
        <h2 className={`${HEADING} mb-2`}>Talk it through</h2>
        <p className="mb-4 text-sm text-ink/75">
          What you type goes to an AI provider, which may train on it. Your MIDI file stays on your computer, and the
          assistant gets facts about it, never its name.
        </p>
        {questions > 0 && <p className="mb-4 font-mono text-sm">Questions so far: {questions}</p>}

        <div ref={log} role="log" aria-live="off" aria-label="The conversation" aria-busy={replying} tabIndex={-1} className="flex flex-col gap-5">
          {messages.length === 0 && (
            <p className={CARD}>
              Attach a drum MIDI file, up to 512 KB, and say the feel you want, such as &quot;loose, like a live
              drummer, and the chorus should hit harder&quot;. The assistant asks about the rest, and changes nothing
              before your OK.
            </p>
          )}
          {messages.map((message) => (
            <article
              key={message.id}
              aria-label={message.role === "user" ? "You" : "The assistant"}
              className={
                message.role === "user"
                  ? "self-end max-w-[85%] retro-box bg-parchment rounded-2xl px-4 py-3"
                  : "flex flex-col gap-3 items-stretch"
              }
            >
              {message.parts.map((part, at) =>
                isCall(part) ? (
                  <CallCard
                    key={part.toolCallId}
                    call={part}
                    agent={agent}
                    live={live.includes(part)}
                    latest={latest(part)}
                  />
                ) : part.type === "text" ? (
                  <p key={at} className="whitespace-pre-wrap">
                    {part.text}
                  </p>
                ) : null,
              )}
            </article>
          ))}
        </div>

        {asked && (
          <form aria-labelledby="requests-title" className={`${CARD} mt-5`} onSubmit={agent.sendForms}>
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
        )}

        <p role="alert" className="font-bold text-[#B91C3C] mt-4 empty:hidden">
          {page.problem || (error && error.message)}
        </p>
        {error && (
          <button type="button" className="retro-btn btn tall self-start mt-2" onClick={agent.retry}>
            Try again
          </button>
        )}
        <p role="status" className="mt-4 font-mono text-sm text-ink/75 empty:hidden">
          {page.said}
        </p>
        {/* What a screen reader hears of the conversation, each once it is whole. */}
        <div aria-live="polite" className="sr-only">
          <p>{replying ? "" : lastWords(messages.at(-1))}</p>
          <p>{live.map((call) => announced(call, agent)).join(" ")}</p>
          <p>{asked && `${count(asked.forms.length, "request")} to settle about your file, in a form.`}</p>
        </div>
        <p className="mt-4 font-mono text-sm text-ink/75 empty:hidden">
          {replying ? "The assistant is replying" : page.busy ? "Working on your file" : ""}
        </p>

        <form className="composer" onSubmit={send}>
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
          <label htmlFor="say" className="sr-only">
            Describe the feel you want
          </label>
          <textarea
            id="say"
            rows={2}
            value={draft}
            placeholder="Describe the feel you want"
            className="placeholder:text-ink/75"
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                event.currentTarget.form!.requestSubmit();
              }
            }}
          />
          <div className="flex flex-wrap items-center gap-3 mt-2">
            <label className="attach retro-btn btn tall">
              {file ? "Attach another MIDI file" : "Attach a MIDI file"}
              <input
                type="file"
                accept=".mid,.midi"
                className="sr-only"
                disabled={page.busy}
                onChange={(event) => agent.attach(event.currentTarget)}
              />
            </label>
            {page.attached && <span className="font-mono text-xs">Attached, sent with your next message as &quot;my file&quot;</span>}
            <span className="grow" />
            {replying ? (
              <button type="button" className="retro-btn btn tall" onClick={agent.stop}>
                Stop
              </button>
            ) : (
              <button type="submit" className={`next ${MAIN}`} disabled={!canSend}>
                Send
              </button>
            )}
          </div>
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
