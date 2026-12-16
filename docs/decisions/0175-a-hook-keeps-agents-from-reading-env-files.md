# 0175. A hook keeps Claude Code's agents from reading `.env` and `.env.local`

- **Status:** Proposed
- **Date:** 2026-12-16

- `.claude/settings.json` registers a `PreToolUse` hook, `.claude/hooks/deny_env_reads.py`, for Read, Edit, Grep and Bash, whose hooks Claude Code also runs on Monitor's commands. It blocks a call whose path, glob or command names a file called exactly `.env` or `.env.local`, in any folder and any letter case, and tells the agent why. It applies to the orchestrator, to subagents and to sessions in panes.
- Other names go through, such as `.env.example`, `.envrc`, `next-env.d.ts` and `process.env`, and so do `pnpm dev`, `pnpm start` and `pnpm run build`, where Next.js loads the file itself.
- The settings also deny `Read(**/.env)` and `Read(**/.env.local)`, which Claude Code applies, as far as it can, to a Grep over a folder and to `@` mentions, where the hook sees no file name.

**Why:** These files hold keys, and what an agent reads goes into its context and its transcript, and can end up in a commit of a public repo. An instruction can be missed, while a hook runs on each call whatever the agent intends. Deny rules alone match only the commands Claude Code recognizes, as [ADR 0006](0006-settings-block-pushes-and-publishing.md) notes, and the hook reads the whole command.

**Consequences:**
- It guards against a careless read, not a determined one. A command that reaches the file without its name still reads it: a glob such as `.e*`, a recursive `grep`, a copy of the folder, a script, or a tool of an MCP server. So does an agent outside Claude Code.
- A command that only mentions a name is blocked too, such as a commit message, a search of the docs, or `cp .env.example .env.local`. A message that needs the name goes in a file, passed with `git commit -F`.
- The registered command runs the script only if the file exists. `python3` exits with 2 when its script is missing, so a session that loaded these settings would otherwise have every call blocked on a checkout without the file, even the `git switch` back.
- When the script is missing or fails, or `python3` isn't on the `PATH`, the call goes through, and only the deny rules hold.
