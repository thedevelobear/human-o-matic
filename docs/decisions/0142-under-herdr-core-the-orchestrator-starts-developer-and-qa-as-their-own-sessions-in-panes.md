# 0142. Under herdr-core, the orchestrator starts developer and qa as their own sessions in panes

- **Status:** Proposed
- **Date:** 2026-12-13

- When the orchestrator's session runs under herdr-core, Herdr's terminal server, so `$HC_TERMINAL_ID` is set, it starts the developer and qa agents as Claude Code sessions of their own instead of with the Agent tool: `hc run --bg --name hom-developer --cwd <repo> -- claude --agent developer "<brief>"`, or `hom-qa` and `--agent qa`. It gives each a pane with `herdr-app do terminal.keep --terminal <t> --place right`. Without `$HC_TERMINAL_ID`, it uses the Agent tool, as [ADR 0005](0005-orchestrated-agents.md) has it.
- The brief ends with the orchestrator's terminal address. The agent sends its report, or the question that stops it, there with `hc send`. The orchestrator ends its turn until the report, or hc's note that the agent is blocked or has exited, arrives, and doesn't wait on it in a loop. Follow-ups go to the same session with `hc send`.
- The agents keep ADR 0005's roles: they ask the owner nothing, in their pane or otherwise, and start no agents, with `hc` or otherwise. One writing agent works on the checkout at a time.
- They start with no `--permission-mode` flag. A permission prompt that blocks one is the owner's to answer in its pane, and the orchestrator never answers it with `hc keys` or `hc send --force`.
- The orchestrator closes only the agents it started, with `hc kill` and then `hc rm`, once the owner accepts the work.

**Why:** Subagents show as rows in the orchestrator's session, which makes it hard to follow what each one is doing. A pane per agent shows its work as it happens, and the owner can step in to answer its prompts. The agents' files in `.claude/agents/` serve both ways of starting them, so the repo needs nothing more.

**Consequences:** The panes need the Herdr app. Without its window the agents still run, and `hc attach` shows one. Each session reads `.claude/settings.json`, so [ADR 0006](0006-settings-block-pushes-and-publishing.md)'s deny rules still apply to the agents. Unlike a subagent, a session has the tools to ask the owner and to start agents with `hc`, so only the agents' files keep them from it. A child terminal ends with the orchestrator's session, and its context with it.
