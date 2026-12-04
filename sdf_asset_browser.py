"""Path-derived character groups and user-friendly search; no Qt dependency."""
from collections import defaultdict
from pathlib import PurePosixPath
import re


def words(text):
    return tuple(re.findall(r'[^\W_]+',text.casefold()))


def matches(text, query):
    haystack=' '.join(words(text))
    return all(term in haystack for term in words(query))


def character_root(path):
    parts=path.split('/')
    for i,p in enumerate(parts[:-1]):
        if p.casefold().startswith('chr_'):
            return '/'.join(parts[:i+1])
    return None


def display_name(root):
    name=PurePosixPath(root).name
    return name.removeprefix('chr_').replace('_',' ').strip().title()


class CharacterIndex:
    def __init__(self, paths):
        groups=defaultdict(list)
        for path in paths:
            root=character_root(path)
            if root is not None:groups[root].append(path)
        self.groups={root:tuple(sorted(paths)) for root,paths in groups.items()}

    def search(self, query='', offset=0, limit=100):
        roots=[root for root,paths in self.groups.items() if matches(root,query) or any(matches(p,query) for p in paths)]
        roots.sort(key=lambda root:(not display_name(root).casefold().startswith(query.strip().casefold()),not matches(display_name(root),query),display_name(root).casefold(),root))
        return [dict(root=root,name=display_name(root),paths=self.groups[root]) for root in roots[offset:offset+limit]],len(roots)


def preferred_models(root, paths):
    """Only exact realtime family by default; variants require explicit selection."""
    base=PurePosixPath(root).name.casefold()+'_rig_realtime'
    allowed={base,base+'_hair',base+'_clothes'}
    if not any(PurePosixPath(path).stem.casefold()==base for path in paths):return []
    return [path for path in paths if PurePosixPath(path).stem.casefold() in allowed]
