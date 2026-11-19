#!/usr/bin/env python3
"""PreToolUse hook on Bash: enforce rules R-4, R-5, R-8 and R-9 of specs/rules/dev-rules.md.

Blocks (exit code 2, reason on stderr):
- a `git commit` in this repository whose staged files touch code paths but not CHANGELOG.md (R-4),
  unless the command contains the escape marker [no-changelog];
- a `git add` and a `git commit` in one command, since the check sees only what was staged before (R-4);
- a force-push, or a push to `develop` (R-5, R-8);
- creating a tag (R-8: CI tags releases).

Runs with the system python3, so it uses only the standard library.
"""
import json
import os
import re
import shlex
import subprocess
import sys

CODE_PREFIXES = ("src/", "tests/", "validation/", "ontologies/", "examples/", "queries/",
                 ".github/", ".claude/hooks/")
CODE_FILES = ("pyproject.toml",)
CHANGELOG = "CHANGELOG.md"
MARKER = "[no-changelog]"
MAIN_BRANCH = "develop"


def git(cwd, *args):
    out = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)


def segments(command):
    """Split a shell command into simple commands at ;, &&, ||, | and newlines. Heredoc bodies are
    data (a file's text, a commit message), so they are dropped first."""
    command = HEREDOC.sub(lambda m: m.group(3), command)
    out, cur, quote, i = [], [], None, 0
    while i < len(command):  # split outside quotes only, so a message may hold ; or |
        ch = command[i]
        if quote:
            if ch == quote:
                quote = None
            elif ch == "\\" and quote == '"' and i + 1 < len(command):
                cur.append(ch)
                i += 1
                ch = command[i]
            cur.append(ch)
        elif ch in "'\"":
            quote = ch
            cur.append(ch)
        elif command.startswith("&&", i) or command.startswith("||", i):
            out.append("".join(cur))
            cur = []
            i += 1
        elif ch in ";|\n":
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def git_call(segment):
    """Return (directory or None, subcommand, args, parsed) if the segment runs git, else None. parsed is
    False when the shell words could not be split exactly (unbalanced quotes)."""
    parsed = True
    try:
        words = shlex.split(segment)
    except ValueError:
        words, parsed = segment.split(), False
    while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
        words = words[1:]  # leading VAR=value assignments
    if not words or os.path.basename(words[0]) != "git":
        return None
    directory, i = None, 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "-C" and i + 1 < len(words):
            directory = words[i + 1]
            i += 2
        elif words[i] in ("-c", "--git-dir", "--work-tree") and i + 1 < len(words):
            i += 2
        else:
            i += 1
    if i >= len(words):
        return None
    return directory, words[i], words[i + 1:], parsed


def is_code(path):
    return path.startswith(CODE_PREFIXES) or path in CODE_FILES


COMMIT_VALUE_OPTIONS = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--reuse-message",
                        "--reedit-message", "--template", "--author", "--date", "--cleanup", "--fixup",
                        "--squash", "--trailer", "--pathspec-from-file"}


def takes_next_value(word):
    """True for a short-flag cluster whose value-taking flag (m, F, C, c, t) comes last, as in -am;
    in -mfix the value is attached."""
    if not re.match(r"^-[a-zA-Z]+$", word):
        return False
    for k, ch in enumerate(word[1:], 1):
        if ch in "mFCct":
            return k == len(word) - 1
    return False


def commit_pathspecs(args):
    """The paths named on a `git commit` command line, which it commits from the working tree."""
    paths, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return paths + args[i + 1:]
        if a in COMMIT_VALUE_OPTIONS or takes_next_value(a):
            i += 2  # the option's value is the next word
            continue
        if not a.startswith("-"):
            paths.append(a)
        i += 1
    return paths


def check_commit(cwd, args, command, parsed=True):
    if MARKER in command:
        return None
    staged = (git(cwd, "diff", "--cached", "--name-only") or "").splitlines()
    if any(a in ("-a", "--all") or re.match(r"^-[a-zA-Z]*a[a-zA-Z]*$", a) for a in args):
        staged += (git(cwd, "diff", "--name-only") or "").splitlines()
    paths = commit_pathspecs(args) if parsed else []
    if paths:  # `git commit PATH...` (and --include/--only) commits those paths as they are on disk
        staged += (git(cwd, "diff", "--name-only", "--", *paths) or "").splitlines()
    code = sorted({p for p in staged if is_code(p)})
    if code and CHANGELOG not in staged:
        shown = "\n  ".join(code[:10]) + ("\n  ..." if len(code) > 10 else "")
        return ("R-4: this commit changes code but CHANGELOG.md is not staged.\n  " + shown +
                "\nAdd a line under '## [Unreleased]' (Added/Changed/Fixed/Removed), keep the "
                "'Version bump:' line right, stage CHANGELOG.md, then commit in a separate command. "
                "For merges, reverts and changelog-only fixes put " + MARKER + " in the command.")
    return None


PUSH_VALUE_OPTIONS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}


def check_push(cwd, args):
    if any(a in ("--force", "--force-with-lease", "--force-if-includes", "--mirror")
           or a.startswith("--force-with-lease=") or re.match(r"^-[a-zA-Z]*f[a-zA-Z]*$", a)
           or a.startswith("+") or (":" in a and a.split(":", 1)[0].startswith("+")) for a in args):
        return "R-5: force-pushing rewrites published history and is not allowed."
    if "--tags" in args or "--follow-tags" in args:
        return "R-8: tags are created by CI from the changelog, never pushed by hand."
    words, i = [], 0
    while i < len(args):
        if args[i] in PUSH_VALUE_OPTIONS:
            i += 2
            continue
        if not args[i].startswith("-"):
            words.append(args[i])
        i += 1
    refs = words[1:]  # after the remote
    on_main = git(cwd, "rev-parse", "--abbrev-ref", "HEAD") == MAIN_BRANCH
    for ref in refs:
        dest = ref.split(":", 1)[1] if ":" in ref else ref
        if dest in (MAIN_BRANCH, "refs/heads/" + MAIN_BRANCH) or (dest in ("HEAD", "@") and on_main):
            return ("R-8: pushing to %s directly is not allowed; it changes only when the developer "
                    "asks for that merge." % MAIN_BRANCH)
    if not refs and on_main:
        return "R-8: this would push %s; work on a feature branch instead." % MAIN_BRANCH
    return None


def check_tag(args):
    listing = {"-l", "--list", "-v", "--verify", "--contains", "--no-contains", "--points-at",
               "--merged", "--no-merged", "-n"}
    if not args or any(a in listing or a.startswith("-n") or a.startswith("--sort") or
                       a.startswith("--format") for a in args):
        return None
    return "R-8: tags are created by CI from the changelog, never by hand."


def decide(command, cwd, project):
    """Return the reason to block, or None."""
    calls = []
    for s in segments(command):  # follow `cd DIR` so each git call is judged where it runs
        m = re.match(r"^cd\s+(\S+)$", s)
        if m:
            target = os.path.expandvars(os.path.expanduser(m.group(1).strip("'\"")))
            target = os.path.normpath(os.path.join(cwd, target))
            if os.path.isdir(target):  # else (cd -, an unknown variable) keep judging where we were
                cwd = target
            continue
        c = git_call(s)
        if c:
            calls.append((cwd,) + c)
    subs = [c[2] for c in calls]
    for here, directory, sub, args, parsed in calls:
        where = here
        if directory:
            where = os.path.normpath(os.path.join(here, os.path.expandvars(os.path.expanduser(directory))))
        top = git(where, "rev-parse", "--show-toplevel")
        if not top or os.path.realpath(top) != os.path.realpath(project):
            continue  # another repository: not ours to police
        if sub == "commit":
            if "add" in subs[:subs.index("commit")] and MARKER not in command:
                return ("R-4: stage files (git add) in one command and commit in the next; the "
                        "changelog check sees only what was staged before this command runs.")
            reason = check_commit(where, args, command, parsed)
        elif sub == "push":
            reason = check_push(where, args)
        elif sub == "tag":
            reason = check_tag(args)
        else:
            reason = None
        if reason:
            return reason
    return None


def main():
    data = json.load(sys.stdin)
    if data.get("tool_name") != "Bash":
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    reason = decide(command, data.get("cwd") or project, project)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
