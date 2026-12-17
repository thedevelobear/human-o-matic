"""What the build writes for the chat's agent (ADRs 0157 and 0169): its tools are the MCP server's,
by name, description and schema, but for the arguments the page puts in itself, and its
instructions are the chat's preamble, the named sections of the skill and the whole vocabulary."""

import json
import re
from pathlib import Path

import anyio
import pytest

from build_site import (
    AGENT_TOOLS,
    PAGE_ARGUMENTS,
    PREAMBLE,
    SKILL,
    SKILL_SECTIONS,
    VOCABULARY,
    agent,
    agent_instructions,
)
from human_o_matic.mcp_server import build_server
from human_o_matic.session import SessionStore


def test_the_agent_s_tools_are_the_mcp_server_s_but_for_what_the_page_puts_in(
    tmp_path: Path,
) -> None:
    server = build_server(SessionStore(tmp_path))
    served = {tool.name: tool for tool in anyio.run(server.list_tools)}
    tools = {tool["name"]: tool for tool in agent()["tools"]}

    # `export` is never the agent's, and the page's own find_kits stands for list_maps.
    assert set(tools) == set(AGENT_TOOLS) == set(served) - {"export", "list_maps"}
    for name, tool in tools.items():
        schema = served[name].input_schema
        properties = schema["properties"]
        assert tool["description"] == served[name].description
        assert tool["schema"] == {
            **schema,
            "properties": {key: properties[key] for key in properties if key not in PAGE_ARGUMENTS},
            "required": [key for key in schema.get("required", []) if key not in PAGE_ARGUMENTS],
        }


def test_the_agent_names_no_session_path_or_file_to_write() -> None:
    properties = {name for tool in agent()["tools"] for name in tool["schema"]["properties"]}

    assert properties & set(PAGE_ARGUMENTS) == set()
    assert {"from_map", "to_map", "controls", "section_ids"} <= properties


def test_the_instructions_hold_the_preamble_the_skill_s_sections_and_the_whole_vocabulary() -> None:
    instructions = agent()["instructions"]
    skill = SKILL.read_text(encoding="utf-8")
    workflow = instructions.split("## Workflow\n")[1].split("\n## ")[0]

    assert instructions.startswith(PREAMBLE.read_text(encoding="utf-8").strip())
    assert instructions.endswith(VOCABULARY.read_text(encoding="utf-8"))
    headings = re.findall(r"^## (.+)$", instructions, re.MULTILINE)
    assert [found for found in headings if found in SKILL_SECTIONS] == list(SKILL_SECTIONS)
    assert re.findall(r"^### (\d)\. ", workflow, re.MULTILINE) == list("01234567")
    # All of the skill but its tools' table, which is last: nothing above the first section, such
    # as the server's registration.
    taken = skill[skill.index("## Always") : skill.index("## Tools")].strip()
    assert taken in instructions
    assert "claude mcp add" not in instructions


@pytest.mark.parametrize("title", SKILL_SECTIONS)
def test_a_section_of_the_skill_renamed_or_removed_fails_the_build(title: str) -> None:
    skill = SKILL.read_text(encoding="utf-8").replace(f"## {title}\n", f"## {title}, renamed\n")

    with pytest.raises(ValueError, match=f"no section {title}, which the chat takes"):
        agent_instructions("The preamble.", skill, "The vocabulary.")


def test_the_preamble_names_only_tools_the_agent_has() -> None:
    # The page's own tools are in site/lib/pageTools.ts.
    text = (PREAMBLE.parents[3] / "lib" / "pageTools.ts").read_text(encoding="utf-8")
    own = set(re.findall(r"^  (\w+): tool\(", text, re.MULTILINE))
    named = set(re.findall(r"`(\w+_\w+)`", PREAMBLE.read_text(encoding="utf-8")))

    assert own == {"find_kits", "kit_articulations", "offer_download"}
    assert named <= own | set(AGENT_TOOLS) | {"list_maps"}


def test_a_fact_left_out_is_asked_again_and_only_a_question_of_feel_is_your_call() -> None:
    text = PREAMBLE.read_text(encoding="utf-8")
    [rounds] = [line for line in text.splitlines() if line.startswith("- **Ask a round at once")]

    assert "so is leaving out a question about feel" in rounds
    assert (
        "What you can't decide, remap or re-perform, the kits, the tempo or the drum track, is "
        "never your call: ask it again"
    ) in rounds


def test_the_agent_s_file_is_json_as_the_route_imports_it() -> None:
    assert json.loads(json.dumps(agent())) == agent()
