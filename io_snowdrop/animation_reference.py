"""Lazy, conservative animation reference selection shared by import entry points."""
from pathlib import Path, PurePosixPath
import re
from .anim_container import animation_binding
from .mmb24 import require, headers


def character_family(paths):
    families=set()
    for path in paths:
        stem=PurePosixPath(str(path).replace('\\','/')).stem
        match=re.match(r'^chr_(?:her_)?(.+?)_[0-9]+(?:_|$)',stem,re.IGNORECASE)
        if match:
            families.add(match.group(1).casefold())
    return next(iter(families)) if len(families)==1 else ''


def local_reference(paths, clip_path):
    """Check conventional adjacent extracted paths only; never scan a drive."""
    family=character_family(paths)
    if not family:return None
    folder=f'chr_{family}_01'
    filename=folder+'_rig_realtime.mmb'
    candidates={Path(clip_path).parent/filename}
    for raw in paths:
        path=Path(raw)
        candidates.add(path.parent/filename)
        for parent in path.parents:
            if re.fullmatch(r'chr_(?:her_)?'+re.escape(family)+r'_[0-9]+',parent.name,re.IGNORECASE):
                candidates.add(parent.parent/folder/'rig'/filename)
                break
    found={p.resolve() for p in candidates if p.is_file()}
    require(len(found)<=1,'Multiple local reference MMBs found; choose the reference file explicitly')
    if not found:return None
    path=next(iter(found))
    return str(path),path.read_bytes()


def choose_reference(clip, bones, resolve):
    """Direct binding wins; consult the reference provider only on a mismatch."""
    binding=animation_binding(clip,bones)
    if binding.compatible:return None,None
    require(not binding.parent_conflicts,'Incompatible animation hierarchy: shared bone parent conflicts. For a full-skeleton ancestor-detached clip, reimport the model with Animation hierarchy override (ANIM) set to this clip. Reference projection cannot repair parent conflicts.')
    reference=resolve() if resolve is not None else None
    require(reference is not None,'Animation requires a compatible base reference MMB; choose the optional reference override')
    reference_bones,_,_=headers(reference[1])
    # The planner performs the full reference and target-local compatibility gate.
    return reference,reference_bones
