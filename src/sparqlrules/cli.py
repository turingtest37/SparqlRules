"""srul: the command line.

    sparqlrules check [--only STAGE,...] [--write]   every check sparqlrules.toml asks for (see check.py)
    sparqlrules golden [--write]                     only the generated-files check; --write regenerates them
    sparqlrules compile [RULESET] [--target T] [--item VAR=VALUE ...] [--script --unroll N --now TIME]
                                             the compiled rules: every rule's update, one script, or SPARQL-RL
    sparqlrules pin                                  record the vocabulary versions in sparqlrules.lock
    sparqlrules vocab                                where the vocabularies were found
    sparqlrules conformance [DIR] [--backend B] [--dialect D] [--target T]   run the srul: conformance suite

Run from the app's directory (or below it): sparqlrules.toml is found there or above.
"""

from __future__ import annotations

import argparse
import sys

from . import check as checks
from .backends import StoreError
from .expr import RuleError
from .manifest import ManifestError, load
from .vocab import VocabError, locate, write_lock


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sparqlrules", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-C", "--manifest", help="the sparqlrules.toml (default: found from the current directory)")
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check")
    c.add_argument("--only", help="comma-separated stages: " + ", ".join(checks.STAGES))
    c.add_argument("--write", action="store_true", help="regenerate out-of-date generated files")
    g = sub.add_parser("golden")
    g.add_argument("--write", action="store_true")
    k = sub.add_parser("compile")
    k.add_argument("ruleset", nargs="?")
    k.add_argument("--target", help="the language to compile to: sparql11, sparql12 or srl "
                   "(default: the ruleset's target setting)")
    k.add_argument("--item", action="append", default=[], metavar="VAR=VALUE",
                   help="a srul:forEach item's value (an IRI), repeatable")
    k.add_argument("--script", action="store_true", help="one SPARQL Update request, every rule in order")
    k.add_argument("--unroll", type=int, default=20, help="with --script: repetitions of a ToFixpoint rule")
    k.add_argument("--now", help="the run's time, ISO 8601 with a zone (e.g. 2026-10-24T22:15:30Z), which names an archiving rule's copy in a --script")
    sub.add_parser("pin")
    sub.add_parser("vocab")
    f = sub.add_parser("conformance")
    f.add_argument("dir", nargs="?", help="the suite (default: validation/conformance in the SparqlRules checkout)")
    f.add_argument("--backend", action="append",
                   help="oxigraph, rdflib and/or fuseki (default: each one runnable here). fuseki runs on "
                        "the dataset at $SPARQLRULES_FUSEKI_TEST, which each case empties")
    f.add_argument("--dialect", default="generic", help="generic, allegrograph or jena: the SPARQL the rules "
                   "compile to, which a backend running rules in the store executes (default: generic)")
    f.add_argument("--target", default="sparql11", help="sparql11, sparql12 or srl: the language the rules "
                   "compile to (default: sparql11). srl is compiled and compared as text, not run")
    args = ap.parse_args(argv)

    try:
        if args.command == "conformance":
            from . import conformance
            from .backends import runnable
            if args.target == "srl" and args.backend:        # CLI-1.26
                raise RuleError("--backend has no meaning for the srl target, which is not run")
            return conformance.main(args.dir, args.backend or runnable(), args.dialect, args.target)
        m = load(args.manifest)
        if args.command == "check":
            ok = checks.run(m, only=args.only.split(",") if args.only else None, write=args.write)
            return 0 if ok else 1
        if args.command == "golden":
            ok = checks.run(m, only=["compile", "golden"], write=args.write)
            return 0 if ok else 1
        if args.command == "compile":
            rs = m.ruleset(args.ruleset)
            target = rs.target if args.target is None else args.target
            if target == "srl" and args.script:        # CLI-1.25: refused before the rule base is built
                raise RuleError("--script writes SPARQL Update, and the srl target has none")
            if target == "srl" and args.item:
                raise RuleError("--item binds a srul:forEach item, and the srl target has none")
            rb = rs.rulebase() if args.target is None else rs.rulebase(target=args.target)
            item = dict(kv.split("=", 1) for kv in args.item)
            if args.script and not item and rb.for_each is not None:      # CLI-1.16 (F-4)
                raise RuleError("--script on a srul:forEach rule set needs --item: without one, the script "
                                "would process every item at once, not one at a time in order")
            if args.script:
                from datetime import datetime
                now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else None
                sys.stdout.write(rb.script(item, unroll=args.unroll, now=now))
            elif item:
                sys.stdout.write(rb.request([rb.compile(r, item, prologue=False) for r in rb.rules]))
            else:
                sys.stdout.write(rb.listing())
            return 0
        vocab = locate(m.root, m.gist_core)
        if args.command == "vocab":
            for name, d in vocab.repos.items():
                print(f"{name:30} {d}")
            print(f"{'gist core ' + m.gist_core:30} {vocab.gist_core}")
            return 0
        if args.command == "pin":
            pins = vocab.pins()
            write_lock(m.lock, pins)
            for name, rec in pins.items():
                print(f"{name:30} {rec.get('commit', rec.get('version'))}{'  (uncommitted changes)' if rec.get('dirty') else ''}")
            print(f"wrote {m.lock}")
            return 0
    except (ManifestError, VocabError, RuleError, StoreError) as e:
        print(f"sparqlrules: {e}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
