"""What every backend shares."""

ALL = object()      # count(ALL): every graph in the store


class StoreError(RuntimeError):
    """The store failed (a server unreachable, or refusing a request): not a refusal of the rules."""


class Backend:
    updates_in_store = False      # does the runner run rules as updates in the store? (see run.py)
    takes_bindings = True         # can select() bind variables, or must the query text carry them?
    wants_fanout = False          # does the planner's join order decide the store's?

    def fanouts(self) -> dict:
        return {}

    def flush(self):
        """Send any updates held back (a backend that batches them); the runner calls it at the
        end of a run."""

    def contains(self, quad) -> bool:
        raise NotImplementedError

    def add(self, quad):
        raise NotImplementedError

    def remove(self, quad):
        raise NotImplementedError

    def clear(self, graph):
        """Empty a named graph."""
        self.update(f"CLEAR SILENT GRAPH <{graph}>")

    def copy(self, source, target):
        """Add every triple of one named graph to another."""
        self.update(f"ADD SILENT GRAPH <{source}> TO GRAPH <{target}>")

    def delta(self, gone: set, added: set) -> tuple:
        """The net change one SPARQL DELETE/INSERT of these quads would make, read from the store
        and written nowhere (BE-1.16): (removed, inserted), two disjoint sets. A quad both deleted
        and inserted stays, so it is in neither."""
        gone = {q for q in gone if self.contains(q)}
        added = {q for q in added if q in gone or not self.contains(q)}
        return gone - added, added - gone

    def write(self, removed: set, inserted: set):
        """Remove, then add, exactly these quads (BE-1.17): the caller has worked out the change."""
        for q in removed:
            self.remove(q)
        for q in inserted:
            self.add(q)

    def apply(self, gone: set, added: set) -> int:
        """Delete then insert, as one SPARQL DELETE/INSERT: a quad both deleted and inserted
        stays. Returns how many quads changed."""
        removed, inserted = self.delta(gone, added)
        self.write(removed, inserted)
        return len(removed) + len(inserted)
