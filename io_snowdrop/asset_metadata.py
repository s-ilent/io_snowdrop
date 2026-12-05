"""Source-backed browse labels; native paths remain the identity."""
from collections import defaultdict
from pathlib import PurePosixPath
import re


_MAP_MARKER = re.compile(r'_mapname_(.+)\.txt\Z', re.IGNORECASE)
_MAP_ID = re.compile(r'[0-9a-fA-F]{32}\Z')


def map_aliases(paths):
    """Return authored name markers only for unambiguous map folders."""
    candidates = defaultdict(set)
    for path in paths:
        p = PurePosixPath(path)
        match = _MAP_MARKER.fullmatch(p.name)
        if match and p.parent.parent.name.casefold() == 'maps' and _MAP_ID.fullmatch(p.parent.name):
            candidates[str(p.parent)].add((match.group(1), path))
    return {root: {'root': root, 'name': next(iter(rows))[0], 'source': next(iter(rows))[1]}
            for root, rows in sorted(candidates.items()) if len(rows) == 1}


def search_aliases(aliases, query='', offset=0, limit=100):
    terms = re.findall(r'[^\W_]+', query.casefold())
    rows = [row for row in aliases.values() if all(term in (row['name']+' '+row['root']).casefold() for term in terms)]
    rows.sort(key=lambda row: (row['name'].casefold(), row['root']))
    return rows[offset:offset+limit], len(rows)
