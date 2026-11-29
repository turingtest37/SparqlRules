"""Find the spat: and srul: vocabularies, and gist core, and say which versions they are.

The srul: rule vocabulary is read from the SparqlRules checkout this package is installed
from (`pip install -e`), and the spat: pattern vocabulary from a SparqlPatterns checkout
beside it (../SparqlPatterns), so an app always checks its rules against the latest. An
ontology the rules import that is in neither (a domain ontology, such as gistPharma) is looked
for in the app's own ontologies/ directory; where both have one, the repository's wins.
Environment variables point elsewhere:

    SPARQLRULES_DIR     a SparqlRules checkout
    SPARQLPATTERNS_DIR  a SparqlPatterns checkout
    GIST_CORE           a gist core .ttl file, instead of the downloaded one
    SPARQLRULES_CACHE   where downloaded files are kept (default ~/.cache/sparqlrules)

gist core comes from its resolvable IRI, https://w3id.org/semanticarts/ontology/gistCore<version>,
downloaded once into the cache. Whatever version of gist core an ontology imports, the app's
own version stands in for it, and the check says so.

pins() records what was used: each repository's commit, whether its working copy had
uncommitted changes, and the sha256 of every file read. An app keeps the pins it last passed
with in sparqlrules.lock; compare_pins() lists what has moved since.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF
from . import rdfio

GIST_CORE_IRI = re.compile(r"^https://w3id\.org/semanticarts/ontology/gistCore(\d+\.\d+\.\d+)?$")
# The checkout this package was installed from: src/sparqlrules/vocab.py -> the repository root.
PACKAGE_ROOT = Path(__file__).resolve().parents[2]


def repo_dirs() -> dict:
    """name -> (checkout directory, the environment variable that overrides it)."""
    rules = Path(os.environ.get("SPARQLRULES_DIR", PACKAGE_ROOT))
    patterns = Path(os.environ.get("SPARQLPATTERNS_DIR", rules.parent / "SparqlPatterns"))
    return {"SparqlPatterns": (patterns, "SPARQLPATTERNS_DIR"), "SparqlRules": (rules, "SPARQLRULES_DIR")}


class VocabError(RuntimeError):
    pass


def cache_dir() -> Path:
    return Path(os.environ.get("SPARQLRULES_CACHE", Path.home() / ".cache" / "sparqlrules"))


def fetch_gist_core(version: str) -> Path:
    """gist core's Turtle, from the cache or its resolvable IRI."""
    path = cache_dir() / f"gistCore{version}.ttl"
    if path.is_file():
        return path
    url = f"https://w3id.org/semanticarts/ontology/gistCore{version}"
    req = urllib.request.Request(url, headers={"Accept": "text/turtle"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
    except OSError as e:
        raise VocabError(f"cannot download gist core {version} from {url}: {e}; "
                         "set GIST_CORE to a local copy") from e
    g = rdfio.parse(Graph(), data=body.decode("utf-8"), format="turtle")
    version_iri = URIRef(f"https://w3id.org/semanticarts/ontology/gistCore{version}")
    if (None, OWL.versionIRI, version_iri) not in g:
        raise VocabError(f"{url} did not return gist core {version} (no owl:versionIRI <{version_iri}>)")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(body)
    tmp.replace(path)
    return path


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _git(repo: Path, *args) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.strip()


@dataclass
class Vocab:
    root: Path                         # the app's root
    gist_version: str
    repos: dict = field(default_factory=dict)        # name -> checkout dir
    files: dict = field(default_factory=dict)        # ontology IRI / versionIRI -> file
    gist_core: Path | None = None
    substitutions: list = field(default_factory=list)  # (imported IRI, file standing in for it)

    def repo(self, name: str) -> Path:
        return self.repos[name]

    @property
    def srul_definitions(self) -> Path:
        return self.repo("SparqlRules") / "ontologies" / "SparqlRuleDefinitions.ttl"

    @property
    def spat_definitions(self) -> Path:
        return self.repo("SparqlPatterns") / "ontologies" / "SparqlPatternDefinitions.ttl"

    @property
    def shapes(self) -> list:
        return [self.repo("SparqlPatterns") / "ontologies" / "SparqlPatternsShapes.ttl",
                self.repo("SparqlRules") / "ontologies" / "SparqlRulesShapes.ttl"]

    @property
    def definitions(self) -> list:
        return [self.srul_definitions, self.spat_definitions, self.gist_core]

    def query(self, name: str) -> Path:
        return self.repo("SparqlRules") / "queries" / name

    def resolve(self, iri) -> Path | None:
        """The local file for an imported ontology IRI; any gist core version resolves to
        the app's."""
        iri = str(iri)
        if GIST_CORE_IRI.match(iri):
            if not iri.endswith(self.gist_version):
                self.substitutions.append((iri, self.gist_core))
            return self.gist_core
        return self.files.get(iri)

    def pins(self) -> dict:
        out = {}
        for name, d in self.repos.items():
            files = sorted({p for p in self.files.values() if _within(p, d)} | {
                p for p in (*self.shapes, self.query("empty_interface.rq")) if _within(p, d) and p.is_file()})
            out[name] = {"commit": _git(d, "rev-parse", "--short", "HEAD") or "unknown",
                         "dirty": bool(_git(d, "status", "--porcelain", "--", "ontologies", "queries")),
                         "sha256": {str(p.relative_to(d)): sha256(p) for p in files}}
        out["gistCore"] = {"version": self.gist_version, "sha256": {self.gist_core.name: sha256(self.gist_core)}}
        return out


def _within(p: Path, d: Path) -> bool:
    try:
        Path(p).resolve().relative_to(Path(d).resolve())
        return True
    except ValueError:
        return False


def _index(v: Vocab, d: Path):
    """Record each ontology in d/*.ttl under its IRI and its versionIRI; the first file wins."""
    for f in sorted(d.glob("*.ttl")) if d.is_dir() else []:
        try:
            g = rdfio.parse(Graph(), f, format="turtle")
        except Exception as e:
            raise VocabError(f"{f}: not valid Turtle: {e}") from e
        for onto in g.subjects(RDF.type, OWL.Ontology):
            v.files.setdefault(str(onto), f.resolve())
            for vi in g.objects(onto, OWL.versionIRI):
                v.files.setdefault(str(vi), f.resolve())


def locate(root, gist_version: str) -> Vocab:
    """The vocabularies for an app at `root` (see the module docstring)."""
    root = Path(root).resolve()
    v = Vocab(root=root, gist_version=gist_version)
    for name, (d, env) in repo_dirs().items():
        if not (d / "ontologies").is_dir():
            raise VocabError(f"no {name} checkout at {d} (set {env} to one)")
        if name == "SparqlPatterns" and not (d / "ontologies" / "SparqlPatternDefinitions.ttl").is_file() \
                and (d / "ontologies" / "gistPatterningDefinitions.ttl").is_file():
            raise VocabError(f"{d} is a SparqlPatterns checkout from before the move to spat: (it has "
                             f"gistPatterningDefinitions.ttl); check out a newer one, and move the app's rules "
                             f"with SparqlRules' tools/migrate_namespaces.py")
        v.repos[name] = d.resolve()
        _index(v, d / "ontologies")
    # The app's own ontologies (a domain ontology its rules import) come after the
    # repositories, so a copy of a vocabulary file in the app never stands in for the latest.
    _index(v, root / "ontologies")
    v.gist_core = Path(os.environ["GIST_CORE"]).resolve() if "GIST_CORE" in os.environ \
        else fetch_gist_core(gist_version)
    return v


def compare_pins(old: dict, new: dict) -> list:
    """What differs between two pin records, one line each."""
    out = []
    for name in sorted(set(old) | set(new)):
        a, b = old.get(name), new.get(name)
        if a is None or b is None:
            out.append(f"{name}: {'not pinned' if a is None else 'not found now'}")
            continue
        if a.get("commit") != b.get("commit"):
            out.append(f"{name}: commit {a.get('commit')} -> {b.get('commit')}")
        if b.get("dirty"):
            out.append(f"{name}: the working copy has uncommitted changes")
        if a.get("version") != b.get("version"):
            out.append(f"{name}: version {a.get('version')} -> {b.get('version')}")
        for f in sorted(set(a.get("sha256", {})) | set(b.get("sha256", {}))):
            if a.get("sha256", {}).get(f) != b.get("sha256", {}).get(f):
                out.append(f"{name}: {f} changed")
    return out


def write_lock(path: Path, pins: dict, note: str = ""):
    """sparqlrules.lock: the pins as TOML."""
    lines = ["# Written by `sparqlrules pin`: the vocabulary versions this app's checks last passed with.",
             "# `sparqlrules check` warns when the working copies have moved on. Do not edit; re-pin."]
    if note:
        lines.append(f"# {note}")
    for name, rec in pins.items():
        lines += ["", f"[{name}]"]
        for k, val in rec.items():
            if k == "sha256":
                continue
            lines.append(f"{k} = {_toml(val)}")
        if rec.get("sha256"):
            lines += ["", f"[{name}.sha256]"]
            lines += [f'"{f}" = "{h}"' for f, h in sorted(rec["sha256"].items())]
    Path(path).write_text("\n".join(lines) + "\n")


def _toml(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
