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


def _deformation_dependencies(bones, meshes):
    """Palette/weight controls and every ancestor can affect selected geometry."""
    active = {i for mesh in meshes for _,i in mesh.palette}
    active.update(i for mesh in meshes for row in mesh.weights for i,w in row if w != 0)
    require(all(0<=i<len(bones) for i in active), 'invalid file-local bone reference')
    for i in sorted(active, reverse=True):
        p = bones[i].parent
        while p >= 0:
            active.add(p)
            p = bones[p].parent
    return active


def _union_bones(decoded, file_names, order):
    """Append missing branches in stable parent-before-child order.

    Explicitly selected components must form a connected overlap graph via
    non-root bones. A shared generic root alone is insufficient evidence.
    Do not attach independent rigs or reparent any bone.
    """
    anchor=order[0]
    root_names=[{b.name for b in row[1] if b.parent<0} for row in decoded]
    nonroots=[set(names)-roots for names,roots in zip(file_names,root_names)]
    reached={anchor}
    while True:
        shared=set().union(*(nonroots[i] for i in reached))
        expanded=reached|{i for i in order if nonroots[i]&shared}
        if expanded==reached:break
        reached=expanded
    require(len(reached)==len(decoded),
            'skeleton union requires connected shared non-root controls; import unrelated rigs separately')
    bones=list(decoded[anchor][1]);canonical=dict(file_names[anchor])
    for fi in order[1:]:
        for b in decoded[fi][1]:
            if b.name in canonical:continue
            require(b.parent>=0,'skeleton union cannot introduce an independent root: '+b.name)
            parent=decoded[fi][1][b.parent].name
            require(parent in canonical,'missing union parent: '+parent)
            canonical[b.name]=len(bones)
            # The auxiliary index is file-local; the canonical auxiliary map
            # is returned separately and the original record remains untouched.
            bones.append(replace(b,parent=canonical[parent],auxiliary_index=65535))
    return bones,canonical


def merge_compatible(decoded, *, allow_unused_pose_differences=False, allow_union=False):
    """Use one selected superset skeleton; remap only conversion meshes by name.

    By default keep a strict subset/superset contract. Explicit allow_union
    permits a connected union of compatible branches. Require unique names
    and equal parent names.
    Original skeletons, auxiliary indices, matrices and geometry are untouched.
    Return canonical bones, remapped decoded tuples, chosen auxiliary matrices,
    and an explicit mapping/provenance report. No retargeting or pose blending.
    With allow_unused_pose_differences, conflicting locals are permitted only
    when every geometry-dependent owner agrees and at least one such owner
    exists. A disagreement on an ancestor is a real deformation conflict.
    """
    require(bool(decoded), 'no model selected')
    def names(bs):
        result = {b.name:i for i,b in enumerate(bs)}
        require(len(result)==len(bs) and all(result), 'compatible merge requires unique nonempty bone names')
        require(all(-1<=b.parent<i for i,b in enumerate(bs)), 'invalid merge hierarchy')
        return result
    file_names = [names(row[1]) for row in decoded]
    dependencies = [_deformation_dependencies(row[1],row[3]) for row in decoded]
    if allow_unused_pose_differences or allow_union:
        # Equal-sized candidate skeletons: prefer the broader geometry owner,
        # then a stable path order, not file-picker ordering.
        anchor = min(range(len(decoded)), key=lambda i: (-len(decoded[i][1]),
                     -len(dependencies[i]), str(decoded[i][0])))
    else:
        anchor = max(range(len(decoded)), key=lambda i: len(decoded[i][1]))
    order=[anchor]+sorted((i for i in range(len(decoded)) if i!=anchor),key=lambda i:str(decoded[i][0]))
    bones = list(decoded[anchor][1])
    canonical = dict(file_names[anchor])
    union_needed=any(not set(local).issubset(canonical) for local in file_names)
    if union_needed and allow_union:
        require(len({str(row[0]) for row in decoded})==len(decoded),'duplicate component path')
        bones,canonical=_union_bones(decoded,file_names,order)
    roots = {b.name for b in bones if b.parent<0}
    auxiliary = {}; auxiliary_owner = {}; maps = {}; remapped = []; max_local_delta=0.; max_aux_delta=0.
    # Anchor wins for roundoff-equivalent auxiliary data, independent of traversal order.
    for fi in order:
        path,bs,aux,meshes = decoded[fi]; local = file_names[fi]
        require(set(local).issubset(canonical) and {b.name for b in bs if b.parent<0}.issubset(roots),
                'no compatible superset skeleton for '+str(path))
        mapping = [canonical[b.name] for b in bs]; maps[fi] = mapping
        require(len(aux)%48==0 and sorted(b.auxiliary_index for b in bs if b.auxiliary_index!=65535)==list(range(len(aux)//48)),
                'invalid auxiliary mapping in '+str(path))
        for i,b in enumerate(bs):
            j=mapping[i];c=bones[j]
            require((-1 if b.parent<0 else mapping[b.parent])==c.parent,
                    'incompatible parent for '+b.name+' in '+str(path))
            if not allow_unused_pose_differences:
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
    pose_resolutions = []
    if allow_unused_pose_differences:
        for j,c in enumerate(bones):
            records = [(fi, lookup[c.name]) for fi,lookup in enumerate(file_names) if c.name in lookup]
            if all(_close(decoded[fi][1][i].matrix,c.matrix) for fi,i in records):
                continue
            owners = [(fi,i) for fi,i in records if i in dependencies[fi]]
            require(bool(owners), 'no geometry-dependent owner for conflicting local transform: '+c.name)
            owner,oi = min(owners,key=lambda row: (row[0]!=anchor,str(decoded[row[0]][0])))
            chosen = decoded[owner][1][oi].matrix
            require(all(_close(decoded[fi][1][i].matrix,chosen) for fi,i in owners),
                    'incompatible geometry-dependent local transform for '+c.name)
            bones[j] = replace(c,matrix=chosen)
            pose_resolutions.append({'bone':c.name,'owner':str(decoded[owner][0]),
                'geometry_dependent_files':[str(decoded[fi][0]) for fi,_ in owners],
                'unused_conflicts':[{'path':str(decoded[fi][0]),
                    'max_local_delta':max(abs(x-y) for x,y in zip(decoded[fi][1][i].matrix,chosen))}
                    for fi,i in records if not _close(decoded[fi][1][i].matrix,chosen)]})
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
    added=[{'bone':b.name,'parent':bones[b.parent].name if b.parent>=0 else None,
            'sources':[str(decoded[fi][0]) for fi in order if b.name in file_names[fi]]}
           for b in bones[len(decoded[anchor][1]):]]
    report={'schema':'snowdrop.skeleton_merge/1','anchor':str(decoded[anchor][0]),'roundoff_tolerance':ROUND_OFF,
            'mode':'union' if added else 'superset','added_bones':added,'canonical_bone_count':len(bones),
            'max_local_delta':max_local_delta,'max_auxiliary_delta':max_aux_delta,
            'files':[{'path':str(row[0]),'file_to_canonical':maps[i]} for i,row in enumerate(decoded)],
            'auxiliary_sources':{str(i):path for i,path in auxiliary_owner.items()},
            'unused_pose_resolutions':pose_resolutions}
    return bones,remapped,aux_matrices,report
