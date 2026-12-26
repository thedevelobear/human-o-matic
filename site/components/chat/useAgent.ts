import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport, type UIMessage, lastAssistantMessageIsCompleteWithToolCalls } from "ai";
import { type SubmitEvent, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import { type Song, formCall, formMessage, noSong, proposal, runTool } from "../../lib/agentTools.ts";
import { type Call, closed, madeBefore, needsApproval, outgoing, toolOf, waiting } from "../../lib/chat.ts";
import { form } from "../../lib/forms.js";
import { FULL, MOST_MESSAGES, textOf } from "../../lib/limits.ts";
import { engineState } from "../../lib/loading.js";
import { downloadName } from "../../lib/review.js";
import { startValues } from "../../lib/round.ts";
import type { Asked } from "../manual/useManual";
import { showError } from "../showError.ts";

// How long a download's Blob URL lives after the download starts.
const REVOKE_MS = 10_000;
// How long lines are up before they can be applied, longer than between the halves of a double press.
const APPLY_AFTER_MS = 500;
const ATTACHED = "I attached my MIDI file.";
/** A whole message that applies what is proposed, as Enter in an empty composer does. */
const YES = /^(y|yes|yes please|ok|okay|apply|go ahead)[.!]?$/i;

/** A reply of the engine, its own JSON, whose shape depends on the call. */
type Reply = any;

const changes = (call: Call) => needsApproval(toolOf(call), call.input);

const started = () => ({
  engine: engineState({}),
  /** The kits, from `list_maps`, whose names the conversation shows. */
  maps: null as Reply | null,
  file: null as { name: string; bytes: Uint8Array } | null,
  /** Whether the file was attached since the user's last message, which the next one then says. */
  attached: false,
  /** The names of every file of this conversation, none of which leaves the page. */
  names: [] as string[],
  song: noSong as Song,
  /** The forms of the requests open, and what is wrong with their last answers. */
  asked: null as Asked | null,
  wrong: "",
  /** Every call the page has run or closed: whether it ran, and a change's lines as they then were,
   * since they name the sections of the time. One not here waits, or the route refused it, so its
   * arguments were never checked and nothing is drawn from them. */
  settled: {} as Record<string, { ran: boolean; lines: string[] }>,
  /** The change that the user applied and that waits again, its line no longer the one they saw. */
  again: "",
  /** What was proposed, once it has been up as it is for `APPLY_AFTER_MS`: all that can be applied. */
  applicable: "",
  /** The button whose work runs on the engine, "reply" for a call of the agent's, or "" (ADR 0209). */
  busy: "" as "" | "reply" | "answers" | "attach" | "download",
  problem: "",
  /** What the page has just done: a file saved, or deleted. */
  said: "",
  /** What is typed and not sent, which may hold the file's name, so it goes with the file. */
  draft: "",
  /** What was proposed as it was typed, the only changes a yes in it is to. */
  draftTo: "",
  downloads: 0,
});

/** The agentic mode's flow (ADR 0144): the chat with the route, and the agent's calls, run here on
 * the engine in a Web Worker, a change only once the user applies it. The file's bytes and name
 * stay in this page's memory and the worker's, and nothing is stored: "Delete my file now" ends
 * the worker and clears the conversation. */
export function useAgent() {
  const [page, setPage] = useState(started);
  // What the page holds now, for a function that has waited on the engine since it was drawn.
  const now = useRef(page);
  const worker = useRef<Worker>(undefined);
  const unanswered = useRef(new Map<number, (reply: Reply) => void>());
  const calls = useRef(0);
  const draws = useRef(0);
  // The calls run one after another, each on what the page learned from the one before.
  const last = useRef<Promise<void>>(Promise.resolve());
  // The calls applied whose turn hasn't come, none of which runs once it is closed, and the one on
  // the engine, which is never closed, since it has run: its own reply answers it.
  const queued = useRef(new Set<string>());
  const running = useRef("");
  // Whether answers go with what the user sends next, and not by themselves.
  const quiet = useRef(false);

  const chat = useChat({
    transport: new DefaultChatTransport({
      api: "/api/chat/",
      prepareSendMessagesRequest: ({ messages }) => ({ body: { messages: outgoing(messages, now.current.names) } }),
    }),
    sendAutomaticallyWhen: (sent) => !quiet.current && lastAssistantMessageIsCompleteWithToolCalls(sent),
  });
  const { messages, status } = chat;
  const replying = status === "submitted" || status === "streaming";

  useEffect(() => {
    startEngine();
    return () => worker.current?.terminate();
  }, []);

  // The route's error, a new one each time.
  useEffect(() => {
    if (chat.error) {
      showError("#chat-problem");
    }
  }, [chat.error]);

  // A call that waits for no one runs as its turn comes, after those before it in the reply.
  const [first] = waiting(messages);
  const due = status === "ready" && first && !changes(first) ? first : null;
  useEffect(() => {
    if (due) {
      run(due);
    }
  }, [due?.toolCallId]);

  // What the reply proposes and the user hasn't answered, all of it applied at once (ADR 0172).
  const proposed = replying ? [] : waiting(messages).filter((call) => changes(call) && !settledAs(call));
  const seen = new Map(proposed.map((call) => [call.toolCallId, linesOf(call)]));
  const shown = JSON.stringify([...seen]);
  useEffect(() => {
    const timer = setTimeout(() => set({ applicable: shown }), APPLY_AFTER_MS);
    return () => clearTimeout(timer);
  }, [shown]);

  function set(changed: Partial<typeof page>) {
    now.current = { ...now.current, ...changed };
    setPage(now.current);
  }

  /** Say an error of the page's, or what is `wrong` with a form's answers, and scroll to it (ADR 0210). */
  function problem(text: string, where: "problem" | "wrong" = "problem") {
    flushSync(() => set({ [where]: text }));
    showError(`#chat-${where}`);
  }

  // The engine.

  /** Start the engine afresh, ending one that runs, with every call it hasn't answered. */
  function startEngine() {
    worker.current?.terminate();
    endCalls("the engine was ended");
    worker.current = new Worker("/engine/worker.js", { type: "module" });
    worker.current.onerror = () => fail("this browser couldn't start it");
    worker.current.onmessage = ({ data }) => {
      if ("failed" in data) {
        fail(data.failed);
      } else if ("progress" in data) {
        set({ engine: engineState(data) });
      } else {
        unanswered.current.get(data.id)?.(data);
        unanswered.current.delete(data.id);
      }
    };
    engine("list_maps", {}).then((maps) => maps.error || set({ maps }));
  }

  function fail(why: string) {
    set({ engine: engineState({ failed: why }) });
    endCalls(`the engine couldn't load: ${why}`);
  }

  function endCalls(error: string) {
    unanswered.current.forEach((answer) => answer({ error }));
    unanswered.current.clear();
  }

  /** One call of the worker API, with the file's bytes beside it when `file` says so: its reply, a
   * download's bytes, or `{error}`. It waits while the engine loads. */
  function engine(call: string, args: object, file = false): Promise<Reply> {
    return new Promise((resolve) => {
      if (now.current.engine.phase === "failed") {
        resolve({ error: "the engine couldn't load" });
        return;
      }
      const id = calls.current++;
      unanswered.current.set(id, ({ out, error }) =>
        resolve(error ? { error } : out instanceof Uint8Array ? out : JSON.parse(out)),
      );
      const bytes = file ? now.current.file?.bytes : undefined;
      worker.current!.postMessage({ id, request: { call, args }, file: bytes });
    });
  }

  /** Whether `file`, which some work was for, is no longer the page's: the work is then dropped. */
  const gone = (file: typeof page.file) => Boolean(file) && now.current.file !== file;

  /** `work`, of the button `busy`, once the work before it is done, unless its file is gone by then. */
  function inTurn(busy: typeof page.busy, work: () => Promise<void>) {
    const { file } = now.current;
    last.current = last.current
      .then(() => {
        if (gone(file)) {
          return;
        }
        set({ busy });
        return work();
      })
      .catch(() => problem("Something went wrong on this page. Say it again, or reload the page."))
      .then(() => set({ busy: "" }));
  }

  // The agent's calls.

  /** Run a tool, and keep what the page learns from it, unless its file is gone. */
  async function runHere(tool: string, input: Reply): Promise<Reply> {
    const { file, song } = now.current;
    const done = await runTool(tool, input, { engine, song, hasFile: Boolean(file) });
    const { decisions } = done.song;
    const changed = decisions !== song.decisions;
    const asked = changed && decisions.length ? await requestForms(decisions) : null;
    if (!gone(file)) {
      set({ song: done.song, ...(changed && { asked, wrong: "" }) });
    }
    return done.output;
  }

  /** Run a call of the agent's as its turn comes, unless it has run or is closed by then, and give it
   * the reply, which goes back to the model when every call of its message has one. A change runs only
   * if its lines still are the ones the user saw, since a change before it may have moved the sections
   * they name. If not, it is proposed again with its new lines, and every call after it waits too. */
  function run(call: Call) {
    const { toolCallId } = call;
    if (settledAs(call)) {
      return;
    }
    settle([call], true);
    queued.current.add(toolCallId);
    inTurn("reply", async () => {
      if (!queued.current.has(toolCallId)) {
        return;
      }
      if (changes(call) && JSON.stringify(written(call)) !== JSON.stringify(seen.get(toolCallId))) {
        const settled = Object.entries(now.current.settled).filter(([id]) => !queued.current.has(id));
        queued.current.clear();
        set({ settled: Object.fromEntries(settled), again: toolCallId });
        return;
      }
      queued.current.delete(toolCallId);
      running.current = toolCallId;
      try {
        await answer(call, await runHere(toolOf(call), call.input));
      } finally {
        running.current = "";
      }
    });
  }

  async function answer(call: Call, output: Reply) {
    const { toolCallId } = call;
    const tool = toolOf(call);
    await chat.addToolOutput(
      output.error
        ? { tool, toolCallId, state: "output-error", errorText: output.error }
        : { tool, toolCallId, output },
    );
  }

  /** What is kept of a call, if it has run or is closed. An ID is the provider's, so any word. */
  function settledAs({ toolCallId }: Call) {
    const { settled } = now.current;
    return Object.hasOwn(settled, toolCallId) ? settled[toolCallId] : undefined;
  }

  /** A change's lines: what it proposes, or what it was once it has run or is closed. */
  function linesOf(call: Call): string[] {
    return settledAs(call)?.lines ?? written(call);
  }

  /** A change's lines from the sections as they are now. */
  function written(call: Call): string[] {
    const { song, maps } = now.current;
    const opens = madeBefore(messages, call).some((each) => toolOf(each) === "open_session" && (each.state !== "output-error" || settledAs(each)));
    return proposal(toolOf(call), call.input, song, maps, opens || Boolean(song.session));
  }

  /** Keep what is known of calls that run now, or that are closed and never will. The one on the engine
   * isn't closed, since it has run. */
  function settle(calls: Call[], ran: boolean) {
    const settled = { ...now.current.settled };
    for (const call of calls.filter(({ toolCallId }) => toolCallId !== running.current)) {
      settled[call.toolCallId] = { ran, lines: changes(call) ? linesOf(call) : [] };
    }
    set({ settled });
  }

  // The user's messages.

  /** What Enter in the composer and its button do, which the button says: with nothing typed, or a
   * plain yes to the lines as they are, apply what the reply proposes, and otherwise send what is
   * typed, which closes it. Nothing, while a reply comes or a call runs, or to lines only just up,
   * which the second half of a double press or click would apply unread. */
  function next(): "apply" | "send" | null {
    const { draft, draftTo, applicable, attached, busy } = now.current;
    const said = draft.trim();
    if (replying || busy) {
      return null;
    }
    if (proposed.length && (!said || (YES.test(said) && draftTo === shown))) {
      return applicable === shown ? "apply" : null;
    }
    return said || attached ? "send" : null;
  }

  function enter() {
    const does = next();
    const { draft } = now.current;
    if (does === "apply") {
      // The file just attached, if one was, is what they are applied to, so the agent hears of it.
      set({ draft: "", attached: false });
      waiting(messages).forEach(run);
    } else if (does === "send" && send(draft)) {
      set({ draft: "" });
    }
  }

  /** Send, once the call on the engine, if one is, has its reply, which then goes too. */
  function sendNext(go: () => void) {
    const sending = async () => {
      quiet.current = false;
      go();
    };
    quiet.current = true;
    if (running.current) {
      inTurn("reply", sending);
    } else {
      sending();
    }
  }

  /** Send what the user says, after word of a file attached since their last message. A call still
   * waiting, for the user or for its turn, is closed by it. The same message again, when the last had
   * no reply, is that one sent again. Whether it went: a conversation that has had all its messages
   * takes no more, and is left as it is. */
  function send(text: string): boolean {
    const parts = [now.current.attached ? ATTACHED : "", text.trim()]
      .filter(Boolean)
      .map((each) => ({ type: "text" as const, text: each }));
    const before = messages.at(-1);
    // As they leave the page, where two files' names read the same.
    const sent = (message: Pick<UIMessage, "parts">) => textOf(outgoing([{ ...message, id: "", role: "user" }], now.current.names)[0] as { parts: { text?: string }[] });
    if (before?.role === "user" && sent(before) === sent({ parts })) {
      retry();
      return true;
    }
    if (messages.filter(({ role }) => role === "user").length >= MOST_MESSAGES) {
      problem(FULL);
      return false;
    }
    if (parts.length) {
      settle(waiting(messages), false);
      queued.current.clear();
      set({ attached: false, problem: "" });
      sendNext(() => chat.sendMessage({ parts }));
    }
    return true;
  }

  /** Close the calls waiting, for the user or for their turn, so that none runs after this. Only the
   * last message's still are: a message closed any before it, for a reason they keep. */
  function close(why: string) {
    queued.current.clear();
    chat.setMessages((each) => {
      settle(waiting(each), false);
      return [...each.slice(0, -1), ...closed(each.slice(-1), why, running.current)];
    });
  }

  /** End the reply, if one is coming, and close the calls it made, so that nothing is sent until the
   * user writes. The reply writes nothing more once it is told to stop, so nothing here waits for its
   * end, and no click can come between. */
  function stop(why = "the user stopped the reply") {
    quiet.current = true;
    chat.stop();
    close(`not run: ${why}`);
  }

  /** Send the conversation again after an error. */
  function retry() {
    close("not run: the reply broke off");
    // Now, and not as it is sent, so that a second click can't send it twice.
    chat.clearError();
    sendNext(() => chat.sendMessage());
  }

  // The file.

  async function attach(picker: HTMLInputElement) {
    const [file] = picker.files ?? [];
    if (!file) {
      return;
    }
    if (!/\.midi?$/i.test(file.name)) {
      problem(`${file.name} isn't a .mid or .midi file`);
      return;
    }
    const data = await file.arrayBuffer().catch(() => null);
    // So that the same file can be chosen again.
    picker.value = "";
    if (!data) {
      problem(`${file.name} couldn't be read. It may have been moved or deleted, so choose it again.`);
      return;
    }
    const { names, file: before } = now.current;
    if (before) {
      stop("the user attached another file");
    }
    set({
      file: { name: file.name, bytes: new Uint8Array(data) },
      attached: true,
      names: [...names, file.name],
      song: noSong,
      asked: null,
      problem: "",
      said: "",
    });
    if (before) {
      // The engine drops the song of the file before this one.
      inTurn("attach", async () => void (await engine("reset", {})));
    }
  }

  function deleteFile() {
    // Before the engine ends, which answers the call it was running, then in no message.
    queued.current.clear();
    chat.stop();
    chat.setMessages([]);
    chat.clearError();
    set({ ...started(), said: "Your file is deleted: the engine that held it has ended, and starts again." });
    startEngine();
  }

  async function requestForms(decisions: Reply[]): Promise<Asked> {
    const forms: Asked["forms"] = [];
    for (const request of decisions) {
      const unmapped = request.kind === "unmapped_notes";
      const extra = unmapped ? await engine("kit_articulations", { map: request.details.kit }) : {};
      forms.push({ message: request.message, fields: form(request, extra.error ? {} : extra) });
    }
    return { at: ++draws.current, forms, values: startValues(forms.flatMap(({ fields }) => fields)) };
  }

  function changeForm(name: string, value: string | boolean) {
    const { asked } = now.current;
    set({ asked: { ...asked!, values: { ...asked!.values, [name]: value } } });
  }

  /** Run the forms' answers, the user's own, so with no second approval, and tell the agent. */
  function sendForms(event: SubmitEvent) {
    event.preventDefault();
    const { song, asked, maps, file } = now.current;
    const { tool, input } = formCall(song, asked!.values);
    const lines = proposal(tool, input, song, maps);
    inTurn("answers", async () => {
      const { error } = await runHere(tool, input);
      if (gone(file)) {
        return;
      }
      if (error) {
        problem(error, "wrong");
      } else {
        send(formMessage(lines, now.current.song.decisions));
      }
    });
  }

  // The download.

  /** Save the file last offered, unless a call has changed it since. */
  function download(kind: string) {
    inTurn("download", async () => {
      const { song, file, downloads } = now.current;
      if (song.offered !== kind) {
        return;
      }
      const out =
        kind === "remapped"
          ? await engine("remap", { ...song.remap?.args, download: true }, true)
          : await engine("download", { session_id: song.session });
      if (!file || gone(file)) {
        return;
      }
      if (!(out instanceof Uint8Array)) {
        problem(out.error ?? "Some requests still wait for an answer, so there is no file yet.");
        return;
      }
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([out as BlobPart], { type: "audio/midi" }));
      link.download = downloadName(file.name, downloads + 1, kind);
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), REVOKE_MS);
      set({ downloads: downloads + 1, said: `Saved as ${link.download}.`, problem: "" });
    });
  }

  return {
    page,
    messages,
    error: chat.error,
    replying,
    proposed,
    /** Whether what is proposed waits for a second OK, its lines having changed since the first. */
    again: proposed[0]?.toolCallId === page.again,
    attach,
    changeForm,
    deleteFile,
    download,
    enter,
    linesOf,
    next: next(),
    retry,
    send,
    sendForms,
    settledAs,
    stop: () => stop(),
    write: (draft: string) => set({ draft, draftTo: shown }),
  };
}
