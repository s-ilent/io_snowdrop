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
    """Recognize exact main rig families, including the observed chr_her_ prefix.

    Never combine two possible main rigs or infer compatibility of costumes.
    """
    folder=PurePosixPath(root).name.casefold()
    if not folder.startswith('chr_'):return []
    stems={folder}
    if not folder.startswith('chr_her_'):
        stems.add('chr_her_'+folder[4:])
    bases={stem+tail for stem in stems for tail in ('_rig','_rig_realtime')}
    mains=[path for path in paths if PurePosixPath(path).stem.casefold() in bases]
    if len(mains)!=1:return []
    main=mains[0];base=PurePosixPath(main).stem.casefold()
    # Same parent directory and extension only; don't blend independent model sets.
    candidates=[path for path in paths if PurePosixPath(path).parent==PurePosixPath(main).parent
                and PurePosixPath(path).suffix.casefold()==PurePosixPath(main).suffix.casefold()
                and PurePosixPath(path).stem.casefold() in {base+'_hair',base+'_clothes'}]
    return [main]+[path for path in sorted(candidates) if path!=main]


def model_label(path, preferred):
    stem=PurePosixPath(path).stem.casefold()
    part='Hair' if stem.endswith('_hair') else 'Clothes' if stem.endswith('_clothes') else 'Model'
    if path in preferred:
        return 'Main '+('body' if part=='Model' else part.lower())
    if '_costumeshop_' in stem:return 'Costume shop — '+part.lower()
    return 'Other variant — '+part.lower()
