"""tools/migrate_namespaces.py (MIG-1.1 to MIG-1.11, specs/tools/migrate-namespaces.md).

Each test builds a small tree in tmp_path and runs the script on it. No independent reference applies: the
expected text is the mapping the spec states, written out by hand.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "tools" / "migrate_namespaces.py"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.org",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.org"}

OLD_RULES = "https://w3id.org/semanticarts/ns/rules/gist/"
OLD_PATTERNS = "https://w3id.org/semanticarts/ns/patterns/gist/"


def load():
    spec = importlib.util.spec_from_file_location("migrate_namespaces", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(*args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, cwd=cwd)


def write(root, rel, text, binary=False):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    (p.write_bytes if binary else p.write_text)(text)
    return p


RULE = f"""@prefix gistr: <{OLD_RULES}> .
@prefix gistp: <{OLD_PATTERNS}> .
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix v: <{OLD_RULES}var/> .
:R a gistr:Rule ; gistr:hasMatchPattern :L .
:L a gistp:SparqlPattern .
v:_x gist:idText "?x"^^gistp:var .
<https://w3id.org/semanticarts/ontology/gistPatterningDefinitions1.2.3> a <x:y> .
"""

RULE_NEW = """@prefix srul: <https://w3id.org/sparqlrules/ns/> .
@prefix spat: <https://w3id.org/sparqlpatterns/ns/> .
@prefix gist: <https://w3id.org/semanticarts/ns/ontology/gist/> .
@prefix v: <https://w3id.org/sparqlrules/ns/var/> .
:R a srul:Rule ; srul:hasMatchPattern :L .
:L a spat:SparqlPattern .
v:_x gist:idText "?x"^^spat:var .
<https://w3id.org/sparqlpatterns/ontology/SparqlPatternsDefinitions1.2.3> a <x:y> .
"""


def test_rule_file_namespaces_prefixes_and_ontology_iris(tmp_path):
    """MIG-1.1, MIG-1.2, MIG-1.3: namespaces, prefixed names, version suffix kept, gist untouched."""
    p = write(tmp_path, "rules/a.trig", RULE)
    out = run(tmp_path)
    assert out.returncode == 0, out.stderr
    assert p.read_text() == RULE_NEW
    assert f"rewrite {p}" in out.stdout and f"{tmp_path}: 1 files rewritten, 0 renamed" in out.stdout


def test_every_mapping_entry():
    """MIG-1.2: each substring replacement, written out by hand."""
    m = load()
    cases = {
        "https://w3id.org/semanticarts/ontology/gistPatternShapes/":
            "https://w3id.org/sparqlpatterns/ontology/SparqlPatternsShapes/",
        "https://w3id.org/semanticarts/ontology/SparqlRulesDefinitionsX.x.x":
            "https://w3id.org/sparqlrules/ontology/SparqlRulesDefinitionsX.x.x",
        "https://w3id.org/semanticarts/ontology/SparqlRulesShapes":
            "https://w3id.org/sparqlrules/ontology/SparqlRulesShapes",
        "https://github.com/semanticarts/SparqlPatterns.git": "https://github.com/turingtest37/SparqlPatterns.git",
        "github.com/semanticarts/SparqlRules": "github.com/turingtest37/SparqlRules",
        "conform to gistPatternShapes and read gistPatterningDefinitions.ttl":
            "conform to SparqlPatternsShapes and read SparqlPatternsDefinitions.ttl",
        "sh:node gistrs:RuleShape ; gistps:X": "sh:node sruls:RuleShape ; spats:X",
    }
    for old, new in cases.items():
        assert m.migrate_text(old) == new


def test_gist_itself_is_never_changed():
    """MIG-1.10: gist core, gistPharma, the gist data namespace and the gist repository stay."""
    m = load()
    text = ("gist:Person <https://w3id.org/semanticarts/ontology/gistCore14.1.0> "
            "<https://w3id.org/semanticarts/ontology/gistPharma1.0.0> "
            "<https://w3id.org/semanticarts/ns/data/gist/_X> https://github.com/semanticarts/gist "
            "xgistr:foo gistrX")
    for suffix in ("", ".py", ".toml", ".md"):
        assert m.migrate_text(text, suffix) == text


def test_toml_quoted_prefix_names(tmp_path):
    """MIG-1.4: output_prefixes keeps naming the prefixes the rule files now declare."""
    p = write(tmp_path, "sparqlrules.toml", """output_prefixes = ["rdf", "gistr", 'gistp', "gistrs", "gist"]\n""")
    run(tmp_path)
    assert p.read_text() == """output_prefixes = ["rdf", "srul", 'spat', "sruls", "gist"]\n"""


def test_python_names(tmp_path):
    """MIG-1.5: GISTR/GISTP and Vocab's attributes in Python; only code-like uses in docs."""
    py = write(tmp_path, "t.py", "from sparqlrules import GISTR, GISTP\nx = (GISTR.rewriteMode, v.gistp_definitions)\n"
                                 "GISTRX = 1\n")
    md = write(tmp_path, "README.md", "We renamed GISTR to SRUL.\n\n```python\nfrom sparqlrules import GISTR\n"
                                      "g.remove((r, GISTR.rewriteMode, None))\n```\n")
    run(tmp_path)
    assert py.read_text() == "from sparqlrules import SRUL, SPAT\nx = (SRUL.rewriteMode, v.spat_definitions)\nGISTRX = 1\n"
    assert md.read_text() == ("We renamed GISTR to SRUL.\n\n```python\nfrom sparqlrules import SRUL\n"
                              "g.remove((r, SRUL.rewriteMode, None))\n```\n")


def test_renames_with_git_mv_and_plain(tmp_path):
    """MIG-1.6: git mv when tracked, plain rename otherwise, skip when the target exists."""
    repo = tmp_path / "repo"
    write(repo, "ontologies/gistPatterningDefinitions.ttl", "# defs\n")
    write(repo, "ontologies/gistPatternShapes.ttl", "# shapes\n")
    env = {**GIT_ENV, "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}
    for cmd in (["init", "-q"], ["add", "ontologies/gistPatterningDefinitions.ttl"], ["commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True, env=env, capture_output=True)
    out = run(repo)
    assert out.returncode == 0, out.stderr
    assert (repo / "ontologies/SparqlPatternsDefinitions.ttl").read_text() == "# defs\n"
    assert (repo / "ontologies/SparqlPatternsShapes.ttl").read_text() == "# shapes\n"
    assert not (repo / "ontologies/gistPatterningDefinitions.ttl").exists()
    staged = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout
    assert "R  ontologies/gistPatterningDefinitions.ttl -> ontologies/SparqlPatternsDefinitions.ttl" in staged

    other = tmp_path / "other"
    write(other, "gistPatternShapes.ttl", "old\n")
    write(other, "SparqlPatternsShapes.ttl", "new\n")
    out = run(other)
    assert "already exists" in out.stderr and (other / "gistPatternShapes.ttl").exists()


def test_skipped_directories_binaries_and_symlinks(tmp_path):
    """MIG-1.7: skipped directories (at any depth, or directly under DIR), binaries, symlinks."""
    old = "gistr:Rule\n"
    skipped = [".git/x", ".venv/x", "a/node_modules/x", "a/__pycache__/x", ".deps/x", "build/x"]
    for rel in skipped:
        write(tmp_path, rel, old)
    deep = write(tmp_path, "src/build/x", old)
    binary = write(tmp_path, "b.bin", b"gistr:Rule\0", binary=True)
    target = write(tmp_path, "outside/t.ttl", old)
    (tmp_path / "link.ttl").symlink_to(target)
    run(tmp_path, "--exclude", "outside")
    for rel in skipped:
        assert (tmp_path / rel).read_text() == old, rel
    assert deep.read_text() == "srul:Rule\n"
    assert binary.read_bytes() == b"gistr:Rule\0"
    assert target.read_text() == old


@pytest.mark.parametrize("glob, kept, changed", [
    ("CHANGELOG.md", ["CHANGELOG.md"], ["docs/CHANGELOG.md"]),
    ("docs", ["docs/CHANGELOG.md", "docs/a/b.ttl"], ["CHANGELOG.md"]),
    ("docs/", ["docs/CHANGELOG.md", "docs/a/b.ttl"], ["CHANGELOG.md"]),
    ("docs/*.md", ["docs/CHANGELOG.md"], ["CHANGELOG.md", "docs/a/b.ttl"]),
])
def test_exclude_is_relative_to_dir(tmp_path, glob, kept, changed):
    """MIG-1.8: an exclude matches the path relative to DIR, or a directory and everything under it."""
    for rel in ("CHANGELOG.md", "docs/CHANGELOG.md", "docs/a/b.ttl"):
        write(tmp_path, rel, "gistp:var\n")
    run(tmp_path, "--exclude", glob)
    for rel in kept:
        assert (tmp_path / rel).read_text() == "gistp:var\n", rel
    for rel in changed:
        assert (tmp_path / rel).read_text() == "spat:var\n", rel


def test_dry_run_writes_nothing(tmp_path):
    """MIG-1.9: same report, no change on disk."""
    p = write(tmp_path, "a.trig", RULE)
    r = write(tmp_path, "gistPatternShapes.ttl", "x\n")
    out = run(tmp_path, "--dry-run")
    assert p.read_text() == RULE and r.exists()
    assert f"rewrite {p}" in out.stdout and "rename" in out.stdout and "(dry run)" in out.stdout


def test_idempotent_and_line_endings_kept(tmp_path):
    """MIG-1.1, MIG-1.10: a second run changes nothing; CRLF stays CRLF."""
    p = write(tmp_path, "a.trig", RULE.replace("\n", "\r\n").encode(), binary=True)
    run(tmp_path)
    first = p.read_bytes()
    assert first == RULE_NEW.replace("\n", "\r\n").encode()
    out = run(tmp_path)
    assert p.read_bytes() == first and "0 files rewritten, 0 renamed" in out.stdout


def test_not_a_directory(tmp_path):
    """MIG-1.11: a usage error, exit 2."""
    out = run(tmp_path / "missing")
    assert out.returncode == 2 and "is not a directory" in out.stderr
