---
name: sparqlrules-update-deps
description: Update, upgrade or re-pin the SparqlRules compiler and SparqlPatterns vocabulary that a SparqlRules app (a directory with sparqlrules.toml and .deps/ worktrees) uses; move .deps to a newer develop, or to a feature branch the app needs before it is merged; merge that work back into develop; and run sparqlrules pin. Use when asked to update dependencies, pull the latest SparqlRules/SparqlPatterns, fix "the vocabularies are not the ones in sparqlrules.lock", or bring compiler changes into develop.
---

> Valid for sparqlrules after the move to `srul:`/`spat:` (unreleased, 2026-11-19). The source is
> `SparqlRules/skills/sparqlrules-update-deps/`; `~/.claude/skills/sparqlrules-update-deps` is a symlink to it. Update it in the same
> commit as any interface change it describes (rule R-11).

A SparqlRules app gets the compiler and both vocabularies from two **detached git
worktrees** in its gitignored `.deps/`: `.deps/SparqlRules` (installed editable into the app's
`.venv`) and `.deps/SparqlPatterns` beside it. They belong to the main checkouts `~/dev/SparqlRules`
and `~/dev/SparqlPatterns`, which stay on whatever branch the user is working on. **Never switch
or reset those main checkouts.** `sparqlrules.lock` records which commits the app was checked
against. Commands run from the app's root.

## See where things stand

```bash
.venv/bin/sparqlrules vocab                       # paths in use + gist core
git -C ~/dev/SparqlRules worktree list            # main checkout's branch, and .deps' commit
git -C ~/dev/SparqlRules fetch origin; git -C ~/dev/SparqlPatterns fetch origin
for r in SparqlRules SparqlPatterns; do
  echo "== $r: HEAD $(git -C .deps/$r rev-parse --short HEAD), develop $(git -C .deps/$r rev-parse --short develop), origin/develop $(git -C .deps/$r rev-parse --short origin/develop)"
  git -C .deps/$r log --oneline HEAD..origin/develop | head
done
```

The worktrees share the main checkouts' refs, so `develop` and `origin/develop` here are the same
branches as in `~/dev`.

## Move to a newer develop

1. If `origin/develop` is ahead of local `develop`, fast-forward local `develop` without checking
   it out. Git refuses (`! [rejected] … (non-fast-forward)`) if they've diverged, and then the
   user decides:
   ```bash
   git -C ~/dev/SparqlRules fetch . origin/develop:develop       # only when develop is not checked out anywhere
   ```
   If `develop` *is* the main checkout's branch, use `git -C ~/dev/SparqlRules merge --ff-only
   origin/develop` instead, but only when that checkout is clean.
2. Point `.deps` at it, reinstall (only needed if SparqlRules' own dependencies changed, but
   cheap), and check:
   ```bash
   git -C .deps/SparqlRules    checkout --detach develop
   git -C .deps/SparqlPatterns checkout --detach develop
   .venv/bin/pip install -q -r requirements.txt
   .venv/bin/sparqlrules check | grep -v '^  PASS'
   ```
3. If `golden` fails, the compiler now writes different SPARQL. Read the difference before
   accepting it, then regenerate, recheck and pin:
   ```bash
   .venv/bin/sparqlrules golden --write && git diff --stat golden/ && git diff golden/ | head -80
   .venv/bin/sparqlrules check | tail -1      # N checks: ALL PASS
   .venv/bin/sparqlrules pin                  # rewrites sparqlrules.lock with the new commits
   ```
4. If the app runs on Fuseki, rerun its Fuseki tests (and any benchmarks, if the compiler
   change could affect speed).
5. Commit `sparqlrules.lock` and `golden/` together, saying which commits they moved to.

`pin` with nothing new rewrites the same lock (`git status` shows no change). That's a quick way
to confirm the lock matches.

## Crossing the move to srul:/spat:

An app whose rules still say `gistr:`/`gistp:` (or whose `.deps/SparqlPatterns` still has
`gistPatterningDefinitions.ttl`, which `sparqlrules` now refuses by name) moves in one step, on a branch
in the app:

```bash
python3 .deps/SparqlRules/tools/migrate_namespaces.py . --dry-run   # after .deps/SparqlRules is on the new develop
python3 .deps/SparqlRules/tools/migrate_namespaces.py . --exclude CHANGELOG.md
grep -rIn -E "gistp|gistr|semanticarts/ns/(patterns|rules)|gistPattern" . --exclude-dir=.deps --exclude-dir=.venv
```

The script also rewrites the app's `sparqlrules.toml` prefix names, Python (`GISTR` → `SRUL`) and the
golden files' IRIs. Then point both `.deps` worktrees at the new develop, reinstall, and run
`sparqlrules check`; if `golden` fails for anything but IRIs, read the difference before `golden --write`;
then `pin`. Test names and other strings that merely contain `gistr` are left for you.

## When the app needs compiler work not yet on develop

1. Branch in the dependency repo **from develop**, and do the work there, with tests
   (`.venv/bin/python -m pytest` and `sparqlrules conformance` in SparqlRules). If the main checkout
   is busy on another branch, work in the `.deps` worktree itself:
   ```bash
   git -C .deps/SparqlRules checkout -b feature/<name> develop
   ```
2. While it's unmerged, the app runs on that branch: `.deps/SparqlRules` checked out on it (or
   `checkout --detach feature/<name>`), then `check`, `golden --write` and `pin`. Say so in the
   app's CLAUDE.md, so nobody "fixes" `.deps` back to develop.
3. To merge, **only when the user asks to merge that branch** (SparqlRules rule R-8: no merge into
   develop on your own, whatever a verdict or green test says): fast-forward develop to the branch, which
   refuses if develop has moved on:
   ```bash
   git -C ~/dev/SparqlRules fetch . feature/<name>:develop      # develop not checked out anywhere
   # or, in a clean checkout that is on develop:
   git -C ~/dev/SparqlRules merge --ff-only feature/<name>
   ```
   If it's rejected, rebase the feature branch on develop, retest, and try again. Then put
   `.deps` back on a detached develop (step 2 above), pin, commit, and take the "needs unmerged
   work" note out of the app's CLAUDE.md.
4. **Don't push and don't delete branches** unless the user asks. Tell them what is ahead of
   `origin` (`git -C ~/dev/SparqlRules log --oneline origin/develop..develop`) and ask.

## Gotchas

- **An import stops resolving when a vocabulary renames its ontology** (as SparqlRules did with
  `SparqlRulesDefinitions` → `SparqlRuleDefinitions`, Q-11). `check` then fails in `imports` with
  `does not resolve to a local file (imported by …); the vocabularies have <new IRI>`, and `terms` and
  `shacl` fail as `not checked`. Change the rule files' `owl:imports` to the IRI it names, then
  `golden --write` if needed, `check` and `pin`.
- **`git checkout develop` inside `.deps/SparqlRules` fails** when the main checkout has develop
  checked out ("already checked out at …"). That's why `.deps` uses `--detach`.
- **`fetch . X:develop` fails when develop is checked out**:
  `fatal: Refusing to fetch into current branch refs/heads/develop of non-bare repository`, then
  `fatal: The remote end hung up unexpectedly`. Nothing changed. Use `merge --ff-only` in that
  (clean) checkout instead.
- **The editable install follows the worktree**, so moving `.deps/SparqlRules` changes the
  compiler immediately, with no reinstall needed. The `pip install` is for new third-party
  requirements.
- **SparqlRules and SparqlPatterns move together.** A compiler commit can expect a vocabulary
  term or shape that exists only on a SparqlPatterns branch. Move both, and `check` tells you if
  they disagree (SHACL or `terms` failures).
- **`check` notes the vocabulary versions**: "the vocabularies are the ones in sparqlrules.lock"
  means pinned and current. Anything else means run `pin` after you've accepted the change.
- **This git has no `git switch`.** Use `checkout -b` / `checkout --detach`.
