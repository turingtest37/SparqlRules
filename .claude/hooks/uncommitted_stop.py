#!/usr/bin/env python3
"""Stop hook: rule R-5 of specs/rules/dev-rules.md (a session never ends with uncommitted work).

When the agent is about to end its turn and this repository has uncommitted or untracked files, block the
stop once with the list. If this stop already follows a block (stop_hook_active), let it through, so the
agent can end its turn after explaining why the files are left (for example, the developer asked for it).
"""
import json
import os
import subprocess
import sys


def main():
    data = json.load(sys.stdin)
    if data.get("stop_hook_active"):
        return 0
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    out = subprocess.run(["git", "-C", project, "status", "--porcelain"], capture_output=True, text=True)
    if out.returncode != 0 or not out.stdout.strip():
        return 0
    lines = out.stdout.rstrip().splitlines()
    shown = "\n".join(lines[:20]) + ("\n..." if len(lines) > 20 else "")
    reason = ("R-5: there are uncommitted files:\n" + shown + "\nCommit the finished work (with its "
              "CHANGELOG.md line, R-4). If the developer asked to leave them, or the work is not finished, "
              "say so plainly in your reply and stop again.")
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
