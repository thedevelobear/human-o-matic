# Agent instructions

human-o-matic is an MCP server that re-performs a drum MIDI file section by section, steered by the user's answers to questions the connected agent asks. Use `human-o-matic` for the repo, distribution, CLI and skill, and `human_o_matic` for the Python package. The work is planned milestone by milestone in the [plan](docs/plans/2026-11-08-human-o-matic.md).

## Before you start
1. Read [`docs/README.md`](docs/README.md), then the active plan, and the milestone you are on.
2. Check [`docs/decisions/`](docs/decisions/) for anything your change touches. Don't silently re-decide something recorded there. If a decision needs to change, propose a new ADR.

## Starting a branch
Every change is a branch made from `main`, merged into it through a PR ([ADR 0003](docs/decisions/0003-branches-off-main-merged-without-squashing.md)).
1. Run `git fetch`. If your work already has a branch, continue on it. Otherwise create one from `main` without tracking it, named after the change's main commit type and its topic:
   ```sh
   git switch --no-track -c feat/topic origin/main
   ```
   Without `--no-track`, git makes `main` the branch's upstream. A plain push, including VS Code's Push button, then lands the commits on `main` with no PR. The owner pushes a branch, outside Claude Code, with `git push -u origin feat/topic`. Agents can't push: Claude Code's settings block it ([ADR 0006](docs/decisions/0006-settings-block-pushes-and-publishing.md)).
2. Bring the docs up to date with what has merged, in the first commit of the new branch. Set any ADR left as "Proposed" by a merged PR to "Accepted" (unless the owner changed it), and mark a milestone the plan lists as "In review" as "Merged".
3. When the work is done, stop and report to the owner. Open a PR only when the owner asks, once the branch is pushed.

## Work milestone by milestone
The plan's milestones, M0 to M9, are done in order, each in one or more PRs, except M7 and M8, which are built before M5 ([ADR 0117](docs/decisions/0117-m7-is-built-before-m5.md), [ADR 0129](docs/decisions/0129-kit-remap-is-milestone-m8-built-before-m5-in-three-prs-with-its-gate-after-the-agreed-maps.md)). M9 follows M5 in order ([ADR 0143](docs/decisions/0143-the-agentic-chat-is-milestone-m9-built-after-m5.md)).
1. Find the first milestone in the plan's progress table that isn't merged, and start or continue its branch as above.
2. Before writing code, ask the owner what the plan leaves open for this milestone. Record each answer as an ADR.
3. **Stop at each gate.** Check the milestone's exit criteria and report them. The next milestone starts only when the owner says so. No agent can hear the output, so every listening decision, such as the M4 blind test and M5's listening on their own kit, belongs to the owner.
4. Some inputs only the owner can supply: the hand-labelled drum tracks for M2, the listening tests, the call on M6's priority, for M7 the logo, the host and its account, and the site's end-to-end checks, and for M9 the browser check of the manual page once it is ported to React, the design, the hosting, gateway and rate-limit accounts and their keys, the daily cap under the gateway's free credit, the eval suite's runs on their machine, and the agentic mode's end-to-end check. Ask for them, and don't work around them.
5. When the milestone's PR is done, set its status to "In review".

## While you work
- Record decisions and plan changes in `docs/`, in the same PR as the code: a new ADR for each decision, and an update to the plan's progress table and to any section the work changes. Nothing that matters should live only in chat or in PR comments.
- ADRs and docs state what was decided and why, briefly. They don't say who decided or asked, retell how a decision was reached, or name the PR something happened in. Only the plan's progress table links PRs.
- In Claude Code, sessions start with the `orchestrator` agent (`.claude/settings.json`). It sends the work to the `developer` agent and has the `qa` agent run every check and review the result at the end ([ADR 0005](docs/decisions/0005-orchestrated-agents.md)). Under Herdr's herdr-core, it starts them as sessions of their own, each in a pane, with `hc` ([ADR 0142](docs/decisions/0142-under-herdr-core-the-orchestrator-starts-developer-and-qa-as-their-own-sessions-in-panes.md)). The agents are in `.claude/agents/`. Keep them true when the process changes.
- If something is unclear, or the plan contradicts itself, ask the owner before deciding.
- PRs are merged without squashing. Commits are small, focused steps, and only the branch's tip has to pass the checks ([ADR 0003](docs/decisions/0003-branches-off-main-merged-without-squashing.md)).
- Dependencies use exact versions, and `uv add` writes them that way ([ADR 0004](docs/decisions/0004-exact-dependency-versions.md)).

## Rules from the plan
- No DAW bridge or built-in LLM in this version, but M9's agentic mode on the site, an LLM agent that calls the same engine's tools with the user's approval before each change ([ADR 0144](docs/decisions/0144-the-site-gains-an-agentic-mode-with-an-llm-agent-amending-no-built-in-llm-for-m9-only.md)). The one web UI is M7's site, a thin page over the same engine that asks the questions itself ([ADR 0097](docs/decisions/0097-a-website-is-milestone-m7-a-thin-page-over-the-same-engine-that-asks-the-questions-itself.md)), with M9's screen to choose the manual or the agentic workflow. M9's Next.js app is in `site/` ([ADR 0162](docs/decisions/0162-the-app-lives-in-site-with-pnpm-at-exact-versions-and-tailwind-from-npm.md)), its pages in the App Router, each rendered for its request, so that its CSP, from `site/proxy.ts`, has a nonce and no `'unsafe-inline'` ([ADR 0163](docs/decisions/0163-the-app-s-pages-are-next-js-s-app-router-with-a-csp-nonce-for-each-request.md)). The site takes no feedback ([ADR 0161](docs/decisions/0161-the-site-has-no-feedback-form.md)).
- Never pass note arrays through MCP tools: pass IDs and file paths, and return compact JSON.
- Don't train a model: M5 calibrates the engine again instead ([ADR 0146](docs/decisions/0146-m5-calibrates-the-engine-again-with-the-groove-midi-dataset-and-trains-no-model.md)).
- Never commit anything in `private/`, copy anything out of it into the repo, or redistribute it ([ADR 0007](docs/decisions/0007-local-only-files-live-in-private.md)).
- Maps are built in: this version loads no user-supplied map file ([ADR 0010](docs/decisions/0010-built-in-maps-only.md)).
- No library is special in the code. Libraries differ only in their map data ([ADR 0008](docs/decisions/0008-library-neutral-drum-maps.md)).
- Timing never exceeds performed magnitudes by default.
- Notes are added only by a section's creative mode, off by default, on drums and pitches the section plays, and the skill turns it on only when the user asks ([ADR 0091](docs/decisions/0091-creative-mode-is-a-section-s-control-off-by-default-that-lets-it-add-notes.md), [ADR 0094](docs/decisions/0094-an-added-note-changes-no-other-section.md), [ADR 0096](docs/decisions/0096-the-skill-turns-creative-mode-on-only-when-the-user-asks-for-added-notes.md)).
- No piano or guitar logic yet.

## Code
- Python 3.12, a `src/` layout, and pyright in strict mode on `src/` ([ADR 0001](docs/decisions/0001-python-312-with-uv-ruff-pyright-and-pytest.md)).
- Rendering is deterministic. Draw randomness only from a `numpy.random.Generator` built from a `SeedSequence`, one stream per section, and never from `random` or numpy's global state. The same session and seed must give the same file.
- Tests are `pytest`, with `hypothesis` for the plan's property tests. A test builds the MIDI it needs in code, in `tmp_path`. A test that needs the local-only files in `private/` is marked `@pytest.mark.private` and skips when they are missing.

## Commands
`uv` is installed in `~/.local/bin`, and the Python version comes from `.python-version`.

| Command | What it does |
|---|---|
| `uv sync` | Install dependencies into `.venv`. |
| `uv run ruff check` | Lint, including import order. |
| `uv run ruff format` | Write formatting. Add `--check` to only check. |
| `uv run pyright` | Type-check `src/` strictly and `tests/` in standard mode. |
| `uv run pytest` | All tests. The private ones skip when `private/` is missing. |
| `uv run pytest -m "not private"` | The tests CI runs. |
| `uv run python tools/build_site.py build` | The site in `dist/site/`, gitignored: Pyodide and the wheels of `tools/build_site.toml`, downloaded into `build/site-downloads/` and each checked by its SHA-256, the app's source and data, the page, and Netlify's `_headers` ([ADR 0100](docs/decisions/0100-the-site-runs-the-engine-in-the-browser-under-pyodide-from-static-files.md)). It fails on a file of 10 MB or more ([ADR 0119](docs/decisions/0119-the-build-writes-netlify-s-headers-with-hsts-for-a-year-and-fails-on-a-file-of-10-mb-or-more.md)). It then copies the site, without `_headers`, into the Next.js app's `site/public/manual/`, gitignored, for `next build` ([ADR 0164](docs/decisions/0164-the-build-copies-the-manual-page-and-the-engine-into-the-app-whose-next-config-sends-the-headers.md)). `serve` serves `dist/site/` on this machine with the site's headers, for the browser check of the page, `index.html` at `/`, and of `check.html`. |
| `pnpm install --frozen-lockfile`, in `site/` | The Next.js app's packages, at the lockfile's exact versions, with the pnpm `site/package.json` names. Run `pnpm run typecheck` for its types. |
| `pnpm run build`, in `site/` | The app in `site/.next/`, after `build_site.py build`. `pnpm start` then serves it at `http://localhost:3000` with the site's headers: the mode chooser at `/`, the manual page at `/manual/` and the agentic mode's at `/chat/` ([ADR 0158](docs/decisions/0158-the-site-opens-on-a-mode-chooser-that-loads-no-engine-with-each-mode-at-a-path-of-its-own.md)). `pnpm dev` serves it as it is edited, with a looser CSP. Next.js's telemetry is off in each script. |
| `uv run python tools/build_site.py css` | The page's committed `tailwind.css`, built by Tailwind's standalone CLI from `src/human_o_matic/web/tailwind/`, its input stylesheet and configuration, over the classes of `index.html` and `js/`. The CLI, for macOS on Apple silicon, is downloaded into `build/site-downloads/` and checked by its SHA-256 in `tools/build_site.toml`, with no Node package ([ADR 0126](docs/decisions/0126-the-page-s-tailwind-css-is-built-by-tailwind-s-standalone-cli-pinned-like-pyodide-into-a-committed-file.md)). Run it after changing a class of the page or either file. |
| `node --test tests/web/` | The Node tests, CI's last step, after both builds: the engine under Pyodide gives the fixed hash of `tests/web/flow.json`, and the built app sends the headers of `_headers`, with a nonce of the request's own on each page's scripts, and loads no engine on the chooser. Node is the version in `.nvmrc`, through nvm, and the tests themselves use no npm package ([ADR 0112](docs/decisions/0112-node-with-no-npm-package-runs-the-pyodide-test-and-the-page-s-pure-module-tests.md)). |
| `HYPOTHESIS_PROFILE=ci uv run pytest` | The property tests with CI's example count. |
| `uv run python tools/infer_map.py` | Pitch statistics for each folder of performed MIDI in `private/midi/`, read through its kit ([ADR 0057](docs/decisions/0057-each-folder-s-kit-is-in-a-gitignored-file-under-private-data.md)). `--map LIBRARY[/KIT]` reads through another. |
| `uv run python tools/calibrate.py measure` | Each groove's statistics in the assigned folders, its timing spread, and the bands some cuts would make ([ADR 0059](docs/decisions/0059-calibration-measures-files-in-windows-of-at-most-16-bars.md)). `--excluded` adds the left-out folders' timing, apart. |
| `uv run python tools/calibrate.py fit` | Fit the three styles and write `data/styles/`, printing every value beside the placeholder's and what runs against Appendix A ([ADR 0068](docs/decisions/0068-what-calibration-fits-and-what-stays-modelled.md)). `--check` compares and writes nothing. |
| `uv run human-o-matic-mcp` | The MCP server over stdio, as Claude Code starts it once registered with `claude mcp add human-o-matic -- uv run --directory ~/Projects/human-o-matic human-o-matic-mcp`. Sessions go to `sessions/` in `$XDG_STATE_HOME/human-o-matic/` or `~/.local/state/human-o-matic/`, or in `HUMAN_O_MATIC_STATE_DIR` when set ([ADR 0079](docs/decisions/0079-sessions-are-json-files-in-the-user-s-state-directory.md), [ADR 0085](docs/decisions/0085-the-server-is-the-mcp-sdk-s-mcpserver-over-stdio-run-as-human-o-matic-mcp.md)). |
| `ln -s ~/Projects/human-o-matic/skills/human-o-matic ~/.claude/skills/human-o-matic` | Install the skill for Claude Code, once, as a link to the repository's copy, never a copy of it ([ADR 0088](docs/decisions/0088-the-skill-is-installed-by-a-link-from-claude-skills-to-the-repository.md)). |
| `uv run python tools/check_answers.py phrases` | The answer check's phrases alone, one per line. `brief` prints what an agent given only the skill is asked, then the phrases, and `compare RESULTS` checks a JSON file of that agent's controls for each phrase against the vocabulary's ranges ([ADR 0087](docs/decisions/0087-the-skill-s-answers-are-checked-by-a-table-with-ranges-a-test-of-it-and-an-agent-given-only-the-skill.md)). |
| `uv run python tools/make_ab.py make SESSION --kit LIBRARY[/KIT] --seed N --out FOLDER` | M4's blind test: each section of a saved session's song, by its ID or its file, in the five variants through one built-in kit, shuffled under neutral names, with `ratings.csv` in the folder and the hidden key, `FOLDER.key.json`, beside it. `--questions` keeps the session's count of questions in the key, and `--overwrite` replaces what it wrote before ([ADR 0101](docs/decisions/0101-the-blind-test-renders-the-owner-s-saved-session-of-one-song-through-one-built-in-kit.md) to [ADR 0105](docs/decisions/0105-trials-and-their-variants-are-shuffled-under-neutral-names-with-the-key-beside-the-folder.md)). `score KEY SHEET...` counts the filled sheets, each variant's mean and the gate's pairs ([ADR 0106](docs/decisions/0106-make-ab-score-counts-each-variant-s-mean-and-the-gate-s-three-pairs.md)). |
