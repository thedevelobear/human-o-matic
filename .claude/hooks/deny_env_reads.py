"""Claude Code's PreToolUse hook that denies reading a .env or .env.local file (ADR 0175).

Exit code 2 blocks the call, and the agent is shown stderr. It runs on the system's python3, so it
uses only the standard library and no recent syntax.
"""

import json
import re
import sys

FIELDS = ("file_path", "path", "glob", "command")
"""What names a file in Read, Edit, Grep and Bash. Text a call only carries isn't looked at."""

# Only the whole name of a file: not .env.example, .envrc, next-env.d.ts, process.env or, in a
# grep's pattern, process\.env. But .env* and .env.* match the files, so they count, and so does a
# name right after a short option, as in grep -f.env.
ENV_FILE = re.compile(
    r"(?:(?<![\w.-])(?<!\w\\)|(?<![\w-])-\w+)\.env(\.local)?(?![\w/-]|\.\w)", re.IGNORECASE
)

REASON = """\
Blocked: agents don't read .env or .env.local files, which hold keys (ADR 0175). Don't try another \
way. If you need something from the file, stop and ask for it, never for a key's value. The app's \
own commands, such as pnpm dev, load the file themselves. A command that only mentions the name is \
blocked too: write a commit message or a report to a file with Write, and pass that file."""

tool_input = json.load(sys.stdin)["tool_input"]
if any(ENV_FILE.search(str(tool_input.get(field, ""))) for field in FIELDS):
    print(REASON, file=sys.stderr)
    sys.exit(2)
