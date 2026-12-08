"""Bounded scalar reader for observed ACL 2.1 transform tracks.

Layout reference: ACL v2.1.0 (MIT), core/impl/compressed_headers.h,
compression/impl/write_stream_data.h and write_range_data.h.
https://github.com/nfrechette/acl/tree/v2.1.0/includes/acl
Only trivial defaults, variable drop-W rotations/vectors and intact segments.
"""
import math
import struct
from .acl5 import bit_read, hash32, quat
from .mmb24 import require


def align(n,a):
    return (n+a-1)//a*a


class ACL10:
    def __init__(self,data):
        require(len(data)>=84,'truncated ACL10 header')
        size,h,magic,version,alg,kind,n,frames,rate,flags=struct.unpack_from('<IIIHBBIIfI',data)
        require((size,magic,version,alg,kind)==(len(data),0xac11ac11,10,0,12),'unsupported ACL10 header')
        require(hash32(data[8:])==h,'ACL10 hash mismatch')
        require(flags in (0x23e,0x23f),'unsupported ACL10 transform flags')
        require(0<n<=65535 and 0<frames<=1000000 and math.isfinite(rate) and rate>0,'invalid ACL10 dimensions')
        self.bones=n;self.frames=frames;self.rate=rate;self.flags=flags
        d=memoryview(data)[32:]
        def span(at,count):
            require(0<=at<=len(d) and 0<=count<=len(d)-at,'ACL10 span outside data')
            return d[at:at+count]
        def words(at,count):return struct.unpack(f'<{count}I',span(at,4*count))
        ns,na,ar,at,asc,cr,ct,cs,db,sh,st,co,rg=words(0,13)
        require(0<ns<=frames and db==0xffffffff,'unsupported ACL10 segment header')
        animated_counts=(ar,at,asc);constant_counts=(cr,ct,cs)
        require(all(a+c<=n for a,c in zip(animated_counts,constant_counts)),'ACL10 invalid track counts')
        require(flags&1 or asc==cs==0,'ACL10 scale tracks without scale flag')
        padded=align(ar,4)
        require(na==padded+at+asc,'ACL10 invalid padded count')
        if ns>1:
            starts=words(52,ns+1);require(starts[-1]==0xffffffff,'ACL10 invalid segment sentinel');bounds=(*starts[:-1],frames)
        else:bounds=(0,frames)
        require(bounds[0]==0 and all(a<b and b-a<=32 for a,b in zip(bounds,bounds[1:])),'ACL10 invalid segment bounds')
        require(sh==52+(4*(ns+1) if ns>1 else 0) and st==sh+16*ns,'ACL10 unexpected segment/type offsets')
        width=(n+15)//16; channels=3 if flags&1 else 2
        packed=words(st,width*channels)
        states=[];constants=[];animated=[]
        self.values=[None]*(3*n)
        for c in range(3):
            bank=[(packed[c*width+i//16]>>(30-2*(i%16)))&3 for i in range(n)] if c<channels else [0]*n
            require(all(s<3 for s in bank),'ACL10 reserved sub-track type')
            constant=[3*i+c for i,s in enumerate(bank) if s==1];moving=[3*i+c for i,s in enumerate(bank) if s==2]
            require(len(constant)==constant_counts[c] and len(moving)==animated_counts[c],'ACL10 sub-track counts disagree')
            for i,s in enumerate(bank):
                if s==0:self.values[3*i+c]=(1.,1.,1.) if c==2 else (0.,0.,0.)
            states.append(bank);constants.append(constant);animated.append(moving)
        self.states=[states[c][i] for i in range(n) for c in range(3)]
        require(co==st+4*width*channels and rg==co+12*sum(constant_counts),'ACL10 constant/type offsets disagree')
        def vectors(start,ids,width,soa):
            rows={}
            for first in range(0,len(ids),4):
                group=ids[first:first+4];k=len(group)
                v=struct.unpack(f'<{width*k}f',span(start,4*width*k));start+=4*width*k
                for i,index in enumerate(group):
                    row=tuple(v[j*k+i] for j in range(width)) if soa else v[i*width:(i+1)*width]
                    require(all(map(math.isfinite,row)),'ACL10 nonfinite track data');rows[index]=row
            return start,rows
        cursor=co
        for c,ids in enumerate(constants):
            cursor,rows=vectors(cursor,ids,3,c==0)
            for i,row in rows.items():self.values[i]=row
        require(cursor==rg,'ACL10 constant data length mismatch')
        cursor=rg;self.clip_ranges={}
        for c,ids in enumerate(animated):
            cursor,rows=vectors(cursor,ids,6,c==0)
            require(all(min(v[3:])>=0 for v in rows.values()),'ACL10 negative clip extent');self.clip_ranges.update(rows)
        self.segments=[]
        ids=animated[0]+animated[1]+animated[2]
        for i,(a,b) in enumerate(zip(bounds,bounds[1:])):
            bits,rb,tb,off=words(sh+16*i,4)
            require(off==cursor,'ACL10 unexpected segment data offset')
            formats=span(off,na)
            require(all(x in (*range(24),31) for x in formats),'ACL10 unsupported rate')
            require(not any(formats[ar:padded]),'ACL10 nonzero rate padding')
            rates=[32 if v==31 else v for v in (*formats[:ar],*formats[padded:])]
            require((3*sum(rates),3*sum(rates[:ar]),3*sum(rates[ar:ar+at]))==(bits,rb,tb),'ACL10 pose bit counts disagree')
            start=align(off+na,2);ranges=span(start,6*na) if ns>1 else b''
            require(ns>1 or all(rates),'ACL10 constant segment lacks range data')
            track_ranges=[]
            for j,k in enumerate(rates):
                if ns==1:track_ranges.append(None);continue
                if j<ar:
                    group=(j//4)*24;lane=j%4
                    r=tuple(ranges[group+lane+4*x] for x in range(6))
                    if k==0: r=tuple((r[2*x]*256+r[2*x+1])/65535 for x in range(3))
                else:
                    off2=6*(padded+j-ar);r=bytes(ranges[off2:off2+6])
                    if k==0:r=tuple(x/65535 for x in struct.unpack('<3H',r))
                track_ranges.append(r if k==0 else tuple(x/255 for x in r))
            start=align(start+len(ranges),4);payload=span(start,((b-a)*bits+7)//8);cursor=start+len(payload)
            self.segments.append((a,b,bits,payload,tuple(zip(ids,rates,track_ranges))))
        require(len(d)-cursor==15,'ACL10 unexpected trailing data')

    def sample(self,frame):
        require(isinstance(frame,int) and 0<=frame<self.frames,'ACL10 frame outside clip')
        a,b,bits,payload,tracks=next(s for s in self.segments if s[0]<=frame<s[1]);offset=(frame-a)*bits
        values=self.values.copy()
        for i,k,r in tracks:
            if k==0:v=r
            else:
                q=[bit_read(payload,offset+k*j,k) for j in range(3)];offset+=3*k
                if k==32:v=tuple(struct.unpack('>f',x.to_bytes(4,'big'))[0] for x in q)
                else:
                    v=tuple(x/((1<<k)-1) for x in q)
                    if r is not None:v=tuple(v[j]*r[j+3]+r[j] for j in range(3))
            if k!=32:
                c=self.clip_ranges[i];v=tuple(v[j]*c[j+3]+c[j] for j in range(3))
            require(all(map(math.isfinite,v)),'ACL10 nonfinite sample');values[i]=v
        require(offset==(frame-a+1)*bits,'ACL10 sample bit count mismatch')
        return tuple((quat(values[i]),values[i+1],values[i+2]) for i in range(0,len(values),3))
