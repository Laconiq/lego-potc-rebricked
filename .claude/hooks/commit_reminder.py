"""PostToolUse hook: after a `git commit`, reminds to keep the patch note and the tickets up to date. Never blocks."""
import json
import re
import subprocess
import sys

data = json.load(sys.stdin)
if not re.search(r"\bgit\b[^\n|;&]*\bcommit\b", str((data.get("tool_input") or {}).get("command", ""))):
    sys.exit(0)

out = subprocess.run(["git", "show", "--name-only", "--format=", "HEAD"], cwd=data.get("cwd") or None,
                     capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
files = out.split("\n")
text = []
if any(f.startswith(("src/", "shaders/")) for f in files) and "CHANGELOG.md" not in files:
    text.append("The last commit touches src/ or shaders/ without CHANGELOG.md. If the player sees a difference from the "
                "original game, update the patch note now (rules in AGENTS.md).")
text.append("Tickets: close those this commit finishes, and open an issue for each thing noticed and left for later "
            "(bug seen in passing, untested level, value to tune). Nothing to add: carry on.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": " ".join(text)}}))
