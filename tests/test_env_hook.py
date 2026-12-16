"""The hook that keeps agents from reading .env files, as the settings register it (ADR 0175)."""

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SETTINGS = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))


def run_hook(
    tool: str, tool_input: dict[str, str], project: Path = ROOT
) -> subprocess.CompletedProcess[str]:
    """What the registered command does with a call of `tool`, which its matcher must name."""
    [entry] = SETTINGS["hooks"]["PreToolUse"]
    assert tool in entry["matcher"].split("|")
    return subprocess.run(
        entry["hooks"][0]["command"],
        shell=True,
        input=json.dumps({"tool_name": tool, "tool_input": tool_input}),
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Read", {"file_path": "/repo/.env"}),
        ("Read", {"file_path": "/repo/site/.env.local"}),
        ("Edit", {"file_path": "/repo/site/.env.local", "old_string": "a", "new_string": "b"}),
        ("Grep", {"pattern": "KEY", "path": "site/.env.local"}),
        ("Grep", {"pattern": "KEY", "glob": "**/.env*"}),
        ("Bash", {"command": "cat .env"}),
        ("Bash", {"command": "cat site/.env.local; ls"}),
        ("Bash", {"command": "cat 'site/.env.local'"}),
        ("Bash", {"command": 'grep KEY "$PWD/site/.env"'}),
        ("Bash", {"command": "cd site && source .env.local && env"}),
        ("Bash", {"command": "sort <.env"}),
        ("Bash", {"command": 'echo "$(cat .env)"'}),
        ("Bash", {"command": "cat site/.env.*"}),
        ("Bash", {"command": "cat site/.ENV.LOCAL"}),
        ("Bash", {"command": "python3 - <<'END'\nprint(open('site/.env').read())\nEND"}),
        ("Bash", {"command": "cp .env.example .env.local"}),
        ("Bash", {"command": "grep -f.env.local notes.txt"}),
        ("Bash", {"command": "grep -rf.env site"}),
    ],
)
def test_a_call_that_names_an_env_file_is_blocked(tool: str, tool_input: dict[str, str]) -> None:
    done = run_hook(tool, tool_input)

    assert done.returncode == 2
    assert "ADR 0175" in done.stderr


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Read", {"file_path": "/repo/site/.env.example"}),
        ("Read", {"file_path": "/repo/site/next-env.d.ts"}),
        ("Edit", {"file_path": "/repo/docs/a.md", "old_string": "a", "new_string": ".env.local"}),
        ("Grep", {"pattern": r"process\.env", "path": "site", "glob": "*.ts"}),
        ("Bash", {"command": "cat .env.example site/.env.local.example .envrc"}),
        ("Bash", {"command": "cat site/next-env.d.ts"}),
        ("Bash", {"command": r"grep -rn 'process\.env' site/app"}),
        ("Bash", {"command": "grep -rn 'process.env.KEY' site/app"}),
        ("Bash", {"command": "grep -rn import.meta.env site/lib"}),
        ("Bash", {"command": "ls .venv/bin"}),
        ("Bash", {"command": "cd site && pnpm run build && pnpm start"}),
        ("Bash", {"command": "pnpm dev"}),
        ("Bash", {"command": "grep -f.env.example notes.txt"}),
    ],
)
def test_other_calls_go_through(tool: str, tool_input: dict[str, str]) -> None:
    done = run_hook(tool, tool_input)

    assert (done.returncode, done.stderr) == (0, "")


def test_a_checkout_without_the_script_blocks_nothing(tmp_path: Path) -> None:
    # python3 exits with 2, which blocks the call, when its script is missing.
    done = run_hook("Bash", {"command": "git switch main"}, project=tmp_path)

    assert (done.returncode, done.stderr) == (0, "")
