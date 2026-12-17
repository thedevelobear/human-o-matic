# 0170. The agent finds a kit with find_kits, a page tool over list_maps that gives the closest five

- **Status:** Proposed
- **Date:** 2026-12-15

- The agent gets `find_kits(query)` in place of `list_maps`. The page runs it: it reads `list_maps` from its engine and returns at most five kits, the closest first, each with the `map` the other tools take and its name.
- Closeness is the share of letter pairs the query has in common with the library's name, the kit's, the library's ID or the name's initials, so "EZ drummer 3" and "SD3" find their libraries. Case, spaces and punctuation don't count. A kit under a third alike isn't returned, and an empty list says that none is like it.
- It reads the map data alone, and no library is special in it ([ADR 0008](0008-library-neutral-drum-maps.md)).

**Why:** `list_maps` is 25 KB for 161 kits, which every later request of the conversation would carry again.

**Consequences:** The agent can't list every library. A name unlike its library's in letters, such as a nickname, finds nothing, and the agent asks again.
