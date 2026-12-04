"""GPU deformation adjacency records, indexed by primary triangle number."""
import struct
from .mmb24 import require


def triangle_adjacency(data, header, lod, positions, triangles):
    """Return up to six incident triangle indices per vertex, including seam duplicates.

    Incidence is by exact decoded source position, not necessarily vertex index.
    The engine's choice/order when more than six faces meet is not established.
    """
    p,q=header['lods'][lod]
    n=p[0]
    require(header['gpu'] and q[2]==n*16 and len(positions)==n,'invalid GPU adjacency layout')
    require(0<=q[1]<=len(data)-q[2],'GPU adjacency span outside file')
    result=[]
    for i in range(n):
        row=struct.unpack_from('<6H',data,q[1]+16*i+4)
        refs=tuple(x for x in row if x!=65535)
        require(row==refs+(65535,)*(6-len(refs)) and len(set(refs))==len(refs),
                f'GPU adjacency vertex {i}: invalid sentinel or duplicate reference')
        require(all(x<len(triangles) and any(positions[v]==positions[i] for v in triangles[x]) for x in refs),
                f'GPU adjacency vertex {i}: triangle not incident on position')
        result.append(refs)
    return result
