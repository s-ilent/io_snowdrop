"""Observed non-GPU meshlet payload (MMB-09), in source coordinates."""
import math
import struct
from .mmb24 import require


def decode_meshlets(data, header, lod):
    """Decode the redundant clustered geometry, not a second render mesh.

    The second descriptor array is preserved as four uninterpreted words.
    Vertex skin and shading records retain their exact source encodings.
    """
    p,q=header['lods'][lod]
    require(not header['gpu'] and q is not None and len(q)==7,'no non-GPU meshlets')
    base,count,vertices,shading,triangles,offset,size=q
    s0,s1=header['strides']
    require(0<=offset<=len(data) and 0<=size<=len(data)-offset,'meshlet span outside file')
    require(0<count and vertices-base==32*count and vertices<=shading<=triangles<=base+size,'invalid meshlet ranges')
    nv=nt=0; result=[]
    for i in range(count):
        a,b,x,y,z,scale=struct.unpack_from('<II3he',data,offset+i*16)
        vc,tc=a>>23,b>>23
        require((a&0x7fffff,b&0x7fffff)==(nv,nt) and 1<=vc<=64 and 1<=tc<=64,'invalid meshlet counts/offsets')
        require(math.isfinite(scale) and scale>0,'invalid meshlet scale')
        require((nv+vc)*s0<=shading-vertices and (nv+vc)*s1<=triangles-shading and (nt+tc)*4<=base+size-triangles,'meshlet record outside stream')
        center=tuple(v*scale/32768 for v in (x,y,z)); positions=[]; skin=[]; shade=[]; faces=[]
        for j in range(nv,nv+vc):
            at=offset+vertices-base+j*s0
            x,y,z,exponent=struct.unpack_from('<3hH',data,at)
            require(exponent<=8,'unsupported meshlet position exponent')
            step=math.ldexp(scale,exponent-23)
            positions.append(tuple(c+v*step for c,v in zip(center,(x,y,z))))
            skin.append(bytes(data[at+8:at+s0]))
            at=offset+shading-base+j*s1;shade.append(bytes(data[at:at+s1]))
        for j in range(nt,nt+tc):
            word=struct.unpack_from('<I',data,offset+triangles-base+j*4)[0]
            face=tuple((word>>k)&1023 for k in (0,10,20))
            require(word>>30==0 and max(face)<vc,'invalid meshlet triangle')
            faces.append(face)
        unknown=struct.unpack_from('<4I',data,offset+count*16+i*16)
        result.append(dict(center=center,scale=scale,positions=positions,skin=skin,shading=shade,triangles=faces,unknown=unknown))
        nv+=vc;nt+=tc
    require(nv*s0==shading-vertices and nv*s1==triangles-shading and nt*4==base+size-triangles and nt*3==p[1],'meshlet totals mismatch')
    return result
