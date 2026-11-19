#!/usr/bin/env python3
"""Find the release to cut from CHANGELOG.md (rules R-6 and R-8 of specs/rules/dev-rules.md).

Usage: release_info.py CHANGELOG.md pyproject.toml NOTES_OUT

The release is the first heading of the form `## [vX.Y.Z] - title - YYYY-MM-DD`. If there is one, its version
must equal `[project] version` in pyproject.toml; the script writes the section's body to NOTES_OUT and prints
`version=X.Y.Z` and `title=<title>` (lines for $GITHUB_OUTPUT). With no version heading it prints nothing.
Exit code 1, with the reason on stderr, when the heading is malformed or the versions disagree.
"""
import re
import sys

HEADING = re.compile(r"^## \[(?P<name>[^\]]+)\](?P<rest>.*)$")
VERSION = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
REST = re.compile(r"^ - (?P<title>.+) - (?P<date>\d{4}-\d{2}-\d{2})$")
PYPROJECT_VERSION = re.compile(r'^version\s*=\s*"([^"]+)"\s*$', re.M)


def release(changelog, pyproject):
    """Return (version, title, notes) for the newest version heading, or None if there is none."""
    lines = changelog.splitlines()
    for i, line in enumerate(lines):
        m = HEADING.match(line)
        if not m or m.group("name") == "Unreleased":
            continue
        name = m.group("name")
        if not VERSION.match(name):
            raise ValueError("heading %r: the version must be vX.Y.Z" % line)
        rest = REST.match(m.group("rest"))
        if not rest:
            raise ValueError("heading %r: expected '## [%s] - title - YYYY-MM-DD'" % (line, name))
        project = PYPROJECT_VERSION.search(pyproject.split("[project]", 1)[-1])
        if not project or "v" + project.group(1) != name:
            raise ValueError("CHANGELOG.md releases %s but pyproject.toml has version %s"
                             % (name, project.group(1) if project else "(none)"))
        body = []
        for later in lines[i + 1:]:
            if HEADING.match(later):
                break
            body.append(later)
        return name[1:], rest.group("title"), "\n".join(body).strip() + "\n"
    return None


def main(argv):
    changelog_path, pyproject_path, notes_path = argv[1:4]
    with open(changelog_path, encoding="utf-8") as f:
        changelog = f.read()
    with open(pyproject_path, encoding="utf-8") as f:
        pyproject = f.read()
    try:
        found = release(changelog, pyproject)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    if found:
        version, title, notes = found
        with open(notes_path, "w", encoding="utf-8") as f:
            f.write(notes)
        print("version=%s" % version)
        print("title=%s" % title)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
