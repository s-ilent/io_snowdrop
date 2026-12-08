"""Scalar reference decoder for observed ACL v1.3.5 uniformly sampled clips.

Layout reference: nfrechette/acl v1.3.5 (MIT), compressed_clip.h,
track_types.h and decompression/decompress_data.h. Only the observed
variable drop-W rotation / variable vector formats are accepted.
"""
import math
import struct
from .mmb24 import require

BITS=(0,*range(3,20),32)


def hash32(data):
    h=2166136261
    for b in data:h=((h^b)*16777619)&0xffffffff
    return h


def bit_read(data,offset,n):
    require(0<=offset and offset+n<=len(data)*8,'ACL bit range outside data')
    start=offset//8;end=(offset+n+7)//8
    return (int.from_bytes(data[start:end],'big')>>(end*8-offset-n))&((1<<n)-1)


def quat(v):
    # Legacy ACL uses abs for quantization overshoot, not a zero clamp.
    w=math.sqrt(abs(1.-sum(x*x for x in v)))
    q=(*v,w);length=math.sqrt(sum(x*x for x in q))
    return tuple(x/length for x in q)


class ACL5:
    def __init__(self,data):
        require(len(data)>=48,'truncated ACL header')
        size,h,magic,ver,alg,pad=struct.unpack_from('<IIIHBB',data)
        require(size==len(data) and magic==0xac10ac10 and ver==5 and alg==0,'unsupported ACL header')
        require(hash32(data[8:])==h,'ACL hash mismatch')
        self.data=memoryview(data)[16:]
        (n,ns,r,t,s,cr,sr,hs,ds,pad,frames,rate,starts,segments,default,constant,values,ranges)=struct.unpack_from('<HH8BIf6H',self.data)
        require((r,t,s,cr,hs,ds)==(4,3,3,7,1,1) and sr in (0,7),'unsupported ACL formats')
        require(0<n and 0<ns<=frames and math.isfinite(rate) and rate>0,'invalid ACL dimensions')
        self.bones=n;self.frames=frames;self.rate=rate;self.segment_range=sr
        def span(at,size):
            require(0<=at<=len(self.data) and 0<=size<=len(self.data)-at,'ACL span outside data')
            return self.data[at:at+size]
        self.span=span
        if ns==1:
            require(starts==65535,'unexpected single segment start table');bounds=(0,frames)
        else:
            indices=struct.unpack(f'<{ns+1}I',span(starts,4*(ns+1)))
            require(indices[-1]==0xffffffff,'invalid ACL segment sentinel');bounds=(*indices[:-1],frames)
        require(bounds[0]==0 and all(a<b for a,b in zip(bounds,bounds[1:])),'invalid ACL segment starts')
        width=((3*n+31)//32)*4
        d=struct.unpack(f'<{width//4}I',span(default,width));k=struct.unpack(f'<{width//4}I',span(constant,width))
        self.states=[];self.values=[];self.ranges=[]
        for i in range(n*3):
            mask=1<<(31-i%32);is_default=bool(d[i//32]&mask);is_constant=bool(k[i//32]&mask)
            require(not is_default or is_constant,'ACL default not constant')
            state=0 if is_default else 1 if is_constant else 2
            self.states.append(state)
            if state==0:self.values.append((0.,0.,0.) if i%3!=2 else (1.,1.,1.))
            elif state==1:
                v=struct.unpack('<3f',span(values,12));values+=12;self.values.append(v)
                require(all(map(math.isfinite,v)),'nonfinite ACL constant')
            else:
                v=struct.unpack('<6f',span(ranges,24));ranges+=24;self.ranges.append(v);self.values.append(None)
                require(all(map(math.isfinite,v)) and min(v[3:])>=0,'invalid ACL clip range')
        count=len(self.ranges);self.segments=[]
        for j,(a,b) in enumerate(zip(bounds,bounds[1:])):
            bits,formats,seg_range,tracks=struct.unpack('<4I',span(segments+16*j,16))
            if not count:
                require(bits==0,'unexpected animated pose bits');self.segments.append((a,b,0,b'',(),()));continue
            rates=tuple(span(formats,count));require(all(x<len(BITS) for x in rates),'invalid ACL bit rate')
            require(sum(3*BITS[x] for x in rates)==bits,'ACL pose bit count mismatch')
            seg=span(seg_range,count*6) if sr else b''
            require(sr or all(rates),'constant segment without range table')
            payload=span(tracks,((b-a)*bits+7)//8) if bits else b''
            self.segments.append((a,b,bits,payload,rates,seg))

    def sample(self,frame):
        """Return one (rotation xyzw, translation xyz, scale xyz) tuple per bone."""
        require(isinstance(frame,int) and 0<=frame<self.frames,'ACL frame outside clip')
        a,b,bits,data,rates,seg=next(s for s in self.segments if s[0]<=frame<s[1])
        offset=(frame-a)*bits;j=0;result=[]
        for i,state in enumerate(self.states):
            v=self.values[i]
            if state==2:
                rate=rates[j];n=BITS[rate]
                if rate==0:v=tuple(x/65535 for x in struct.unpack_from('<3H',seg,j*6))
                elif n==32:
                    v=tuple(struct.unpack('>f',bit_read(data,offset+k*32,32).to_bytes(4,'big'))[0] for k in range(3))
                else:
                    v=tuple(bit_read(data,offset+k*n,n)/((1<<n)-1) for k in range(3))
                    if self.segment_range:
                        rr=seg[j*6:j*6+6];v=tuple((x*rr[k+3]+rr[k])/255 for k,x in enumerate(v))
                if n!=32:
                    cr=self.ranges[j];v=tuple(x*cr[k+3]+cr[k] for k,x in enumerate(v))
                offset+=3*n;j+=1
            require(all(map(math.isfinite,v)),'nonfinite ACL sample')
            if i%3==0:v=quat(v)
            result.append(v)
        require(offset==(frame-a+1)*bits,'ACL sample bit count mismatch')
        return tuple(tuple(result[i:i+3]) for i in range(0,len(result),3))


def local_matrix(rotation, translation, scale):
    """Row-major source local T @ R(xyzw) @ S; no axis conversion."""
    x,y,z,w=rotation; sx,sy,sz=scale; tx,ty,tz=translation
    return (((1-2*(y*y+z*z))*sx,2*(x*y-z*w)*sy,2*(x*z+y*w)*sz,tx),
            (2*(x*y+z*w)*sx,(1-2*(x*x+z*z))*sy,2*(y*z-x*w)*sz,ty),
            (2*(x*z-y*w)*sx,2*(y*z+x*w)*sy,(1-2*(x*x+y*y))*sz,tz),
            (0.,0.,0.,1.))


def open_clip(clip):
    """Validate ACL dimensions against the outer Snowdrop clip envelope."""
    if getattr(clip,'codecs',(2,5,2))==(0,0,0):
        from .raw_anim import RawSamples
        return RawSamples(clip)
    if getattr(clip,'codecs',(2,5,2))==(3,6,3):
        from .acl10 import ACL10
        acl=ACL10(clip.acl)
    else:
        require(getattr(clip,'codecs',(2,5,2))==(2,5,2),'unsupported sample codec')
        acl=ACL5(clip.acl)
    require((acl.bones,acl.frames,acl.rate)==(len(clip.names),clip.frames,clip.rate),
            'ACL/ANIM dimensions disagree')
    return acl


def bound_locals(clip, acl, frame, bones, default_locals):
    """Evaluate integer sample and map only hierarchy-compatible source locals."""
    from .anim_container import animation_binding
    require((acl.bones,acl.frames,acl.rate)==(len(clip.names),clip.frames,clip.rate),
            'ACL/ANIM dimensions disagree')
    binding=animation_binding(clip,bones,acl)
    require(binding.compatible,'incompatible animation skeleton')
    require(len(default_locals)==len(bones),'animation local count mismatch')
    result=list(default_locals)
    for target,row in zip(binding.source_to_target,acl.sample(frame)):
        if target is not None:result[target]=local_matrix(*row)
    return result
