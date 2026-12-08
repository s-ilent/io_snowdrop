"""Uncompressed ANIM22/23 float banks, verified on original asset records."""
import math
import struct
from .mmb24 import require


class RawSamples:
    """Selectors are T/R/S, samples expose R/T/S as in the ACL decoder."""
    def __init__(self,clip):
        self.bones=len(clip.names);self.frames=clip.frames;self.rate=clip.rate
        self.constants,self.animated=clip.raw_banks
        self.indices=clip.indices
        self.states=[0 if i==65535 else 1 if i&0x8000 else 2
                     for b in range(self.bones) for c in (1,0,2) for i in (self.indices[c][b],)]

    def sample(self,frame):
        require(isinstance(frame,int) and 0<=frame<self.frames,'raw ANIM frame outside clip')
        result=[]
        for b in range(self.bones):
            row=[]
            for c,width,default in ((1,4,(0.,0.,0.,1.)),(0,3,(0.,0.,0.)),(2,3,(1.,1.,1.))):
                i=self.indices[c][b]
                if i==65535:v=default
                elif i&0x8000:v=struct.unpack_from(f'<{width}f',self.constants[c],(i&0x7fff)*width*4)
                else:
                    count=len(self.animated[c])//(self.frames*width*4)
                    v=struct.unpack_from(f'<{width}f',self.animated[c],(frame*count+i)*width*4)
                require(all(map(math.isfinite,v)),'nonfinite raw ANIM sample')
                if c==1:
                    length=math.sqrt(sum(x*x for x in v))
                    require(abs(length-1)<1e-3,'invalid raw ANIM quaternion')
                    v=tuple(x/length for x in v)
                row.append(v)
            result.append(tuple(row))
        return tuple(result)
