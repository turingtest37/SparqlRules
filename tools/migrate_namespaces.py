#!/usr/bin/env python3
"""Move a directory of rules, tests and docs from the old semanticarts namespaces to the new ones.

    python3 tools/migrate_namespaces.py DIR [DIR ...] [--exclude GLOB ...] [--dry-run]

The pattern vocabulary moved from gistp: <https://w3id.org/semanticarts/ns/patterns/gist/> to
spat: <https://w3id.org/sparqlpatterns/ns/>, and the rule vocabulary from gistr:
<https://w3id.org/semanticarts/ns/rules/gist/> to srul: <https://w3id.org/sparqlrules/ns/>. The
ontology IRIs, the SparqlPatterns file names and the repository URLs moved with them (MAPPING).
The specification is specs/tools/migrate-namespaces.md (MIG-1).

Every text file under DIR is rewritten: full IRIs first, then the prefixed names gistp:/gistr:
(the @prefix and PREFIX lines included, so a rule file keeps parsing), then the bare ontology
names. Python files also get GISTP/GISTR (exported by sparqlrules) renamed; .toml files their
quoted prefix names ("gistr" in output_prefixes); docs (.md, .ipynb, .rst) only code-like uses.
Files named after the old ontologies are renamed, with `git mv` when git tracks them. gist itself
(gist:, gistCore, the .../ns/data/gist/ data namespace) is not touched.

Running it twice changes nothing the second time. It skips .git, .venv, node_modules and caches at
any depth, .deps and build directly under DIR, binary files, this script itself, and every path
matched by an --exclude glob (relative to DIR, e.g. CHANGELOG.md, whose past entries keep the names
they were written with; a directory excludes everything under it). Review what it leaves with:

    grep -rIn -E "gistp|gistr|semanticarts/ns/(patterns|rules)|gistPattern" DIR

Standard library only.
"""
import argparse
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path

OLD_PATTERNS = "https://w3id.org/semanticarts/ns/patterns/gist/"
NEW_PATTERNS = "https://w3id.org/sparqlpatterns/ns/"
OLD_RULES = "https://w3id.org/semanticarts/ns/rules/gist/"
NEW_RULES = "https://w3id.org/sparqlrules/ns/"

#  Plain substring replacements, applied in this order.
MAPPING = [
    (OLD_PATTERNS, NEW_PATTERNS),
    (OLD_RULES, NEW_RULES),
    ("https://w3id.org/semanticarts/ontology/gistPatterningDefinitions",
     "https://w3id.org/sparqlpatterns/ontology/SparqlPatternsDefinitions"),
    ("https://w3id.org/semanticarts/ontology/gistPatternShapes",
     "https://w3id.org/sparqlpatterns/ontology/SparqlPatternsShapes"),
    ("https://w3id.org/semanticarts/ontology/SparqlRulesDefinitions",
     "https://w3id.org/sparqlrules/ontology/SparqlRulesDefinitions"),
    ("https://w3id.org/semanticarts/ontology/SparqlRulesShapes",
     "https://w3id.org/sparqlrules/ontology/SparqlRulesShapes"),
    ("github.com/semanticarts/SparqlPatterns", "github.com/turingtest37/SparqlPatterns"),
    ("github.com/semanticarts/SparqlRules", "github.com/turingtest37/SparqlRules"),
    ("gistPatterningDefinitions", "SparqlPatternsDefinitions"),
    ("gistPatternShapes", "SparqlPatternsShapes"),
]

#  Regular expressions, applied after MAPPING. A prefixed name starts at a word boundary, so
#  "gistp:" in "?x a gistp:SparqlVariable" or "@prefix gistp: <...>" is caught.
PREFIXES = [
    (re.compile(r"\bgistp:"), "spat:"),
    (re.compile(r"\bgistr:"), "srul:"),
    (re.compile(r"\bgistps:"), "spats:"),      # the shapes' own prefixes
    (re.compile(r"\bgistrs:"), "sruls:"),
]
#  .toml: quoted prefix names, as in output_prefixes = ["rdf", "gistr"] (MIG-1.4).
TOML = [(re.compile(r"""(["'])gist(p|r|ps|rs)\1"""),
         lambda m: m.group(1) + {"p": "spat", "r": "srul", "ps": "spats", "rs": "sruls"}[m.group(2)] + m.group(1))]
#  .py: the names sparqlrules exports, and Vocab's renamed attributes (MIG-1.5).
PYTHON = [
    (re.compile(r"\bGISTP\b"), "SPAT"),
    (re.compile(r"\bGISTR\b"), "SRUL"),
    (re.compile(r"\.gistr_definitions\b"), ".srul_definitions"),
    (re.compile(r"\.gistp_definitions\b"), ".spat_definitions"),
]
#  Docs: only code-like uses, an attribute access or a line importing from sparqlrules (MIG-1.5).
_NAMES = {"GISTP": "SPAT", "GISTR": "SRUL"}
DOCS = [
    (re.compile(r"\b(GISTP|GISTR)(?=\.\w)"), lambda m: _NAMES[m.group(1)]),
    (re.compile(r"^(.*\bfrom sparqlrules[\w.]* import\b.*)$", re.M),
     lambda m: re.sub(r"\b(GISTP|GISTR)\b", lambda n: _NAMES[n.group(1)], m.group(1))),
]
DOC_SUFFIXES = (".md", ".ipynb", ".rst")

RENAMES = {
    "gistPatterningDefinitions.ttl": "SparqlPatternsDefinitions.ttl",
    "gistPatternShapes.ttl": "SparqlPatternsShapes.ttl",
}

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache"}   # at any depth
SKIP_TOP = {".deps", "build"}                                                           # directly under DIR


def migrate_text(text: str, suffix: str = "") -> str:
    """The text with the old names replaced; suffix (".py", ".toml", ".md", ...) picks the extra rules."""
    for old, new in MAPPING:
        text = text.replace(old, new)
    extra = PYTHON if suffix == ".py" else TOML if suffix == ".toml" else DOCS if suffix in DOC_SUFFIXES else []
    for rx, new in PREFIXES + extra:
        text = rx.sub(new, text)
    return text


def excluded(rel: str, exclude) -> bool:
    """rel (relative to DIR, with /) equals a glob, matches it, or lies under it (MIG-1.8)."""
    for g in exclude:
        g = g.strip("/")
        if rel == g or fnmatch.fnmatchcase(rel, g) or rel.startswith(g + "/"):
            return True
    return False


def files(root: Path, exclude=()):
    me = Path(__file__).resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        top = Path(dirpath) == root
        dirnames[:] = sorted(d for d in dirnames
                             if d not in SKIP_DIRS and not (top and d in SKIP_TOP)
                             and not excluded((Path(dirpath) / d).relative_to(root).as_posix(), exclude))
        for f in sorted(filenames):
            p = Path(dirpath) / f
            if p.is_file() and not p.is_symlink() and p.resolve() != me \
                    and not excluded(p.relative_to(root).as_posix(), exclude):
                yield p


def read_text(p: Path):
    data = p.read_bytes()
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def rename(p: Path, new: Path, dry_run: bool):
    if dry_run:
        return
    inside = subprocess.run(["git", "-C", str(p.parent), "ls-files", "--error-unmatch", p.name],
                            capture_output=True).returncode == 0
    if inside:
        subprocess.run(["git", "-C", str(p.parent), "mv", p.name, new.name], check=True)
    else:
        p.rename(new)


def migrate(root: Path, dry_run: bool = False, exclude=()) -> tuple[int, int]:
    root = Path(root)
    changed = renamed = 0
    for p in list(files(root, exclude)):
        text = read_text(p)
        if text is not None:
            new = migrate_text(text, p.suffix)
            if new != text:
                changed += 1
                print(f"rewrite {p}")
                if not dry_run:
                    p.write_bytes(new.encode("utf-8"))      # bytes, so line endings stay as they were
        if p.name in RENAMES:
            target = p.with_name(RENAMES[p.name])
            if target.exists():
                print(f"skip    {p}: {target.name} already exists", file=sys.stderr)
                continue
            renamed += 1
            print(f"rename  {p} -> {target.name}")
            rename(p, target, dry_run)
    return changed, renamed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dirs", nargs="+", type=Path)
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help="a path, relative to DIR, to leave alone (repeatable)")
    ap.add_argument("--dry-run", action="store_true", help="list what would change, write nothing")
    args = ap.parse_args(argv)
    for d in args.dirs:
        if not d.is_dir():
            ap.error(f"{d} is not a directory")
        changed, renamed = migrate(d, args.dry_run, args.exclude)
        print(f"{d}: {changed} files rewritten, {renamed} renamed{' (dry run)' if args.dry_run else ''}")


if __name__ == "__main__":
    main()
