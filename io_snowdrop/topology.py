"""Conservative render-vertex seam reconstruction for Blender, not source decoding."""
from collections import Counter, defaultdict
from dataclasses import dataclass


@dataclass
class Topology:
    points: list  # output point -> original source vertex
    triangles: list  # original face order, remapped indices
    corners: list  # original source triangles, before axis/winding conversion
    joined_edges: int = 0
    diagnostic: str = ''


def reconstruct(mesh, *, enabled=True):
    """Join unambiguous opposing boundary edges with identical point data.

    UVs and tangents are corner data and deliberately not part of the key.
    No proximity weld, cross-section join, hard-normal smoothing or skin/morph
    averaging. Reject a proposed reconstruction if it would alter face validity
    or create nonmanifold edges. Preserve unreferenced points as well.
    """
    n=len(mesh.positions)
    original=Topology(list(range(n)),mesh.triangles,mesh.triangles)
    if not enabled:return original
    edges=defaultdict(list)
    for a,b,c in mesh.triangles:
        for u,v in ((a,b),(b,c),(c,a)):
            edges[min(u,v),max(u,v)].append((u,v))
    spatial=defaultdict(list)
    for rows in edges.values():
        # Include interior edges in the spatial ambiguity test: a boundary
        # must not be joined onto an already connected overlapping shell.
        u,v=rows[0];p,q=mesh.positions[u],mesh.positions[v]
        if p!=q:spatial[tuple(sorted((p,q)))].append(rows)
    parent=list(range(n))
    def root(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    def join(i,j):
        i,j=root(i),root(j)
        parent[max(i,j)]=min(i,j)
    colors=[c for c in [mesh.colors]+mesh.extra_colors if c]
    def equal(i,j):
        return (mesh.positions[i]==mesh.positions[j] and mesh.normals[i]==mesh.normals[j]
                and mesh.weights[i]==mesh.weights[j]
                and all(c[i]==c[j] for c in colors)
                and all(d[i]==d[j] for d in mesh.morphs.values()))
    joined=0
    for rows in spatial.values():
        if len(rows)!=2 or any(len(r)!=1 for r in rows):continue
        (u,v),(x,y)=rows[0][0],rows[1][0]
        if equal(u,y) and equal(v,x):
            join(u,y);join(v,x);joined+=1
    if not joined:return original
    points=sorted({root(i) for i in range(n)})
    lookup={i:j for j,i in enumerate(points)}
    remap=[lookup[root(i)] for i in range(n)]
    faces=[tuple(remap[i] for i in tri) for tri in mesh.triangles]
    # Do not introduce invalid faces or nonmanifold edges. Existing invalid
    # topology also causes a conservative fallback, never a destructive repair.
    if any(len(set(f))!=3 for f in faces) or len({tuple(sorted(f)) for f in faces})!=len(faces):
        original.diagnostic='Seam reconstruction skipped: degenerate or duplicate faces'
        return original
    counts=Counter(tuple(sorted(e)) for a,b,c in faces for e in ((a,b),(b,c),(c,a)))
    if any(v>2 for v in counts.values()):
        original.diagnostic='Seam reconstruction skipped: nonmanifold edges'
        return original
    return Topology(points,faces,mesh.triangles,joined)


def tangent_correction(normal, source, tangent, sign):
    """Source-to-generated tangent-plane rotation and parity, or None if invalid.

    Both tangent frames use the same transformed normal and Blender UV convention.
    The shader applies (c*x-p*s*y, s*x+p*c*y, z). This is a rest-mesh
    correction, not a replacement for Blender's deformed tangent generation.
    """
    import math
    from .rig import dot, cross
    def unit(v):
        length=math.sqrt(dot(v,v))
        return tuple(x/length for x in v) if length>1e-8 and math.isfinite(length) else None
    n=unit(normal)
    if n is None or abs(source[3])<.5 or abs(sign)<.5:return None
    def project(v):
        d=dot(v,n)
        return unit(tuple(x-d*y for x,y in zip(v,n)))
    a,b=project(source[:3]),project(tangent)
    if a is None or b is None:return None
    bitangent=tuple((1 if sign>0 else -1)*x for x in cross(n,b))
    c,s=dot(a,b),dot(a,bitangent)
    parity=1 if source[3]*sign>0 else -1
    return c,s,parity
