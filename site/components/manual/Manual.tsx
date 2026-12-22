"use client";

import { type DragEvent, Fragment, type KeyboardEvent, type ReactNode } from "react";

import { capital, count, editBars } from "../../lib/forms.js";
import { cameUp, groupTabs, inSongOrder } from "../../lib/questions.js";
import { barsLabel, changeLines, conversionLines, creativeLines, remapLines } from "../../lib/review.js";
import type { Option, Section } from "../../lib/types";
import { Mascot } from "../Mascot";
import { Brand, CARD, HEADING, MAIN, SECONDARY } from "../Page";
import { WorkButton } from "../WorkButton";
import { Fields } from "./Fields";
import { Modal, QUIET } from "./Modal";
import { Requests } from "./Requests";
import { RoundCard } from "./RoundCard";
import { Next, STEP_ICONS, Sparkle, Spinner, Star, TAB_ICONS, Trash } from "./icons";
import {
  DRUMS,
  type Drawn,
  type GpChange,
  type GpForm,
  type KitsTab,
  type Page,
  SKIP,
  STEPS,
  type Step,
  TABS,
  type TabName,
  groupTitle,
  groupsOf,
  stateOf,
  useManual,
} from "./useManual";

const TAB_NAMES: Record<TabName, string> = {
  reperform: "Re-perform",
  remap: "Remap",
  guitarpro: "Guitar Pro",
};
const SMALL = "retro-btn bg-cream hover:bg-white text-ink rounded-xl px-3.5 py-2 text-xs font-mono font-bold";
/** The Guitar Pro tab's switch between its two forms. */
const GP_FORMS = {
  type: "segments",
  name: "direction",
  label: "Convert",
  options: [
    { value: "toMidi", label: "Guitar Pro → MIDI" },
    { value: "toGp", label: "MIDI → Guitar Pro" },
  ],
};
/** The most rows the form takes (section 7 of the Guitar Pro plan). */
const MAX_ROWS = 32;
const MAX_CHANGES = 64;
/** What is wrong with a field, under it, its margin keeping the field in view with it (ADR 0210). */
const MARK = "font-bold text-sm text-[#B91C3C] scroll-mt-28 scroll-mb-4";
const TITLE = "font-display font-bold text-xl mt-6 mb-2";

/** The manual mode: the steps from choosing a file to the download, Remap and Guitar Pro (ADRs 0097,
 * 0131 and 0189), over the engine in a Web Worker. It shows what useManual.ts holds, and sends nothing itself. */
export function Manual() {
  const manual = useManual();
  const { page, dialogs, works } = manual;
  const { engine, file, tab, step, sections, rounds, summary, remap, gp, toGp } = page;
  const ready = engine.phase === "ready";
  const kitsLoaded = page.kits.from.length > 0;
  /** Whether the button that leaves the shown step for `to` works, or that step is still being drawn. */
  const leaves = (to: string) => works(to) || works(`enter-${step}`);
  const song = file && (page.bars ? `${file.name} (${count(page.bars, "bar")})` : file.name);
  // The files the page holds, the MIDI file's and the Guitar Pro tab's, as the dialogs name them.
  const held = [...new Set([song, gp.file?.name, ...toGp.rows.map((row) => row.file?.name)].filter(Boolean))];
  const [files, them] = held.length > 1 ? ["files", "them"] : ["file", "it"];
  const yours = `your ${files}, ${listed(held as string[])}, and everything made from ${them}`;
  const more = page.cameUp.length > 0 ? cameUp(page.cameUp) : null;

  const changeTab = (event: KeyboardEvent) => {
    // The arrow keys, Home and End move between the tabs and show the one they reach, as the ARIA
    // tabs pattern has them.
    const at = TABS.indexOf(tab);
    const to = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: TABS.length - 1 }[event.key];
    if (to !== undefined) {
      event.preventDefault();
      manual.showTab(TABS[(to + TABS.length) % TABS.length]!, true);
    }
  };

  return (
    <div className="min-h-screen flex flex-col justify-between selection:bg-[#F28D35] selection:text-[#141218]">
      {/* Shown alone until the engine is ready, then replaced by the page (ADR 0125). */}
      <div
        id="loading"
        className="min-h-screen flex flex-col items-center justify-center gap-5 px-4 text-center"
        hidden={ready}
      >
        <div className="relative w-28 h-32 rounded-t-full rounded-b-2xl iridescent-mesh border-2 border-ink shadow-[4px_4px_0px_#141218] flex items-center justify-center overflow-hidden">
          <div className="absolute -top-1 -right-1 w-14 h-14 rounded-full bg-cream/35 blur-[1px]" />
          <Mascot className="w-24 h-24 animate-bob relative z-10" />
        </div>
        <p className="wordmark font-display text-4xl sm:text-5xl font-bold tracking-tight text-ink leading-none">
          human-o-matic
        </p>
        <div className="w-full max-w-xs">
          <label htmlFor="engine" className="sr-only">
            The engine
          </label>
          <progress id="engine" max="1" value={engine.value} className="engine-bar" hidden={engine.phase === "failed"} />
        </div>
        <p id="engine-status" role="status" className="font-mono text-sm text-ink/75">
          {engine.text}
        </p>
        <button
          type="button"
          id="reload"
          className="retro-btn iridescent-pill text-ink font-display font-bold text-base px-6 py-2.5 rounded-2xl"
          hidden={engine.phase !== "failed"}
          onClick={() => location.reload()}
        >
          Reload the page
        </button>
        {/* As the one in the page's header, for while the engine loads or if it can't. */}
        <a id="loading-mode" href="/" className={SMALL}>
          Change mode
        </a>
      </div>

      <div id="app" className="flex-1 flex flex-col" hidden={!ready} inert={!ready}>
        <div className="w-full max-w-4xl mx-auto px-4 sm:px-6 pt-6 sm:pt-8 pb-12 flex-1 relative">
          <header className="mb-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
              <Brand />
              <div className="flex flex-wrap items-center gap-3 self-start sm:self-center">
                <a
                  id="change-mode"
                  href="/"
                  className={SMALL}
                  onClick={(event) => {
                    if (held.length > 0) {
                      event.preventDefault();
                      manual.openDialog(dialogs.mode.current);
                    }
                  }}
                >
                  Change mode
                </a>
                <button
                  type="button"
                  id="last-applied"
                  className={SMALL}
                  hidden={!page.session || tab !== "reperform"}
                  onClick={() => manual.openDialog(dialogs.applied.current)}
                >
                  {page.lastApplied}
                </button>
              </div>
            </div>

            <div
              id="tabs"
              role="tablist"
              aria-label="What to do with your file"
              className="mt-12 mb-5 flex flex-wrap items-center gap-3"
              onKeyDown={changeTab}
            >
              {TABS.map((name) => (
                <button
                  key={name}
                  type="button"
                  role="tab"
                  id={`${name}-tab`}
                  aria-selected={name === tab}
                  aria-controls={name}
                  tabIndex={name === tab ? 0 : -1}
                  className="retro-btn bg-cream hover:bg-white text-ink font-display font-bold text-base sm:text-lg px-4 py-2 rounded-xl flex items-center gap-2"
                  onClick={() => manual.showTab(name)}
                >
                  {TAB_ICONS[name]}
                  {TAB_NAMES[name]}
                </button>
              ))}
            </div>

            <nav id="steps-nav" aria-label="Steps" className="mb-5" hidden={tab !== "reperform"}>
              <ol id="steps" className="flex flex-wrap items-center gap-2">
                {STEPS.map((name, index) => (
                  <li key={name}>
                    <WorkButton
                      type="button"
                      data-step={name}
                      className="step retro-btn bg-cream hover:bg-white text-ink font-semibold text-xs sm:text-sm px-3 py-1.5 rounded-xl flex items-center gap-1.5"
                      disabled={index > STEPS.indexOf(page.reached)}
                      aria-current={name === step ? "step" : undefined}
                      working={works(`go-${name}`) || works(`enter-${name}`)}
                      onClick={() => manual.moveOn(`go-${name}`, false, () => manual.go(name))}
                    >
                      {STEP_ICONS[name]}
                      {`${index + 1} ${capital(name)}`}
                    </WorkButton>
                  </li>
                ))}
              </ol>
            </nav>
          </header>

          <main>
            <p id="status" role="status" className="font-mono text-sm text-ink/75 empty:hidden mb-3">
              <Fragment key={page.status.at}>{page.status.text}</Fragment>
            </p>
            {/* That a button works, for a screen reader, which its drawing isn't read by (ADR 0209). */}
            <p id="working" role="status" className="sr-only">
              {Object.keys(page.working).some(works) && "Working"}
            </p>
            <p id="problem" role="alert" className="font-bold text-[#B91C3C] empty:hidden mb-3 scroll-my-4">
              <Fragment key={page.problem.at}>{page.problem.text}</Fragment>
            </p>

            <div id="reperform" role="tabpanel" aria-labelledby="reperform-tab" hidden={tab !== "reperform"}>
              <StepCard
                name="file"
                title="Choose a file"
                step={step}
                cta={
                  <WorkButton
                    type="button"
                    id="to-kits"
                    working={leaves("go-kits")}
                    icon={<Next />}
                    className={`next ${MAIN}`}
                    disabled={!file}
                    onClick={() => manual.moveOn("go-kits", false, () => manual.go("kits"))}
                  >
                    Next: Kits
                  </WorkButton>
                }
              >
                <p id="deleted" role="status" className="font-mono text-sm mb-3 empty:hidden">
                  {page.deleted}
                </p>
                <p className="mb-4">
                  Choose a drum MIDI file, answer a few questions about it, and download it re-performed, to drag into
                  your DAW.
                </p>
                <FilePicker prefix="" name={file?.name} choose={manual.choose} />
                <div className="mt-6 pt-4 border-t-2 border-dashed border-ink/25 text-sm text-ink/75">
                  <h3 className="font-display font-bold text-lg text-ink mb-2">Your file</h3>
                  <p className="mb-2">
                    Your MIDI file stays on your computer: it is processed in your browser and never uploaded. The page
                    never sends your file, its name or its notes. Our host may keep request logs, under its own policy.
                    Only use files you have the right to use.
                  </p>
                  <p>This site is run by its owner, who you can reach at thedevelobear@gmail.com.</p>
                </div>
              </StepCard>

              <StepCard
                name="kits"
                title="Kits"
                step={step}
                cta={
                  <WorkButton
                    id="open"
                    working={works("open")}
                    icon={<Next />}
                    form="kits-form"
                    className={`next ${MAIN}`}
                    disabled={!kitsLoaded}
                  >
                    Open the song
                  </WorkButton>
                }
              >
                <form id="kits-form" onSubmit={manual.openSong}>
                  <KitPickers ids={["from-map", "to-map"]} tab="reperform" manual={manual} />
                  <p className="font-mono text-xs text-ink/75 mb-4">Changing a kit opens the song again.</p>
                </form>
              </StepCard>

              <StepCard
                name="check"
                title="Check"
                step={step}
                cta={
                  <WorkButton
                    form="check-form"
                    className={`next ${MAIN}`}
                    working={leaves("confirm")}
                    icon={<Next />}
                  >
                    Confirm
                  </WorkButton>
                }
              >
                <p id="opened-facts" className="font-mono text-sm font-bold mb-2">
                  {`${count(page.bars, "bar")} in ${count(page.table.length, "section")}.`}
                </p>
                <p className="mb-3">
                  The sections found, and what the file leaves unclear. You can change the sections in step 5.
                </p>
                <ol id="check-sections" className="strip">
                  {page.table.map((section) => (
                    <li key={section.start}>{stripLabel(section)}</li>
                  ))}
                </ol>
                <form id="check-form" onSubmit={manual.confirmCheck}>
                  <div id="requests">
                    {page.check && (
                      <Requests
                        asked={page.check}
                        prefix="request"
                        onChange={manual.answerCheck}
                        onKits={() => manual.moveOn("go-kits", false, () => manual.go("kits"))}
                      />
                    )}
                    {page.check?.forms.length === 0 && <p>Nothing else to check: confirm the sections to go on.</p>}
                  </div>
                </form>
              </StepCard>

              <StepCard
                name="drummer"
                title="Drummer"
                step={step}
                sparkles
                cta={
                  <WorkButton
                    type="button"
                    id="to-sections"
                    working={leaves("go-sections")}
                    icon={<Next />}
                    className={`next ${MAIN}`}
                    onClick={() => manual.moveOn("go-sections", true, () => manual.go("sections"))}
                  >
                    Next: Sections
                  </WorkButton>
                }
              >
                <div id="song-round" className="round">
                  <RoundOf drawn={page.drawn.song} page={page} onChange={manual.update} />
                </div>
              </StepCard>

              <StepCard
                name="sections"
                title="Sections"
                step={step}
                cta={
                  <>
                    <WorkButton
                      type="button"
                      id="next-group"
                      working={works("next-group")}
                      icon={<Next />}
                      className={`secondary ${SECONDARY}`}
                      disabled={!sections || isLastGroup(page)}
                      onClick={() => manual.moveOn("next-group", true, manual.nextGroup)}
                    >
                      Next group
                    </WorkButton>
                    <WorkButton
                      type="button"
                      id="to-review"
                      working={leaves("go-review")}
                      icon={<Next />}
                      className={`next ${MAIN}`}
                      onClick={() => manual.moveOn("go-review", true, () => manual.go("review"))}
                    >
                      Next: Review
                    </WorkButton>
                  </>
                }
              >
                {sections && <Sections manual={manual} />}
              </StepCard>

              <StepCard
                name="review"
                title="Review"
                step={step}
                cta={
                  <WorkButton
                    type="button"
                    id="to-download"
                    working={leaves("go-download")}
                    icon={<Next />}
                    className={`next ${MAIN}`}
                    onClick={() => manual.moveOn("go-download", false, () => manual.go("download"))}
                  >
                    Next: Download
                  </WorkButton>
                }
              >
                <h3 className="font-display font-bold text-xl mb-2">Your answers</h3>
                <ol id="answers" className="answered">
                  {summary && <Answers page={page} works={works} onChange={manual.changeAnswers} />}
                </ol>
                <h3 className={TITLE}>Each section</h3>
                <ol id="said" className="list-decimal pl-6 space-y-1">
                  {page.said.map(({ start, bars, group, take, skip, says }) => (
                    <li key={start}>
                      {`${group}: ${barsLabel(start, bars)}, take ${take}${skip ? ", left as it came in" : ""}: ${says}`}
                    </li>
                  ))}
                </ol>
                <h3 className={TITLE}>What to listen for</h3>
                <ul id="heard" className="list-disc pl-6 space-y-1">
                  {page.reviewed && <Lines lines={listenFor(summary)} />}
                </ul>
                <p id="asked" className="font-mono text-sm my-4">
                  {summary && `Questions asked: ${page.asked.size}`}
                </p>
              </StepCard>

              <StepCard
                name="download"
                title="Download"
                step={step}
                cta={
                  <WorkButton
                    type="button"
                    id="get"
                    working={works("get")}
                    className={`next ${MAIN}`}
                    onClick={manual.download}
                  >
                    Download the file
                  </WorkButton>
                }
              >
                <p id="saved" role="status" className="font-mono text-sm mt-3 empty:hidden">
                  {page.saved}
                </p>
                <p id="listen" className="mt-3">
                  {page.toKit &&
                    `Drag the file onto the track whose drum instrument is ${manual.kitName(page.toKit)}, and play ` +
                      "it from bar 1, or from the first bar of a section the review lists." +
                      (summary ? ` Listen for: ${listenFor(summary).join("; ")}.` : "")}
                </p>
              </StepCard>
            </div>

            {/* Remap: a file, its kits, the requests that came up and the download, with no sections or
                style (ADR 0131). */}
            <section id="remap" role="tabpanel" aria-labelledby="remap-tab" hidden={tab !== "remap"}>
              <div className={CARD}>
                <h2 id="remap-title" tabIndex={-1} className={`${HEADING} mb-4`}>
                  Remap to another kit
                </h2>
                <p className="mb-4">
                  Move a drum MIDI file to another kit&apos;s notes, and change nothing else: every note keeps its
                  timing and velocity, and plays the same drum in the kit you choose. Nothing is re-performed, and your
                  file stays in your browser.
                </p>
                <form id="remap-form" onSubmit={manual.remapSong}>
                  <FilePicker prefix="remap-" name={file?.name} choose={manual.choose} />
                  <KitPickers ids={["remap-from", "remap-to"]} tab="remap" manual={manual} />
                  <div id="remap-requests">
                    {remap.asked && (
                      <Requests
                        asked={remap.asked}
                        prefix="remap-request"
                        onChange={manual.answerRemap}
                        onKits={() => document.getElementById("remap-from")?.focus()}
                      />
                    )}
                  </div>
                </form>
                <div id="remap-done" hidden={!remap.done}>
                  <h3 className={TITLE}>What to listen for</h3>
                  <ul id="remap-heard" className="list-disc pl-6 space-y-1">
                    {remap.summary && <Lines lines={orEvery(remapLines(remap.summary))} />}
                  </ul>
                  <p id="remap-listen" className="mt-3">
                    {remap.summary &&
                      `Drag the file onto the track whose drum instrument is ${manual.kitName(remap.summary.to_kit)}, and play it.`}
                  </p>
                  <p id="remap-saved" role="status" className="font-mono text-sm mt-3 empty:hidden">
                    {remap.saved}
                  </p>
                </div>
              </div>
              <div className="cta">
                <WorkButton
                  id="remap-run"
                  working={works("remap-run")}
                  icon={<Next />}
                  form="remap-form"
                  className={`next ${MAIN}`}
                  disabled={!file || !kitsLoaded}
                  hidden={remap.done}
                >
                  Remap
                </WorkButton>
                <WorkButton
                  type="button"
                  id="remap-get"
                  working={works("remap-get")}
                  className={`next ${MAIN}`}
                  hidden={!remap.done}
                  onClick={manual.downloadRemap}
                >
                  Download the file
                </WorkButton>
              </div>
            </section>

            {/* Guitar Pro: a file of its own, what plays each track, the requests that came up and the zip
                (ADR 0189). */}
            <section id="guitarpro" role="tabpanel" aria-labelledby="guitarpro-tab" hidden={tab !== "guitarpro"}>
              <GuitarPro manual={manual} />
            </section>
          </main>

          <footer id="delete-box" className="mt-7 gap-4 flex flex-col items-start" hidden={held.length === 0}>
            <button
              type="button"
              id="delete"
              className="retro-btn bg-cream hover:bg-[#FDE8EC] text-ink hover:text-[#B91C3C] font-mono font-bold text-xs px-2 py-1.5 rounded-xl flex items-center gap-2"
              aria-describedby="delete-about"
              onClick={() => manual.openDialog(dialogs.deleting.current)}
            >
              <Trash className="w-4 h-4" />
              <span>Delete my file now</span>
            </button>
            <p id="delete-about" className="text-xs text-ink/75">
              {`Ends the engine, which holds your ${files} and everything made from ${them}, and starts again from step 1.`}
            </p>
          </footer>
        </div>

        {/* What the page has just applied; #status says it to assistive technology. */}
        <div
          id="toast"
          className={`fixed bottom-5 right-5 z-50 translate-y-24 opacity-0 pointer-events-none bg-cream retro-box rounded-2xl px-4 py-3 max-w-sm flex items-center gap-3 ${page.toast.shown ? "shown" : ""}`}
          aria-hidden="true"
        >
          <div className="w-8 h-8 rounded-xl iridescent-mesh border-2 border-ink flex items-center justify-center shrink-0">
            <Star className="w-4 h-4" />
          </div>
          <div className="text-xs sm:text-sm">
            <p id="toast-title" className="font-bold text-ink">
              {page.toast.title}
            </p>
            <p id="toast-body" className="font-mono text-xs text-ink/80 line-clamp-4">
              {page.toast.body}
            </p>
          </div>
        </div>

        <Modal
          ref={dialogs.applied}
          id="applied"
          title="What's applied"
          under={`Questions so far: ${page.asked.size}`}
          wide
          buttons={[{ value: "close", label: "Close", className: QUIET }]}
        >
          <ol id="applied-list" className="applied modal-body">
            <Applied page={page} />
          </ol>
        </Modal>
        <Modal
          ref={dialogs.more}
          id="more"
          title={more?.title ?? ""}
          wide
          describedBy="more-what"
          buttons={[{ value: "answer", label: "Answer it", className: "iridescent-pill" }]}
          onClose={(value) => value === "answer" && manual.answerCameUp()}
        >
          <div id="more-what" className="modal-body text-sm">
            {more && (
              <>
                <p className="mb-3">{more.lead}</p>
                {more.asked.map(({ question, where }: { question: string; where: string }) => (
                  <Fragment key={question}>
                    <p className="font-bold mb-1">{question}</p>
                    <p className="font-mono text-xs text-ink/75 mb-3">{where}</p>
                  </Fragment>
                ))}
                <p>{more.after}</p>
              </>
            )}
          </div>
        </Modal>
        <Modal
          ref={dialogs.deleting}
          id="delete"
          title={`Delete your ${files} now?`}
          danger
          describedBy="delete-what"
          buttons={[
            { value: "keep", label: `Keep my ${files}`, className: QUIET },
            { value: "delete", label: `Yes, delete ${them}`, className: "bg-[#E2587A]" },
          ]}
          onClose={(value) => value === "delete" && manual.deleteFile()}
        >
          <div className="modal-body">
            <p id="delete-what" className="text-sm text-ink/80">
              {held.length > 0 && `This ends the engine, which holds ${yours}, and starts again from step 1.`}
            </p>
          </div>
        </Modal>
        <Modal
          ref={dialogs.mode}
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
              {held.length > 0 && `This page drops ${yours}, and the mode you choose next starts afresh.`}
            </p>
          </div>
        </Modal>
      </div>
    </div>
  );
}

/** A step of Re-perform: its card and its call to action, shown while it is the page's step. */
function StepCard(props: {
  name: Step;
  title: string;
  step: Step;
  sparkles?: boolean;
  cta: ReactNode;
  children: ReactNode;
}) {
  const { name, title, step, sparkles, cta, children } = props;
  const heading = (
    <h2 id={`${name}-title`} tabIndex={-1} className={sparkles ? HEADING : `${HEADING} mb-4`}>
      {title}
    </h2>
  );
  return (
    <section id={name} aria-labelledby={`${name}-title`} hidden={name !== step}>
      <div className={CARD}>
        {sparkles ? (
          <div className="flex items-center gap-2.5 mb-2">
            {heading}
            <Sparkle />
          </div>
        ) : (
          heading
        )}
        {children}
      </div>
      <div className="cta">{cta}</div>
    </section>
  );
}

/** The files a picker takes. */
const FILES = {
  midi: { label: "A drum MIDI file, .mid or .midi, up to 512 KB", accept: ".mid,.midi" },
  score: { label: "A Guitar Pro file, .gp, up to 2 MB", accept: ".gp" },
  clip: { label: "Its MIDI file, .mid or .midi, up to 512 KB", accept: ".mid,.midi" },
};

/** A tab's file picker, which another's of the same `kind` lets go of its file for, and the file
 * chosen. */
function FilePicker(props: {
  prefix: string;
  kind?: keyof typeof FILES;
  name?: string;
  choose: ReturnType<typeof useManual>["choose"];
  /** Whether the engine reads the file chosen. Another can still be chosen in its place. */
  working?: boolean;
  /** Why it can't be left as it is. */
  problem?: string;
}) {
  const { prefix, kind = "midi", name, choose, working, problem } = props;
  const { label, accept } = FILES[kind];
  const drop = (event: DragEvent) => {
    event.preventDefault();
    choose(event.dataTransfer.files[0]);
  };
  return (
    <>
      <div
        id={`${prefix}drop`}
        className="border-2 border-dashed border-ink rounded-2xl p-4 sm:p-5 bg-parchment/55 halftone-subtle mb-4"
        onDragOver={(event) => event.preventDefault()}
        onDrop={drop}
      >
        <label htmlFor={`${prefix}${kind}`} className="block font-bold mb-2">
          {label}
        </label>
        <input
          id={`${prefix}${kind}`}
          type="file"
          accept={accept}
          aria-invalid={problem ? true : undefined}
          aria-describedby={problem && `${prefix}${kind}-problem`}
          className="max-w-full font-mono text-sm rounded-xl file:mr-3 file:rounded-xl file:px-3 file:py-1.5 file:font-bold file:text-ink"
          onChange={({ currentTarget }) => choose(currentTarget.files?.[0], currentTarget)}
        />
        <p className="font-mono text-xs text-ink/75 mt-2">Or drop it here.</p>
        {problem && (
          <p id={`${prefix}${kind}-problem`} className={MARK}>
            {problem}
          </p>
        )}
      </div>
      <p id={`${prefix}chosen`} className="font-mono text-sm mb-4 empty:hidden">
        {name && `Chosen: ${name}`}
        {working && <Spinner className="ml-2" />}
      </p>
    </>
  );
}

/** A tab's two kits: where the file came from, and what will play it. */
function KitPickers(props: { ids: [string, string]; tab: KitsTab; manual: ReturnType<typeof useManual> }) {
  const { ids, tab, manual } = props;
  const { kits, chosen } = manual.page;
  const picker = (id: string, name: string, label: string, side: "from" | "to", options: Option[]) => (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        name={name}
        value={chosen[tab][side]}
        onChange={(event) => manual.chooseKit(tab, side, event.target.value)}
      >
        {options.map(({ value, label: kit }) => (
          <option key={value} value={value}>
            {kit}
          </option>
        ))}
      </select>
    </div>
  );
  return (
    <>
      {picker(ids[0], "from_map", "Where did this MIDI come from?", "from", kits.from)}
      {picker(ids[1], "to_map", "Which drum instrument will play it?", "to", kits.to)}
    </>
  );
}

/** The Guitar Pro tab: a switch between its two forms, each keeping what it holds while the other is
 * shown. */
export function GuitarPro({ manual }: { manual: ReturnType<typeof useManual> }) {
  const { gpForm } = manual.page;
  return (
    <>
      <div className="mb-4">
        <Fields
          fields={[GP_FORMS]}
          prefix="gp"
          values={{ direction: gpForm }}
          onChange={(_, form) => manual.showGpForm(form as GpForm)}
        />
      </div>
      <div id="to-midi" hidden={gpForm !== "toMidi"}>
        <ToMidi manual={manual} />
      </div>
      <div id="to-gp" hidden={gpForm !== "toGp"}>
        <ToGp manual={manual} />
      </div>
    </>
  );
}

/** The song's tracks, each with what plays it, and once it is converted, what was changed and the zip. */
function ToMidi({ manual }: { manual: ReturnType<typeof useManual> }) {
  const { works } = manual;
  const { gp, kits } = manual.page;
  // By number, as Guitar Pro lists them, since two tracks can have one name.
  const names = gp.tracks.map(({ name }, at) => `${at + 1}. ${name || "No name"}`);
  return (
    <>
      <div className={CARD}>
        <h2 id="guitarpro-title" tabIndex={-1} className={`${HEADING} mb-4`}>
          Guitar Pro to MIDI
        </h2>
        <p className="mb-4">
          Turn a Guitar Pro song into a MIDI file for each track, written for the instrument that will play it. Every
          file starts at bar 1 and has the song&apos;s tempo and time signatures. Your file stays in your browser.
        </p>
        <form id="gp-form" onSubmit={manual.convertGp}>
          <FilePicker prefix="gp-" kind="score" name={gp.file?.name} choose={manual.chooseGp} working={works("gp-score")} />
          {gp.tracks.length > 0 && <h3 className={TITLE}>What plays each track?</h3>}
          <div id="gp-tracks">
            {gp.tracks.map(({ drums }, at) => {
              const id = `gp-track-${at}`;
              const refused = gp.refused[at];
              const players = drums ? kits.to : [...gp.guitars, { value: "plain", label: "Plain MIDI" }];
              return (
                <div key={at} className="field">
                  <label htmlFor={id}>{names[at]}</label>
                  <select
                    id={id}
                    required
                    value={gp.choices[at]}
                    aria-invalid={refused ? true : undefined}
                    aria-describedby={refused && `${id}-refused`}
                    onChange={(event) => manual.chooseInstrument(at, event.target.value)}
                  >
                    {!gp.choices[at] && <option value="">Choose a drum kit, or skip it</option>}
                    <option value={SKIP}>Skip</option>
                    {players.map(({ value, label }) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                  {refused && (
                    <p id={`${id}-refused`} className={MARK}>
                      {refused}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
          <div id="gp-requests">
            {Object.entries(gp.asked).map(([at, asked]) => (
              // Two drum tracks can ask the same, so each one's questions are a group with its name.
              <div key={at} role="group" aria-labelledby={`gp-asks-${at}`}>
                <h3 id={`gp-asks-${at}`} className={TITLE}>
                  {names[Number(at)]}
                </h3>
                <Requests
                  asked={asked}
                  prefix={`gp-request-${at}`}
                  onChange={(name, value) => manual.answerGp(Number(at), name, value)}
                />
              </div>
            ))}
          </div>
        </form>
        <div id="gp-done" hidden={!gp.made}>
          <h3 className={TITLE}>What was changed or left out</h3>
          <ul id="gp-changes" className="list-disc pl-6 space-y-1">
            {gp.made && <Lines lines={changeLines(gp.made, names)} />}
          </ul>
          <p id="gp-listen" className="mt-3">
            The download is a zip. Drag each file in it to bar 1 of the track whose instrument is at the end of its name.
          </p>
          <p id="gp-saved" role="status" className="font-mono text-sm mt-3 empty:hidden">
            {gp.saved}
          </p>
        </div>
      </div>
      <div className="cta">
        <WorkButton
          id="gp-run"
          working={works("gp-run")}
          icon={<Next />}
          form="gp-form"
          className={`next ${MAIN}`}
          disabled={kits.to.length === 0 || gp.choices.every((choice) => choice === SKIP)}
          hidden={gp.made !== null}
        >
          Convert
        </WorkButton>
        <WorkButton
          type="button"
          id="gp-get"
          working={works("gp-get")}
          className={`next ${MAIN}`}
          hidden={gp.made === null}
          onClick={manual.downloadGp}
        >
          Download the zip
        </WorkButton>
      </div>
    </>
  );
}

/** MIDI files, a row each, with the track each goes in and what played it, the requests and refusals
 * under their rows, and once they are converted, what was changed and the .gp (ADR 0194). */
function ToGp({ manual }: { manual: ReturnType<typeof useManual> }) {
  const { works } = manual;
  const { toGp, kits, instruments } = manual.page;
  const names = toGp.rows.map(({ track }, at) => `${at + 1}. ${track || "No name"}`);
  const guitars: { id: string; name: string; tunings: string[] }[] = instruments?.guitars ?? [];
  const types = [
    { value: DRUMS, label: "A drum kit" },
    ...guitars.map(({ id, name }) => ({ value: id, label: name })),
    { value: "bass", label: "Bass" },
    { value: "other", label: "Other" },
  ];
  return (
    <>
      <div className={CARD}>
        <h2 id="to-gp-title" tabIndex={-1} className={`${HEADING} mb-4`}>
          MIDI to Guitar Pro
        </h2>
        <p className="mb-4">
          Turn MIDI files, one for each instrument, into one Guitar Pro song, with note lengths, strings and playing
          techniques written as notation. Export each file from your DAW as one clip that covers the song from bar 1.
          Rows with the same track name become one track. A clip doesn&apos;t carry the song&apos;s changes of time
          signature or tempo, so add each from the bar it starts on, as your DAW&apos;s ruler numbers it. Your files
          stay in your browser.
        </p>
        <form id="to-gp-form" onSubmit={manual.convertToGp}>
          <div className="field">
            <label htmlFor="to-gp-bpm">The song&apos;s tempo, in BPM</label>
            <input
              id="to-gp-bpm"
              type="number"
              required
              min={3.577}
              max={1000}
              step="any"
              value={toGp.bpm}
              onChange={(event) => manual.setBpm(event.target.value)}
            />
          </div>
          <div id="to-gp-song-changes">
            {toGp.changes.map((change, at) => {
              const id = `to-gp-change-${change.key}`;
              const marked = (field: string) =>
                change.problem?.field === field
                  ? ({ "aria-invalid": true, "aria-describedby": `${id}-problem` } as const)
                  : {};
              const time = change.kind === "time";
              return (
                <fieldset key={change.key} id={id}>
                  <legend>{`Change ${at + 1}`}</legend>
                  <div className="field">
                    <label htmlFor={`${id}-bar`}>From bar</label>
                    <input
                      id={`${id}-bar`}
                      type="number"
                      required
                      min={1}
                      max={10000}
                      step={1}
                      value={change.bar}
                      {...marked("bar")}
                      onChange={(event) => manual.changeChange(change.key, { bar: event.target.value })}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor={`${id}-kind`}>What changes?</label>
                    <select
                      id={`${id}-kind`}
                      value={change.kind}
                      onChange={(event) =>
                        manual.changeChange(change.key, { kind: event.target.value as GpChange["kind"] })
                      }
                    >
                      <option value="time">The time signature</option>
                      <option value="tempo">The tempo</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor={`${id}-value`}>{time ? "Time signature, such as 5/4" : "Tempo, in BPM"}</label>
                    <input
                      id={`${id}-value`}
                      type={time ? "text" : "number"}
                      required
                      {...(!time && { min: 3.577, max: 1000, step: "any" })}
                      value={change.value}
                      {...marked("value")}
                      onChange={(event) => manual.changeChange(change.key, { value: event.target.value })}
                    />
                  </div>
                  {change.problem && (
                    // Its margin keeps the change's first field in view with it.
                    <p id={`${id}-problem`} className="font-bold text-sm text-[#B91C3C] scroll-mt-72 scroll-mb-4">
                      {change.problem.text}
                    </p>
                  )}
                  <button
                    type="button"
                    id={`${id}-remove`}
                    className={SMALL}
                    onClick={() => manual.removeChange(change.key)}
                  >
                    Remove this change
                  </button>
                </fieldset>
              );
            })}
          </div>
          <button
            type="button"
            id="to-gp-add-change"
            className={SMALL}
            disabled={toGp.changes.length >= MAX_CHANGES}
            onClick={manual.addChange}
          >
            + Add a change
          </button>
          <div id="to-gp-rows">
            {toGp.rows.map((row, at) => {
              const id = `to-gp-${row.key}`;
              const strung = row.type === "bass" ? instruments?.bass : guitars.find(({ id }) => id === row.type);
              return (
                // The design's card for each row, its legend the row's number and track.
                <fieldset key={row.key} id={`${id}-row`}>
                  <legend>{names[at]}</legend>
                  <FilePicker
                    prefix={`${id}-`}
                    kind="clip"
                    name={row.file?.name}
                    problem={row.missing ? "Choose this row's MIDI file." : undefined}
                    choose={(chosen) => manual.chooseRowFile(row.key, chosen)}
                  />
                  <div className="field">
                    <label htmlFor={`${id}-track`}>Track name</label>
                    <input
                      id={`${id}-track`}
                      type="text"
                      required
                      value={row.track}
                      onChange={(event) => manual.nameRow(row.key, event.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor={`${id}-type`}>What played it?</label>
                    <select
                      id={`${id}-type`}
                      required
                      value={row.type}
                      // Where an Other row's refusal is marked, as it has no tuning.
                      aria-invalid={row.refused && !strung ? true : undefined}
                      aria-describedby={row.refused && !strung ? `${id}-refused` : undefined}
                      onChange={(event) => manual.chooseRowType(row.key, event.target.value)}
                    >
                      {!row.type && <option value="">Choose what played it</option>}
                      {types.map(({ value, label }) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </div>
                  {row.type === DRUMS && (
                    <div className="field">
                      <label htmlFor={`${id}-kit`}>Which drum kit was it made for?</label>
                      <select
                        id={`${id}-kit`}
                        required
                        value={row.kit}
                        onChange={(event) => manual.chooseRowKit(row.key, event.target.value)}
                      >
                        {!row.kit && <option value="">Choose a drum kit</option>}
                        {kits.from.map(({ value, label }) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  {strung && (
                    <div className="field">
                      <label htmlFor={`${id}-tuning`}>Tuning</label>
                      <select
                        id={`${id}-tuning`}
                        value={row.tuning}
                        aria-invalid={row.refused ? true : undefined}
                        aria-describedby={row.refused ? `${id}-refused` : undefined}
                        onChange={(event) => manual.chooseTuning(row.key, event.target.value)}
                      >
                        {strung.tunings.map((tuning: string) => (
                          <option key={tuning} value={tuning}>
                            {tuning}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  {row.refused && (
                    <p id={`${id}-refused`} className={MARK}>
                      {row.refused}
                    </p>
                  )}
                  {row.asked && (
                    <Requests
                      asked={row.asked}
                      prefix={`${id}-request`}
                      onChange={(name, value) => manual.answerRow(row.key, name, value)}
                      onKits={() => document.getElementById(`${id}-kit`)?.focus()}
                    />
                  )}
                  <button type="button" id={`${id}-remove`} className={SMALL} onClick={() => manual.removeRow(row.key)}>
                    Remove this row
                  </button>
                </fieldset>
              );
            })}
          </div>
          <button
            type="button"
            id="to-gp-add"
            className={`secondary ${SECONDARY} mt-6`}
            disabled={toGp.rows.length >= MAX_ROWS}
            onClick={manual.addRow}
          >
            + Add instrument
          </button>
        </form>
        <div id="to-gp-done" hidden={!toGp.made}>
          <h3 className={TITLE}>What was changed or left out</h3>
          <ul id="to-gp-changes" className="list-disc pl-6 space-y-1">
            {toGp.made && <Lines lines={changeLines(toGp.made, names)} />}
          </ul>
          <p id="to-gp-listen" className="mt-3">
            The download is one Guitar Pro file, with a track for each track name. Open it in Guitar Pro 7 or later.
          </p>
          <p id="to-gp-saved" role="status" className="font-mono text-sm mt-3 empty:hidden">
            {toGp.saved}
          </p>
        </div>
      </div>
      <div className="cta">
        <WorkButton
          id="to-gp-run"
          working={works("to-gp-run")}
          icon={<Next />}
          form="to-gp-form"
          className={`next ${MAIN}`}
          // Enter in a field clicks it too, and the click comes before the fields are checked.
          onClick={manual.settleNames}
          disabled={kits.from.length === 0 || toGp.rows.length === 0}
          hidden={toGp.made !== null}
        >
          Convert
        </WorkButton>
        <WorkButton
          type="button"
          id="to-gp-get"
          working={works("to-gp-get")}
          className={`next ${MAIN}`}
          hidden={toGp.made === null}
          onClick={manual.downloadToGp}
        >
          Download the .gp
        </WorkButton>
      </div>
    </>
  );
}

/** A round as drawn, anew each time. */
function RoundOf(props: { drawn?: Drawn; page: Page; onChange: ReturnType<typeof useManual>["update"] }) {
  const { drawn, page, onChange } = props;
  return (
    drawn && (
      <RoundCard
        key={drawn.at}
        round={drawn.round}
        state={stateOf(page.rounds[drawn.round.key], drawn.round)}
        onChange={onChange}
      />
    )
  );
}

function stripLabel({ group, label, name }: Section): string {
  return `${group}: ${label}${name ? `, ${name}` : ""}`;
}

function isLastGroup({ sections, selected }: Page): boolean {
  const groups = groupsOf(sections.sections);
  const { group } = sections.sections.find(({ start }: Section) => start === selected) ?? {};
  return groups.indexOf(group) === groups.length - 1;
}

/** The section strip, the selected section's edits, and its group's round. */
function Sections({ manual }: { manual: ReturnType<typeof useManual> }) {
  const { page, works } = manual;
  const sections: Section[] = page.sections.sections;
  const index = sections.findIndex(({ start }) => start === page.selected);
  const section = sections[index];
  if (!section) {
    return null;
  }
  const bars = editBars(sections, index);
  const bounds = (range: number[] | null) =>
    range && range[0]! <= range[1]! ? { min: range[0], max: range[1], disabled: false } : { disabled: true };
  const [split, move] = [bounds(bars.split), bounds(bars.move)];
  return (
    <>
      <ol id="section-strip" className="strip">
        {sections.map((each) => (
          <li key={each.start}>
            <WorkButton
              type="button"
              className="retro-btn btn"
              working={works(`pick-${each.start}`)}
              aria-pressed={each.start === page.selected}
              data-start={each.start}
              onClick={() =>
                manual.moveOn(`pick-${each.start}`, false, () =>
                  manual.pick(each.start, `#section-strip [data-start="${each.start}"]`),
                )
              }
            >
              {stripLabel(each)}
            </WorkButton>
          </li>
        ))}
      </ol>
      <details className="edits">
        <summary>
          Change <span id="editing">{`${section.group}: ${section.label}`}</span>: split, merge, move, rename or take
          again
        </summary>
        {/* Its fields start again from the section each time the sections are drawn. */}
        <div key={page.sectionsDrawn} className="edit-grid">
          <form id="split-form" className="edit" onSubmit={(event) => manual.edit("split", event)}>
            <label htmlFor="split-at">Split it at bar</label>
            <input id="split-at" name="at" type="number" className="bar" required {...split} />
            <WorkButton working={works("split")} className="retro-btn btn" disabled={split.disabled}>
              Split
            </WorkButton>
          </form>
          <form id="merge-form" className="edit" onSubmit={(event) => manual.edit("merge", event)}>
            <span className="edit-label">Merge it into the section before</span>
            <WorkButton working={works("merge")} id="merge" className="retro-btn btn" disabled={index === 0}>
              Merge
            </WorkButton>
          </form>
          <form id="move-form" className="edit" onSubmit={(event) => manual.edit("move", event)}>
            <label htmlFor="move-to">Move its start to bar</label>
            <input id="move-to" name="to" type="number" className="bar" required {...move} />
            <WorkButton working={works("move")} id="move" className="retro-btn btn" disabled={move.disabled}>
              Move
            </WorkButton>
          </form>
          <form id="rename-form" className="edit" onSubmit={(event) => manual.edit("rename", event)}>
            <label htmlFor="rename-name">Name</label>
            <input id="rename-name" name="name" className="name" defaultValue={section.name} />
            <label htmlFor="rename-group">Repeat group</label>
            <input id="rename-group" name="group" className="bar" required defaultValue={section.group} />
            <WorkButton working={works("rename")} className="retro-btn btn">
              Rename
            </WorkButton>
          </form>
          <p className="edit">
            <span className="edit-label">Take of this section</span>
            <output id="take" className="readout">
              {section.take}
            </output>
            <WorkButton
              type="button"
              id="another-take"
              working={works("another-take")}
              className="retro-btn btn"
              onClick={manual.anotherTake}
            >
              Another take
            </WorkButton>
          </p>
          <p className="edit">
            <span className="edit-label">Seed of the song</span>
            <output id="seed" className="readout">
              {page.seed}
            </output>
            <WorkButton
              type="button"
              id="song-take"
              working={works("song-take")}
              className="retro-btn btn"
              onClick={manual.songTake}
            >
              New take of the song
            </WorkButton>
          </p>
        </div>
      </details>
      <div className="flex items-center gap-2.5 mt-6 mb-2">
        <h3 id="group-title" tabIndex={-1} className="font-display text-xl sm:text-2xl font-bold text-ink tracking-tight">
          {groupTitle(page.sections, section.group)}
        </h3>
        <Sparkle />
      </div>
      <div id="group-round" className="round">
        <RoundOf drawn={page.drawn.group} page={page} onChange={manual.update} />
        {!page.drawn.group && <p>Nothing to ask here: no drums play.</p>}
      </div>
    </>
  );
}

/** Each round's answers as applied, in words, with a way back to change them, and each group with
 * questions not asked yet. */
function Answers(props: { page: Page; works: (button: string) => boolean; onChange: (key: string) => void }) {
  const { page, works, onChange } = props;
  const { sections, presets, defaults, rounds } = page;
  const asks = (group: string) => groupTabs(sections, group, presets, defaults).length > 0;
  return ["song", ...groupsOf(sections.sections).filter(asks)].map((key) => {
    const lines = rounds[key]?.lines;
    const whose = key === "song" ? "the drummer's" : `${key}'s`;
    const name = key === "song" ? "The drummer" : groupTitle(sections, key);
    return (
      <li key={key}>
        <p>{lines ? name : `${name}: not asked yet.`}</p>
        {lines && (
          <ul>
            <Lines lines={lines} />
          </ul>
        )}
        <WorkButton
          type="button"
          className="retro-btn btn"
          data-round={key}
          working={works(`answers-${key}`)}
          onClick={() => onChange(key)}
        >
          {lines ? `Change ${whose} answers` : `Answer ${whose} questions`}
        </WorkButton>
      </li>
    );
  });
}

/** Each round applied, in the sections' order, what it set a line each. */
function Applied({ page }: { page: Page }) {
  const applied = inSongOrder(page.rounds, groupsOf(page.table)) as { title: string; said: string[] }[];
  if (!applied.length) {
    return <li>Nothing is applied yet: a round applies when you move on from it.</li>;
  }
  return applied.map(({ title, said }) => (
    <li key={title}>
      <h3>{title}</h3>
      <ul>
        <Lines lines={said.length ? said : ["Nothing new: the song's controls stay."]} />
      </ul>
    </li>
  ));
}

/** Names as words: "a", "a and b", or "a, b and c". */
function listed(names: string[]): string {
  return names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names.join("");
}

function Lines({ lines }: { lines: string[] }) {
  return lines.map((line, at) => <li key={at}>{line}</li>);
}

/** What a render's `summary` says to listen for. */
function listenFor({ conversion, creative }: Page["summary"]): string[] {
  return orEvery([...conversionLines(conversion), ...creativeLines(creative)]);
}

/** `lines` to listen for, or when there are none, that every note plays as written. */
function orEvery(lines: string[]): string[] {
  return lines.length ? lines : ["Every note plays as it was written, in the kit chosen to play it."];
}
