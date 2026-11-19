"""The release script (.github/scripts/release_info.py) cuts releases from CHANGELOG.md: rules R-6 and R-8 of
specs/rules/dev-rules.md. No independent reference applies: the expected outcomes follow the rules' format.
"""
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / ".github" / "scripts" / "release_info.py"
spec = importlib.util.spec_from_file_location("release_info", SCRIPT)
release_info = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_info)

PYPROJECT = '[build-system]\nrequires = ["setuptools>=64"]\n\n[project]\nname = "x"\nversion = "0.2.0"\n'


def test_unreleased_only_means_no_release():
    """R-8: nothing to release while there is only an [Unreleased] block."""
    assert release_info.release("# C\n\n## [Unreleased]\n\n### Added\n- a\n", PYPROJECT) is None


def test_newest_version_heading_is_released_with_its_notes():
    """R-6: the first version heading is the release; its body up to the next heading is the notes."""
    log = ("# C\n\n## [Unreleased]\n\n## [v0.2.0] - Archiving - 2026-11-02\n\n### Added\n- archive\n\n"
           "Version bump: B (new term)\n\n## [v0.1.0] - First - 2026-10-01\n- old\n")
    version, title, notes = release_info.release(log, PYPROJECT)
    assert (version, title) == ("0.2.0", "Archiving")
    assert notes == "### Added\n- archive\n\nVersion bump: B (new term)\n"


def test_version_must_match_pyproject():
    """R-6: the changelog and pyproject.toml must name the same version."""
    with pytest.raises(ValueError, match="pyproject.toml has version 0.2.0"):
        release_info.release("## [v0.3.0] - X - 2026-11-02\n", PYPROJECT)


@pytest.mark.parametrize("heading", ["## [0.2.0] - X - 2026-11-02", "## [v0.2.0] - 2026-11-02",
                                     "## [v0.2.0] X 2026-11-02"])
def test_malformed_headings_are_refused(heading):
    """R-6: a version heading is exactly `## [vX.Y.Z] - title - YYYY-MM-DD`."""
    with pytest.raises(ValueError):
        release_info.release(heading + "\n", PYPROJECT)


def test_main_writes_notes_and_outputs(tmp_path, capsys):
    """The script prints version= and title= for $GITHUB_OUTPUT and writes the notes file."""
    (tmp_path / "CHANGELOG.md").write_text("## [v0.2.0] - Archiving - 2026-11-02\n- a\n")
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    notes = tmp_path / "notes.md"
    code = release_info.main(["x", str(tmp_path / "CHANGELOG.md"), str(tmp_path / "pyproject.toml"),
                              str(notes)])
    assert code == 0 and capsys.readouterr().out == "version=0.2.0\ntitle=Archiving\n"
    assert notes.read_text() == "- a\n"


def test_this_repository_changelog_is_well_formed():
    """R-4, R-6: this repository's own CHANGELOG.md parses, and any release in it matches pyproject.toml."""
    root = SCRIPT.parent.parent.parent
    release_info.release((root / "CHANGELOG.md").read_text(), (root / "pyproject.toml").read_text())


def test_package_version_matches_pyproject():
    """R-6: `sparqlrules.__version__` and pyproject.toml's version are the same, so a release cut in one is
    cut in both."""
    import sparqlrules
    root = SCRIPT.parent.parent.parent
    project = release_info.PYPROJECT_VERSION.search((root / "pyproject.toml").read_text().split("[project]", 1)[-1])
    assert sparqlrules.__version__ == project.group(1)
