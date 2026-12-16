"""Hook PostToolUse : après un `git commit`, rappelle de tenir le patch note et les tickets. Ne bloque jamais."""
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
    text.append("Le dernier commit touche src/ ou shaders/ sans CHANGELOG.md. Si le joueur voit une différence avec le jeu "
                "d'origine, mets le patch note à jour maintenant (règles dans AGENTS.md).")
text.append("Tickets : ferme ceux que ce commit termine, et ouvre une issue pour chaque chose remarquée et laissée pour plus "
            "tard (bug vu en passant, niveau non testé, valeur à régler). Rien à ajouter : continue.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": " ".join(text)}}))
