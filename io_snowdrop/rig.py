"""Build rigid Blender rest frames from the exact source bind pivots.
Source affine matrices are retained; scale/shear is not a Blender rest property.
"""
import math
import struct
from .mmb24 import require


def rows(raw):
    m=tuple(tuple(raw[j*4+i] for j in range(4)) for i in range(4))
    require(max(abs(x-y) for x,y in zip(m[3],(0,0,0,1)))<1e-4,'nonaffine matrix')
    return m


def mul(a,b): return tuple(tuple(sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)) for i in range(4))
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(a):
    n=math.sqrt(dot(a,a)); require(n>1e-10,'degenerate basis'); return tuple(x/n for x in a)
def affine_inverse(m):
    a,b,c=[r[:3] for r in m[:3]]; det=dot(a,cross(b,c)); require(abs(det)>1e-10,'singular bind')
    basis=tuple(zip(cross(b,c),cross(c,a),cross(a,b))); t=tuple(m[i][3] for i in range(3))
    return tuple(tuple(x/det for x in row)+(-dot(row,t)/det,) for row in basis)+((0,0,0,1),)
def difference(a,b): return max(abs(x-y) for r,s in zip(a,b) for x,y in zip(r,s))

def rigid(m):
    x,y,z=tuple(zip(*(r[:3] for r in m[:3])))
    u=unit(x); v=unit(tuple(a-dot(y,u)*b for a,b in zip(y,u))); w=cross(u,v)
    require(dot(w,z)>0,'reflected rest frame')
    return tuple(tuple(row)+(m[i][3],) for i,row in enumerate(zip(u,v,w)))+((0,0,0,1),)


def source_globals(bones, locals_=None):
    """Exact affine hierarchy; optional row-major local matrices for animation."""
    require(locals_ is None or len(locals_)==len(bones),'local transform count mismatch')
    globals_=[]
    for i,b in enumerate(bones):
        require(-1<=b.parent<i,'invalid bone parent')
        m=rows(b.matrix) if locals_ is None else locals_[i]
        globals_.append(m if b.parent<0 else mul(globals_[b.parent],m))
    return globals_


def auxiliary_inverse_binds(bones, auxiliary):
    """Column-major affine 3x4 inverse reference transforms, indexed per file."""
    require(len(auxiliary)%48==0,'invalid auxiliary table size')
    indices=sorted(b.auxiliary_index for b in bones if b.auxiliary_index!=65535)
    require(indices==list(range(len(auxiliary)//48)),'invalid auxiliary mapping')
    result={}
    for i,b in enumerate(bones):
        if b.auxiliary_index==65535:continue
        values=struct.unpack_from('<12f',auxiliary,b.auxiliary_index*48)
        require(all(map(math.isfinite,values)),'nonfinite auxiliary matrix')
        result[i]=tuple(tuple(values[j*3+k] for j in range(4)) for k in range(3))+((0,0,0,1),)
    return result


def inverse_reference(m):
    # Normalize the linear block before determinant testing: legitimate uniformly
    # tiny scale transforms occur in unused Teensie 04 prop bones.
    scale=max(abs(m[i][j]) for i in range(3) for j in range(3))
    require(math.isfinite(scale) and scale>0,'singular auxiliary matrix')
    normalized=tuple(tuple(v/scale for v in row) for row in m[:3])+((0,0,0,1),)
    inv=affine_inverse(normalized)
    return tuple(tuple(v/scale for v in row[:3])+(row[3],) for row in inv[:3])+((0,0,0,1),)


def rest_frames(bones,meshes, *, auxiliary=None):
    globals_=source_globals(bones); binds={}
    for mesh in meshes:
        for raw,i in mesh.palette:
            require(0<=i<len(bones),'palette index outside skeleton'); b=rows(raw)
            if i in binds: require(difference(b,binds[i])<1e-5,'inconsistent bind matrices for '+bones[i].name)
            else: binds[i]=b
    # Palette binds are authoritative for the actual selected geometry. Auxiliary
    # entries from other parts can differ and must never override them.
    auxiliary={} if auxiliary is None else auxiliary
    exact=[affine_inverse(binds[i]) if i in binds else
           inverse_reference(auxiliary[i]) if i in auxiliary else g
           for i,g in enumerate(globals_)]
    return [rigid(m) for m in exact],exact,globals_,binds


def names_for(bones):
    names=[]; used=set()
    for i,b in enumerate(bones):
        name=b.name or f'Bone_{i}'; base=name.encode()[:63].decode('utf-8','ignore'); name=base; j=0
        while name in used:
            s=f'_{i}_{j}'; name=base.encode()[:63-len(s)].decode('utf-8','ignore')+s; j+=1
        used.add(name); names.append(name)
    return names


def shared_skeleton(decoded):
    """Check the common skeleton independently of file-local auxiliary indices.

    Overlapping auxiliary records must agree byte-for-byte; preserve the original
    file-local mappings rather than interpreting their currently unknown purpose.
    """
    require(bool(decoded),'no model selected')
    bones=decoded[0][1]
    signature=[(b.name,b.parent,b.matrix) for b in bones]
    records={}
    for path,other,aux,_ in decoded:
        require([(b.name,b.parent,b.matrix) for b in other]==signature,
                'selected files have different skeletons: '+str(path))
        for i,b in enumerate(other):
            j=b.auxiliary_index
            if j==65535: continue
            require(0<=j and (j+1)*48<=len(aux),'invalid auxiliary index')
            record=aux[j*48:(j+1)*48]
            require(i not in records or records[i]==record,
                    'conflicting auxiliary transforms for '+b.name)
            records[i]=record
    return bones


def merged_auxiliary(decoded):
    """Common auxiliary entries have already passed shared_skeleton's byte check."""
    shared_skeleton(decoded)
    result={}
    for _,bones,aux,_ in decoded:
        result.update(auxiliary_inverse_binds(bones,aux))
    return result


def skin_matrices(mesh, globals_):
    """Source skin matrices using each mesh's own inverse binds (never rigidized)."""
    matrices={}
    for raw,i in mesh.palette:
        require(0<=i<len(globals_),'palette index outside skeleton')
        matrix=mul(globals_[i],rows(raw))
        require(i not in matrices or difference(matrices[i],matrix)<1e-5,'conflicting inverse binds within mesh')
        matrices[i]=matrix
    return matrices


def skin_positions(mesh, globals_, morph_weights=None):
    """Evaluate affine linear-blend skinning, optionally after inline position morphs.

    This is a reference evaluator, not a claim about runtime corrective drivers.
    Returns source-space positions without altering mesh or skeleton data.
    """
    matrices=skin_matrices(mesh,globals_)
    morph_weights={} if morph_weights is None else morph_weights
    require(all(k in mesh.morphs and math.isfinite(w) for k,w in morph_weights.items()),'invalid morph weights')
    require(len(mesh.positions)==len(mesh.weights),'position/weight count mismatch')
    result=[]
    for vi,(p,weights) in enumerate(zip(mesh.positions,mesh.weights)):
        point=tuple(p[k]+sum(mesh.morphs[name][vi][k]*w for name,w in morph_weights.items()) for k in range(3))
        require(all(i in matrices for i,_ in weights),'weight outside mesh palette')
        if not mesh.palette:
            require(not weights,'unexpected static skin weights')
            result.append(point);continue
        result.append(tuple(sum(w*(sum(matrices[i][k][j]*point[j] for j in range(3))+matrices[i][k][3]) for i,w in weights) for k in range(3)))
    return result
