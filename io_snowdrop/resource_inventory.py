"""Resolve native resource identities, not filesystem paths; no implicit case rewrite."""
from collections import defaultdict


class ResourceInventory:
    def __init__(self, paths):
        self.exact=set(paths);self.folded=defaultdict(list)
        for path in sorted(self.exact):
            self.folded[path.casefold()].append(path)

    def resolve(self, requested, *, allow_casefold=False):
        if requested in self.exact:
            return {'requested':requested,'status':'exact','resolved':requested}
        candidates=self.folded.get(requested.casefold(),[])
        if not candidates:
            return {'requested':requested,'status':'missing','resolved':None}
        if len(candidates)!=1:
            return {'requested':requested,'status':'ambiguous','resolved':None,'candidates':list(candidates)}
        return {'requested':requested,'status':'casefold_unique' if allow_casefold else 'casefold_candidate',
                'resolved':candidates[0] if allow_casefold else None,'candidates':list(candidates)}
