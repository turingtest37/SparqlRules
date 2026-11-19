"""The agent hooks in .claude/hooks enforce rules R-4, R-5, R-8 and R-9 of specs/rules/dev-rules.md.

Each test runs a hook as Claude Code does (JSON on stdin) against a throwaway git repository in tmp_path.
No independent reference applies: the expected outcomes are the rules themselves.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent / ".claude" / "hooks"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org"}


def sh(repo, *args):
    subprocess.run(["git", "-C", str(repo)] + list(args), check=True, capture_output=True,
                   env={**os.environ, **GIT_ENV})


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "proj"
    r.mkdir()
    sh(r, "init", "-q")
    sh(r, "checkout", "-q", "-b", "feature/x")
    (r / "README.md").write_text("x\n")
    (r / "CHANGELOG.md").write_text("# Changelog\n")
    (r / "src").mkdir()
    (r / "src" / "a.py").write_text("a = 1\n")
    sh(r, "add", "-A")
    sh(r, "commit", "-q", "-m", "init")
    return r


def run_hook(name, payload, project):
    out = subprocess.run([sys.executable, str(HOOKS / name)], input=json.dumps(payload),
                         capture_output=True, text=True,
                         env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)})
    return out.returncode, out.stdout, out.stderr


def guard(command, repo, cwd=None):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd or repo)}
    return run_hook("git_guard.py", payload, repo)


def test_commit_of_code_without_changelog_is_blocked(repo):
    """R-4: staged code without CHANGELOG.md blocks the commit, and the reason names the rule."""
    (repo / "src" / "a.py").write_text("a = 2\n")
    sh(repo, "add", "src/a.py")
    code, _, err = guard("git commit -m 'change a'", repo)
    assert code == 2 and "R-4" in err and "src/a.py" in err


def test_commit_of_code_with_changelog_passes(repo):
    """R-4: staged code with CHANGELOG.md is allowed."""
    (repo / "src" / "a.py").write_text("a = 2\n")
    (repo / "CHANGELOG.md").write_text("# Changelog\n- a\n")
    sh(repo, "add", "-A")
    assert guard("git commit -m 'change a'", repo)[0] == 0


def test_escape_marker_and_docs_only_commits_pass(repo):
    """R-4: the [no-changelog] marker lets a code commit through; a docs-only commit needs no entry."""
    (repo / "src" / "a.py").write_text("a = 2\n")
    sh(repo, "add", "src/a.py")
    assert guard("git commit -m 'Revert x [no-changelog]'", repo)[0] == 0
    sh(repo, "reset", "-q")
    (repo / "README.md").write_text("y\n")
    sh(repo, "add", "README.md")
    assert guard("git commit -m docs", repo)[0] == 0


def test_add_and_commit_in_one_command_is_blocked(repo):
    """R-4: staging and committing in one command is blocked, since the hook sees the state before it."""
    code, _, err = guard("git add -A && git commit -m x", repo)
    assert code == 2 and "R-4" in err


def test_commit_all_counts_unstaged_changes(repo):
    """R-4: `git commit -am` stages tracked changes at commit time, so they are checked too."""
    (repo / "src" / "a.py").write_text("a = 3\n")
    code, _, err = guard("git commit -am 'change a'", repo)
    assert code == 2 and "src/a.py" in err


def test_other_repositories_are_not_policed(repo, tmp_path):
    """R-4 applies to this repository only: a commit in another checkout is let through."""
    other = tmp_path / "other"
    other.mkdir()
    sh(other, "init", "-q")
    (other / "src").mkdir()
    (other / "src" / "b.py").write_text("b\n")
    sh(other, "add", "-A")
    assert guard("git -C %s commit -m x" % other, repo)[0] == 0


@pytest.mark.parametrize("command", [
    "git push --force origin feature/x", "git push -f", "git push origin +feature/x",
    "git push --force-with-lease origin feature/x", "git push origin develop",
    "git push origin HEAD:develop", "git push origin HEAD:refs/heads/develop", "git push --tags",
])
def test_forbidden_pushes_are_blocked(repo, command):
    """R-5 and R-8: no force-push, no push to develop, no pushed tags."""
    assert guard(command, repo)[0] == 2


def test_plain_push_from_develop_is_blocked_but_a_feature_branch_is_not(repo):
    """R-8: a bare `git push` while on develop is blocked; pushing a feature branch is left to the
    permission prompt (R-9), not blocked."""
    assert guard("git push -u origin feature/x", repo)[0] == 0
    sh(repo, "checkout", "-q", "-b", "develop")
    assert guard("git push", repo)[0] == 2


def test_creating_a_tag_is_blocked_but_listing_is_not(repo):
    """R-8: tags come from CI; reading tags is fine."""
    assert guard("git tag v0.2.0", repo)[0] == 2
    assert guard("git tag -a v0.2.0 -m x", repo)[0] == 2
    assert guard("git tag", repo)[0] == 0
    assert guard("git tag --list 'v*'", repo)[0] == 0


def test_non_git_commands_pass(repo):
    """The guard ignores everything that is not git."""
    assert guard("ls -la && echo commit", repo)[0] == 0
    assert run_hook("git_guard.py", {"tool_name": "Read", "tool_input": {}}, repo)[0] == 0


def test_stop_is_blocked_once_while_files_are_uncommitted(repo):
    """R-5: uncommitted files block the first stop with their list, and the second stop goes through."""
    (repo / "new.txt").write_text("n\n")
    code, out, _ = run_hook("uncommitted_stop.py", {"cwd": str(repo)}, repo)
    decision = json.loads(out)
    assert code == 0 and decision["decision"] == "block" and "new.txt" in decision["reason"]
    code, out, _ = run_hook("uncommitted_stop.py", {"cwd": str(repo), "stop_hook_active": True}, repo)
    assert code == 0 and out == ""


def test_stop_passes_when_clean(repo):
    """R-5: a clean working tree lets the stop through."""
    assert run_hook("uncommitted_stop.py", {"cwd": str(repo)}, repo)[1] == ""


@pytest.mark.parametrize("command", ["git commit -m x src/a.py", "git commit -m x -- src/a.py",
                                     "git commit --include src/a.py -m x", "git commit -o src/a.py -m 'a b'"])
def test_pathspec_commits_count_the_named_files(repo, command):
    """R-4: `git commit PATH` commits PATH from the working tree, so an unstaged code change there counts."""
    (repo / "src" / "a.py").write_text("a = 4\n")
    code, _, err = guard(command, repo)
    assert code == 2 and "src/a.py" in err


def test_option_values_are_not_taken_for_paths(repo):
    """R-4: the value of -m is a message, not a path, so a docs-only commit is not blocked."""
    (repo / "src" / "a.py").write_text("a = 4\n")  # unstaged and not named
    (repo / "README.md").write_text("z\n")
    sh(repo, "add", "README.md")
    assert guard("git commit -m src/a.py", repo)[0] == 0


@pytest.mark.parametrize("command", ["git push -uf origin feature/x", "git push -fu origin feature/x"])
def test_combined_short_force_flags_are_blocked(repo, command):
    """R-5: a force flag inside a cluster of short flags is still a force-push."""
    assert guard(command, repo)[0] == 2


@pytest.mark.parametrize("command", ["git push origin HEAD", "git push origin @",
                                     "git push -o ci.skip origin HEAD"])
def test_pushing_head_from_develop_is_blocked(repo, command):
    """R-8: on develop, HEAD and @ name develop."""
    assert guard(command, repo)[0] == 0
    sh(repo, "checkout", "-q", "-b", "develop")
    assert guard(command, repo)[0] == 2


def test_cd_is_followed(repo, tmp_path):
    """R-4 polices this repository only, also after a `cd` elsewhere in the same command; a `cd` into
    this repository is followed too."""
    other = tmp_path / "other"
    other.mkdir()
    sh(other, "init", "-q")
    (other / "src").mkdir()
    (other / "src" / "b.py").write_text("b\n")
    assert guard("cd %s && git add -A && git commit -m x" % other, repo)[0] == 0
    (repo / "src" / "a.py").write_text("a = 5\n")
    sh(repo, "add", "src/a.py")
    assert guard("cd %s && git commit -m x" % repo, repo, cwd=other)[0] == 2


def test_cd_to_a_variable_is_expanded_or_ignored(repo, tmp_path, monkeypatch):
    """R-4: `cd "$VAR"` is expanded; a `cd` the guard cannot resolve (`cd -`, an unset variable) keeps
    judging the commit where the command started, so it cannot switch the check off."""
    (repo / "src" / "a.py").write_text("a = 7\n")
    sh(repo, "add", "src/a.py")
    monkeypatch.setenv("SR_TEST_REPO", str(repo))
    assert guard('cd "$SR_TEST_REPO" && git commit -m x', repo, cwd=tmp_path)[0] == 2
    assert guard('cd - && git commit -m x', repo)[0] == 2
    assert guard('cd "$SR_TEST_UNSET_VAR" && git commit -m x', repo)[0] == 2


@pytest.mark.parametrize("message", ["Update tests; fix src", "docs: tests | src", "a && b"])
def test_separators_inside_a_quoted_message_are_text(repo, message):
    """R-4: `;`, `|` and `&&` inside a quoted message do not split the command, so words of the message
    are not taken for paths."""
    (repo / "tests").mkdir()
    (repo / "tests" / "t.py").write_text("t\n")
    sh(repo, "add", "tests/t.py", "CHANGELOG.md")
    sh(repo, "commit", "-q", "-m", "tests")
    (repo / "tests" / "t.py").write_text("t2\n")  # unstaged, unrelated
    (repo / "README.md").write_text("w\n")
    sh(repo, "add", "README.md")
    assert guard('git commit -m "%s"' % message, repo)[0] == 0


def test_an_attached_message_does_not_swallow_a_path(repo):
    """R-4: in `-mfix` the message is attached, so the next word is a path."""
    (repo / "src" / "a.py").write_text("a = 8\n")
    assert guard("git commit -mfix src/a.py", repo)[0] == 2


def test_heredoc_bodies_are_not_commands(repo):
    """Text inside a heredoc (a file being written, a commit message) is data, not git calls."""
    command = "cat > notes.txt <<'EOF'\ngit add -A && git commit -m x\ngit push --force\nEOF\necho done"
    assert guard(command, repo)[0] == 0
    (repo / "src" / "a.py").write_text("a = 6\n")
    sh(repo, "add", "src/a.py")
    assert guard("git commit -F - <<'EOF'\nchange a\nEOF", repo)[0] == 2
