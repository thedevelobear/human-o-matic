// The agent's tools that are the page's own, beside those the MCP server defines (ADR 0157): what
// the model is told of each. The page runs them (agentTools.ts), so none has an `execute`. The route
// alone imports this.

import { tool } from "ai";
import { z } from "zod";

export const PAGE_TOOLS = {
  find_kits: tool({
    description:
      "The built-in drum kits closest to a name, at most five, each with the `map` that open_session and remap " +
      "take. An empty list means no built-in kit is like it.",
    inputSchema: z.object({
      query: z.string().describe("The drum library or kit in the user's words, such as Superior Drummer 3."),
    }),
  }),
  kit_articulations: tool({
    description: "A built-in kit's articulations by name, to answer an unmapped_notes or a conversion request.",
    inputSchema: z.object({ map: z.string().describe("The kit: library/kit, or library.") }),
  }),
  offer_download: tool({
    description:
      "Show the user a button that downloads the new MIDI file, and get what to listen for in it: humanized, the " +
      "song re-performed as it now stands, or remapped, the last remap. While a request is open it offers nothing " +
      "and returns the requests.",
    inputSchema: z.object({ kind: z.enum(["humanized", "remapped"]) }),
  }),
};
