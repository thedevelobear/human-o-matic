# 0157. The agent's tools run in the browser's engine, defined as the MCP server defines them

- **Status:** Proposed
- **Date:** 2026-12-15

- A tool call of M9's agent ([ADR 0144](0144-the-site-gains-an-agentic-mode-with-an-llm-agent-amending-no-built-in-llm-for-m9-only.md)) runs on the page's own Pyodide worker, as the manual mode's calls do ([ADR 0100](0100-the-site-runs-the-engine-in-the-browser-under-pyodide-from-static-files.md)), after the user's approval where it changes something. Its reply, compact JSON, goes back to the chat's route and on to the model.
- The definitions the agent sees, each tool's name, description and argument schema, are written at build time from the MCP server's own, `build_server()`'s.
- No server of the site runs the engine or an MCP server.

**Why:** The MIDI stays on the user's machine, as [ADR 0098](0098-the-site-is-open-to-anyone-with-its-link-held-by-limits-and-keeps-no-user-s-midi.md) promises, no server has uploads to hold and delete, and the page runs every call itself, so nothing can run before the approval. One source of definitions keeps the chat's tools and the MCP server's the same.

**Consequences:** The agentic mode loads the engine too, about 11.7 MB. The tools' replies leave the machine, to the route and the provider. There is no MCP protocol between the agent and the tools, so the site doesn't describe them as MCP tools. A model that needs a loop on the server, or a phone too slow for the engine, would reopen this.
