"""Explicit compatible-skeleton assembly without changing file-local source records."""
from dataclasses import replace
import math
import struct
from .mmb24 import require

# Only roundoff-scale differences, not an approximate pose/retargeting policy.
ROUND_OFF = 1e-10


def _close(a, b):
    return len(a) == len(b) and all(math.isfinite(x) and math.isfinite(y) and
                                    abs(x-y) <= ROUND_OFF for x,y in zip(a,b))


def merge_compatible(decoded):
    """Use one selected superset skeleton; remap only conversion meshes by name.

    Keep a strict subset/superset contract, unique names and equal parent names.
    Original skeletons, auxiliary indices, matrices and geometry are untouched.
    Return canonical bones, remapped decoded tuples, chosen auxiliary matrices,
    and an explicit mapping/provenance report. No retargeting or pose blending.
    """
    require(bool(decoded), 'no model selected')
    anchor = max(range(len(decoded)), key=lambda i: len(decoded[i][1]))
    bones = decoded[anchor][1]
    def names(bs):
        result = {b.name:i for i,b in enumerate(bs)}
        require(len(result)==len(bs) and all(result), 'compatible merge requires unique nonempty bone names')
        require(all(-1<=b.parent<i for i,b in enumerate(bs)), 'invalid merge hierarchy')
        return result
    canonical = names(bones)
    roots = {b.name for b in bones if b.parent<0}
    auxiliary = {}; auxiliary_owner = {}; maps = {}; remapped = []; max_local_delta=0.; max_aux_delta=0.
    # Anchor wins for roundoff-equivalent auxiliary data, independent of traversal order.
    for fi in [anchor]+[i for i in range(len(decoded)) if i!=anchor]:
        path,bs,aux,meshes = decoded[fi]; local = names(bs)
        require(set(local).issubset(canonical) and {b.name for b in bs if b.parent<0}.issubset(roots),
                'no compatible superset skeleton for '+str(path))
        mapping = [canonical[b.name] for b in bs]; maps[fi] = mapping
        require(len(aux)%48==0 and sorted(b.auxiliary_index for b in bs if b.auxiliary_index!=65535)==list(range(len(aux)//48)),
                'invalid auxiliary mapping in '+str(path))
        for i,b in enumerate(bs):
            j=mapping[i];c=bones[j]
            require((-1 if b.parent<0 else mapping[b.parent])==c.parent,
                    'incompatible parent for '+b.name+' in '+str(path))
            require(_close(b.matrix,c.matrix), 'incompatible local transform for '+b.name+' in '+str(path))
            max_local_delta=max(max_local_delta,max(abs(x-y) for x,y in zip(b.matrix,c.matrix)))
            if b.auxiliary_index==65535:continue
            raw=struct.unpack_from('<12f',aux,b.auxiliary_index*48)
            require(all(map(math.isfinite,raw)), 'nonfinite auxiliary transform')
            if j in auxiliary:
                old=auxiliary[j]
                require(_close(raw,old), 'incompatible auxiliary transform for '+b.name+' in '+str(path))
                max_aux_delta=max(max_aux_delta,max(abs(x-y) for x,y in zip(raw,old)))
            else:
                auxiliary[j]=raw;auxiliary_owner[j]=str(path)
    for fi,(path,bs,aux,meshes) in enumerate(decoded):
        mapping=maps[fi];converted=[]
        for mesh in meshes:
            require(all(0<=i<len(mapping) for _,i in mesh.palette) and
                    all(0<=i<len(mapping) for row in mesh.weights for i,_ in row), 'invalid file-local bone reference')
            converted.append(replace(mesh,palette=tuple((raw,mapping[i]) for raw,i in mesh.palette),
                                     weights=[tuple(sorted((mapping[i],w) for i,w in row)) for row in mesh.weights]))
        remapped.append((path,bs,aux,converted))
    aux_matrices={i:tuple(tuple(raw[j*3+k] for j in range(4)) for k in range(3))+((0,0,0,1),)
                  for i,raw in auxiliary.items()}
    report={'schema':'snowdrop.skeleton_merge/1','anchor':str(decoded[anchor][0]),'roundoff_tolerance':ROUND_OFF,
            'max_local_delta':max_local_delta,'max_auxiliary_delta':max_aux_delta,
            'files':[{'path':str(row[0]),'file_to_canonical':maps[i]} for i,row in enumerate(decoded)],
            'auxiliary_sources':{str(i):path for i,path in auxiliary_owner.items()}}
    return bones,remapped,aux_matrices,report
