"""Opt-in ANIM hierarchy for a full, name-identical source-pose model.

No source bone index changes, retargeting, or inverse bind rewriting.
Only ancestor detachment is supported; arbitrary hierarchy changes fail.
"""
from dataclasses import replace
import numpy as np
from .mmb24 import require
from .rig import source_globals
from .action_plan import default_trs

def animation_hierarchy(bones, clip):
    names=[b.name for b in bones]
    require(len(set(names))==len(names) and len(set(clip.names))==len(clip.names)
            and set(names)==set(clip.names),'Hierarchy override requires the exact full model bone set')
    require(len(clip.parents)==len(clip.names) and all(-1<=p<i for i,p in enumerate(clip.parents)),
            'Invalid animation hierarchy')
    lookup={n:i for i,n in enumerate(names)}
    src={n:i for i,n in enumerate(clip.names)}
    globals_=np.asarray(source_globals(bones),dtype=float)
    changed=[];out=[]
    for i,b in enumerate(bones):
        p=clip.parents[src[b.name]]
        parent=-1 if p<0 else lookup[clip.names[p]]
        if parent==b.parent:
            out.append(b);continue
        # The target parent must be an existing ancestor. Never merge roots,
        # change root identity, or introduce arbitrary reparenting.
        require(parent>=0 and b.parent>=0,'Hierarchy override cannot change roots')
        ancestor=b.parent
        while ancestor>=0 and ancestor!=parent:ancestor=bones[ancestor].parent
        require(ancestor==parent,'Hierarchy override only supports detaching to an existing ancestor: '+b.name)
        local=np.linalg.solve(globals_[parent],globals_[i])
        raw=tuple(local.T.reshape(-1))
        default_trs(raw) # reject non-TRS or singular reference locals
        out.append(replace(b,parent=parent,matrix=raw))
        changed.append({'bone':b.name,'old_parent':bones[b.parent].name,'new_parent':bones[parent].name})
    actual=np.asarray(source_globals(out))
    error=float(np.max(np.abs(actual-globals_)))
    require(error<1e-8,'Hierarchy override changed source reference globals')
    return out,{'changed_parents':changed,'max_reference_global_error':error}
