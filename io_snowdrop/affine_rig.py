"""Plan a source-pose control hierarchy and exact per-palette deform chains.

Blender ships NumPy. The plan is independent of bpy and uses row-major matrices.
All dynamic controls are TRS; constant affine bind corrections can require two
TRS factors. The native adapter must use full parent-scale inheritance.
"""
from dataclasses import dataclass
import numpy as np
from .mmb24 import require

TOL = 2e-6


@dataclass
class Node:
    name: str
    parent: int
    rest: np.ndarray
    basis: np.ndarray
    deform: bool
    source_index: int


def matrix(raw):
    m=np.asarray(raw,dtype=np.float64).reshape(4,4).T
    require(np.isfinite(m).all() and np.max(np.abs(m[3]-[0,0,0,1]))<1e-4,'nonaffine source matrix')
    m=m.copy();m[3]=[0,0,0,1]
    return m


def frame(m):
    """Proper rigid frame at the affine pivot, including reflected inputs."""
    u,_,v=np.linalg.svd(m[:3,:3]);u[:,-1]*=np.linalg.det(u@v)
    r=np.eye(4);r[:3,:3]=u@v;r[:3,3]=m[:3,3]
    return r


def trs_error(m):
    a=m[:3,:3];length=np.linalg.norm(a,axis=0)
    require(np.min(length)>0,'singular TRS transform')
    n=a/length
    return float(np.max(np.abs(n.T@n-np.eye(3))))


def factors(m):
    """A B = m, each factor has perpendicular linear columns (signed TRS)."""
    if trs_error(m)<=TOL:return (m,)
    u,s,v=np.linalg.svd(m[:3,:3])
    require(np.min(s)>0,'singular affine correction')
    # Keep rotation factors proper; signed scales encode reflections.
    if np.linalg.det(u)<0:u[:,-1]*=-1;s[-1]*=-1
    if np.linalg.det(v)<0:v[-1,:]*=-1;s[-1]*=-1
    a=np.eye(4);b=np.eye(4);a[:3,:3]=u*s;a[:3,3]=m[:3,3];b[:3,:3]=v
    return a,b


def build_plan(bones,meshes,names):
    """Return nodes, one bone-index -> deform-node map per mesh, source globals.

    Dynamic controls have source-global rigid rests. Every distinct palette bind
    gets its own deform chain; exact duplicates share chains across meshes.
    """
    require(len(names)==len(bones) and len(set(names))==len(names),'invalid control names')
    nodes=[];globals_=[];used=set(names);cache={};maps=[]
    for i,(bone,name) in enumerate(zip(bones,names)):
        p=bone.parent;require(-1<=p<i,'invalid hierarchy')
        local=matrix(bone.matrix);g=local if p<0 else globals_[p]@local
        r=frame(g);basis=np.linalg.inv(r)@(local if p<0 else nodes[p].rest@local)
        require(trs_error(basis)<=TOL,'source control requires shear: '+name)
        nodes.append(Node(name,p,r,basis,False,i));globals_.append(g)
    def unique():
        j=len(nodes);name=f'SD_deform_{j:05d}'
        while name in used:name+='x'
        used.add(name);return name
    for mesh in meshes:
        mapping={}
        for raw,i in mesh.palette:
            require(0<=i<len(bones),'palette index outside skeleton')
            key=(i,tuple(raw))
            if key not in cache:
                ib=matrix(raw);rest=frame(np.linalg.inv(ib))
                correction=np.linalg.inv(rest)@nodes[i].rest@ib@rest
                chain=factors(correction);parent=i
                for j,basis in enumerate(chain):
                    nodes.append(Node(unique(),parent,rest,basis,j==len(chain)-1,i));parent=len(nodes)-1
                cache[key]=parent
            target=cache[key]
            require(i not in mapping or mapping[i]==target,'conflicting inverse binds within mesh '+mesh.name)
            mapping[i]=target
        maps.append(mapping)
    return nodes,maps,globals_


def evaluate(nodes, bases=None):
    """Blender FULL-inheritance pose relation and armature skin matrices."""
    poses=[];skin=[]
    for i,n in enumerate(nodes):
        b=n.basis if bases is None else bases[i]
        p=n.rest@b if n.parent<0 else poses[n.parent]@np.linalg.inv(nodes[n.parent].rest)@n.rest@b
        poses.append(p);skin.append(p@np.linalg.inv(n.rest))
    return poses,skin
