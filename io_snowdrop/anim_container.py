"""Observed ANIM22/23 ACL envelopes and conservative source-rig binding.

Track-bank selectors and opaque suffix are retained; ACL samples are not decoded.
"""
from dataclasses import dataclass
import math
import struct
from .mmb24 import require, FormatError


@dataclass(frozen=True)
class Clip:
    version: int
    rate: float
    duration: float
    frames: int
    allocation_hint: int
    opaque: int
    types: tuple
    parents: tuple
    names: tuple
    indices: tuple
    acl: bytes
    suffix: bytes
    codecs: tuple = (2,5,2)
    raw_banks: tuple = ()
    raw_counts: tuple = ()


def parse(data):
    data=memoryview(data); pos=0
    def take(n):
        nonlocal pos
        require(0<=n<=len(data)-pos,'truncated ANIM at 0x%x'%pos)
        v=data[pos:pos+n];pos+=n;return v
    def read(fmt):return struct.unpack('<'+fmt,take(struct.calcsize('<'+fmt)))
    def tag(expected):require(bytes(take(4))==expected,'expected %r at 0x%x'%(expected,pos-4))
    tag(b'ANIM')
    ver,rate,duration,frames,alloc,t,r,s,n,opaque=read('Iff7I')
    require(ver in (22,23) and 0<n<=65535 and 0<frames<=1000000 and math.isfinite(rate) and rate>0 and math.isfinite(duration) and duration>=0,'unsupported ANIM header')
    codecs=(t,r,s)
    require(codecs in ((2,5,2),(0,0,0),(3,6,3)),'unsupported ANIM channel codecs')
    raw_counts=read('6I') if codecs==(0,0,0) else ()
    tag(b'TYPE');types=tuple(take(n));tag(b'PRNT');parents=read(f'{n}h')
    require(all(-1<=p<i for i,p in enumerate(parents)),'invalid ANIM parent ordering')
    indices=[];raw_banks=();acl=b''
    if raw_counts:
        # Animated T count is the outer header's final word. R/S counts
        # precede constant T/R/S counts and the name byte length.
        animated_counts=(opaque,*raw_counts[:2]);constant_counts=raw_counts[2:5]
        require(all(c<=n for c in (*animated_counts,*constant_counts)),'raw ANIM bank count exceeds bone count')
        constants=[];animated=[]
        for k,count,width in zip((b'DTRA',b'DROT',b'DSCA'),constant_counts,(3,4,3)):
            tag(k);constants.append(bytes(take(count*width*4)))
        for c,(k,d,width) in enumerate(zip((b'TRAI',b'ROTI',b'SCAI'),(b'TRAD',b'ROTD',b'SCAD'),(3,4,3))):
            tag(k);row=read(f'{n}H');indices.append(row)
            for bank,count in enumerate((animated_counts[c],constant_counts[c])):
                values=sorted(x&0x7fff for x in row if x!=65535 and x>>15==bank)
                require(values==list(range(count)),'invalid raw ANIM track bank '+str(k))
            tag(d);animated.append(bytes(take(animated_counts[c]*frames*width*4)))
        raw_banks=(tuple(constants),tuple(animated))
    else:
        for k in (b'TRAI',b'ROTI',b'SCAI'):
            tag(k);row=read(f'{n}H')
            for bank in (0,1):
                values=sorted(x&0x7fff for x in row if x!=65535 and x>>15==bank)
                require(values==list(range(len(values))),'invalid ANIM track bank '+str(k))
            indices.append(row)
        size,=read('I');acl=bytes(take(size))
        magic,version=(0xac10ac10,5) if codecs==(2,5,2) else (0xac11ac11,10)
        require(size>=16 and struct.unpack_from('<I',acl)[0]==size and struct.unpack_from('<I',acl,8)[0]==magic and struct.unpack_from('<H',acl,12)[0]==version,'unsupported ACL envelope')
        if codecs==(3,6,3):
            require(size>=28 and acl[15]==12 and struct.unpack_from('<IIf',acl,16)==(n,frames,rate),'ACL10/ANIM dimensions disagree')
    tag(b'NAME');names=[];name_start=pos
    for _ in range(n):
        start=pos
        while bytes(take(1))!=b'\0':require(pos-start<4096,'ANIM name too long')
        try:name=bytes(data[start:pos-1]).decode('utf-8')
        except UnicodeDecodeError as exc:raise FormatError('invalid ANIM name encoding') from exc
        require(bool(name),'empty ANIM bone name');names.append(name)
    require(len(set(names))==n,'duplicate ANIM bone name')
    if raw_counts:require(pos-name_start==raw_counts[-1],'raw ANIM name size mismatch')
    start=pos;tag(b'PART')
    return Clip(ver,rate,duration,frames,alloc,opaque,types,parents,tuple(names),tuple(indices),acl,bytes(data[start:]),codecs,raw_banks,raw_counts)


@dataclass(frozen=True)
class Binding:
    source_to_target: tuple
    missing_target: tuple
    extra_source: tuple
    parent_conflicts: tuple
    identity_wrappers: tuple = ()

    @property
    def compatible(self):return not self.extra_source and not self.parent_conflicts


def inspect_binding(clip,bones):
    """Map exact names; validate parent identities, not numeric array positions."""
    names=[b.name for b in bones];lookup={name:i for i,name in enumerate(names)}
    require(len(lookup)==len(names),'duplicate target bone name')
    require(all(-1<=b.parent<i for i,b in enumerate(bones)),'invalid target parent ordering')
    mapping=tuple(lookup.get(name) for name in clip.names)
    used={i for i in mapping if i is not None}
    missing=tuple(name for i,name in enumerate(names) if i not in used)
    extra=tuple(name for name,i in zip(clip.names,mapping) if i is None)
    conflicts=[]
    for i,j in enumerate(mapping):
        if j is None:continue
        sp=clip.parents[i];tp=bones[j].parent
        sn=None if sp<0 else clip.names[sp];tn=None if tp<0 else names[tp]
        if sn!=tn:conflicts.append((clip.names[i],sn,tn))
    return Binding(mapping,missing,extra,tuple(conflicts))


def animation_binding(clip,bones,acl=None):
    """Permit only absent, identity-only ancestors of mapped target roots.

    Extra branches, changed internal parents, and animated/nonidentity wrappers
    remain incompatible. Track indices always refer to the original clip.
    """
    binding=inspect_binding(clip,bones)
    if binding.compatible or not binding.extra_source:
        return binding
    mapping=binding.source_to_target
    wrappers={i for i,j in enumerate(mapping) if j is None}
    used=set()
    for i,j in enumerate(mapping):
        if j is None:continue
        p=clip.parents[i]
        target_parent=bones[j].parent
        if target_parent<0:
            while p>=0 and p in wrappers:
                used.add(p);p=clip.parents[p]
            if p>=0:return binding
        elif p<0 or mapping[p]!=target_parent:
            return binding
    if used!=wrappers:return binding
    if acl is None:
        from .acl5 import open_clip
        acl=open_clip(clip)
    require((acl.bones,acl.frames,acl.rate)==(len(clip.names),clip.frames,clip.rate),
            'ACL/ANIM dimensions disagree')
    if any(tuple(acl.states[3*i:3*i+3])!=(0,0,0) for i in wrappers):
        return binding
    return Binding(mapping,binding.missing_target,(),(),tuple(clip.names[i] for i in sorted(wrappers)))


def bind_locals(clip,bones,locals_,default_locals):
    """Map already-decoded local transforms, retaining defaults for absent tracks.

    No implicit reparenting or retargeting; ACL sample interpretation is separate.
    """
    binding=inspect_binding(clip,bones)
    require(binding.compatible,'incompatible animation skeleton')
    require(len(locals_)==len(clip.names) and len(default_locals)==len(bones),'animation local count mismatch')
    result=list(default_locals)
    for target,local in zip(binding.source_to_target,locals_):result[target]=local
    return result
