"""GPU deformation adjacency records, indexed by primary triangle number."""
import struct
from .mmb24 import require


def triangle_adjacency(data, header, lod, positions, triangles):
    """Return incident triangle indices per vertex, including seam duplicates.

    Observed rows: UV0 plus six u16 or seven u32 triangle indices.

    Incidence is by exact decoded source position, not necessarily vertex index.
    The engine's choice/order when more faces meet than the stored capacity is not established.
    """
    p,q=header['lods'][lod]
    n=p[0]
    stride=header.get('adjacency_stride',16)
    require(stride in (16,32),'unsupported GPU adjacency record width')
    fmt, sentinel, count=('<6H',65535,6) if stride==16 else ('<7I',0xffffffff,7)
    require(header['gpu'] and q[2]==n*stride and len(positions)==n,'invalid GPU adjacency layout')
    require(0<=q[1]<=len(data)-q[2],'GPU adjacency span outside file')
    result=[]
    for i in range(n):
        row=struct.unpack_from(fmt,data,q[1]+stride*i+4)
        refs=tuple(x for x in row if x!=sentinel)
        require(row==refs+(sentinel,)*(count-len(refs)) and len(set(refs))==len(refs),
                f'GPU adjacency vertex {i}: invalid sentinel or duplicate reference')
        require(all(x<len(triangles) and any(positions[v]==positions[i] for v in triangles[x]) for x in refs),
                f'GPU adjacency vertex {i}: triangle not incident on position')
        result.append(refs)
    return result
