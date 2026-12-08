"""Source local samples -> affine control TRS channels, independent of bpy."""
import math
import numpy as np
from .mmb24 import require
from .acl5 import open_clip, local_matrix
from .anim_container import inspect_binding, animation_binding
from .affine_rig import matrix
from .coordinates import axis_matrix, axis_determinant


def rotation_quaternion(r):
    # Largest diagonal candidate avoids dividing by a small component.
    x,y,z,w=np.sqrt(np.maximum(0.,[1+r[0,0]-r[1,1]-r[2,2],1-r[0,0]+r[1,1]-r[2,2],1-r[0,0]-r[1,1]+r[2,2],1+np.trace(r)]))/2
    k=int(np.argmax([x,y,z,w]))
    if k==0:y=(r[0,1]+r[1,0])/(4*x);z=(r[0,2]+r[2,0])/(4*x);w=(r[2,1]-r[1,2])/(4*x)
    elif k==1:x=(r[0,1]+r[1,0])/(4*y);z=(r[1,2]+r[2,1])/(4*y);w=(r[0,2]-r[2,0])/(4*y)
    elif k==2:x=(r[0,2]+r[2,0])/(4*z);y=(r[1,2]+r[2,1])/(4*z);w=(r[1,0]-r[0,1])/(4*z)
    else:x=(r[2,1]-r[1,2])/(4*w);y=(r[0,2]-r[2,0])/(4*w);z=(r[1,0]-r[0,1])/(4*w)
    q=np.array([x,y,z,w]);return q/np.linalg.norm(q)


def default_trs(raw):
    m=matrix(raw);s=np.linalg.norm(m[:3,:3],axis=0)
    require(np.min(s)>0,'singular default local')
    r=m[:3,:3]/s
    require(np.max(np.abs(r.T@r-np.eye(3)))<2e-6,'default local requires shear')
    if np.linalg.det(r)<0:s[0]*=-1;r[:,0]*=-1
    return rotation_quaternion(r),m[:3,3],s


def costume_projection(clip, bones, reference_bones):
    """Project only exact shared names, parents and compatible reference locals.

    The explicit reference MMB must contain the clip hierarchy. Different leaf
    rest transforms stay at target defaults; differing parent transforms require
    actual retargeting and are rejected. No name aliases or implicit reparenting.
    """
    from types import SimpleNamespace
    reference = SimpleNamespace(names=tuple(b.name for b in reference_bones),
                                parents=tuple(b.parent for b in reference_bones))
    require(inspect_binding(clip,reference_bones).compatible,
            'clip does not bind to the selected reference model')
    comparison=inspect_binding(reference,bones)
    require(not comparison.parent_conflicts,'costume reference parent conflicts')
    parents={b.parent for b in bones if b.parent>=0}
    excluded=set()
    for i,j in enumerate(comparison.source_to_target):
        if j is None:continue
        if np.max(np.abs(matrix(reference_bones[i].matrix)-matrix(bones[j].matrix)))>1e-5:
            require(j not in parents,'costume reference differs at non-leaf bone: '+bones[j].name)
            excluded.add(j)
    binding=inspect_binding(clip,bones)
    require(not binding.parent_conflicts,'costume clip parent conflicts')
    mapping=tuple(j if j not in excluded else None for j in binding.source_to_target)
    require(any(j is not None for j in mapping),'no compatible shared animation bones')
    return mapping,tuple(bones[j].name for j in sorted(excluded))


class ActionPlan:
    def __init__(self,clip,bones,rests,raw_axes=False, *, legacy_axes=False, reference_bones=None):
        self.acl=open_clip(clip);self.binding=animation_binding(clip,bones,self.acl)
        self.excluded_reference=()
        if reference_bones is None:
            require(self.binding.compatible,'incompatible animation skeleton: '+str((self.binding.extra_source,self.binding.parent_conflicts)))
            mapping=self.binding.source_to_target
        else:
            mapping,self.excluded_reference=costume_projection(clip,bones,reference_bones)
        mapped=set(mapping)
        self.defaulted_target=tuple(b.name for i,b in enumerate(bones) if i not in mapped)
        require(len(rests)==len(bones),'rest count mismatch')
        self.defaults=[default_trs(b.matrix) for b in bones]
        self.lookup={j:i for i,j in enumerate(mapping) if j is not None}
        self.raw_axes=raw_axes;self.k=[]
        self.axis=np.array(axis_matrix(raw_axes,legacy_axes))
        self.det=axis_determinant(raw_axes,legacy_axes)
        for i,b in enumerate(bones):
            r=np.asarray(rests[i],dtype=float)
            require(r.shape==(4,4) and np.isfinite(r).all() and np.max(np.abs(r[3]-[0,0,0,1]))<1e-6 and np.max(np.abs(r[:3,:3].T@r[:3,:3]-np.eye(3)))<2e-6 and np.linalg.det(r[:3,:3])>0,'invalid control rest')
            k=np.linalg.inv(r)@(np.eye(4) if b.parent<0 else rests[b.parent]);self.k.append((k[:3,:3],k[:3,3],rotation_quaternion(k[:3,:3])))
        self.rot=np.array([k[0] for k in self.k]);self.offset=np.array([k[1] for k in self.k]);self.q=np.array([k[2] for k in self.k]);self.indices=np.array(list(self.lookup),dtype=int);self.source_indices=np.array(list(self.lookup.values()),dtype=int)
        self.default_q=np.array([x[0] for x in self.defaults]);self.default_t=np.array([x[1] for x in self.defaults]);self.default_s=np.array([x[2] for x in self.defaults])

    def sample(self,frame):
        """N x 10: location XYZ, quaternion WXYZ, scale XYZ in Blender axes."""
        samples=self.acl.sample(frame);q=self.default_q.copy();t=self.default_t.copy();s=self.default_s.copy()
        q[self.indices]=[samples[i][0] for i in self.source_indices];t[self.indices]=[samples[i][1] for i in self.source_indices];s[self.indices]=[samples[i][2] for i in self.source_indices]
        t=np.einsum('nij,nj->ni',self.rot,t)+self.offset
        a,b=self.q[:,:3],q[:,:3];aw,bw=self.q[:,3:],q[:,3:]
        v=aw*b+bw*a+np.cross(a,b);w=aw*bw-np.sum(a*b,axis=1,keepdims=True)
        if not self.raw_axes:
            t=t@self.axis.T
            # Quaternion vector components are axial vectors, not translations.
            v=self.det*(v@self.axis.T)
            s=s@np.abs(self.axis).T
        result=np.concatenate((t,w,v,s),axis=1)
        require(np.isfinite(result).all(),'nonfinite action channels')
        return result

    def bake(self,fps,start=1.):
        """Exact source sample times; hemisphere-continuous quaternion channels."""
        require(math.isfinite(fps) and fps>0 and math.isfinite(start),'invalid action timing')
        times=start+np.arange(self.acl.frames,dtype=float)*(fps/self.acl.rate)
        data=np.stack([self.sample(i) for i in range(self.acl.frames)])
        for i in range(1,len(data)):
            flip=np.sum(data[i-1,:,3:7]*data[i,:,3:7],axis=1)<0;data[i,flip,3:7]*=-1
        return times,data
