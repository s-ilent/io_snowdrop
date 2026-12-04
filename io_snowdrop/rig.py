"""Build rigid Blender rest frames from the exact source bind pivots.
Source affine matrices are retained; scale/shear is not a Blender rest property.
"""
import math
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


def rest_frames(bones,meshes):
    globals_=[]; binds={}
    for i,b in enumerate(bones):
        require(-1<=b.parent<i,'invalid bone parent'); m=rows(b.matrix)
        globals_.append(m if b.parent<0 else mul(globals_[b.parent],m))
    for mesh in meshes:
        for raw,i in mesh.palette:
            require(0<=i<len(bones),'palette index outside skeleton'); b=rows(raw)
            if i in binds: require(difference(b,binds[i])<1e-5,'inconsistent bind matrices for '+bones[i].name)
            else: binds[i]=b
    exact=[affine_inverse(binds[i]) if i in binds else g for i,g in enumerate(globals_)]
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
