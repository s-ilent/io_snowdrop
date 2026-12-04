"""Recovered mirrorable facial compound arithmetic, after TRS extraction."""
import math
from .mmb24 import require

TRANSLATION=((1,1,1),(-1,1,1),(0,1,1))
ROTATION=((10,10,10),(10,-10,-10),(10,0,0))


def weight(source, translation, rotation, scale):
    """Apply the observed graph to source-space T, R (radians hypothesis), S.

    Matrix decomposition, Euler order and runtime selector semantics are separate
    from this candidate arithmetic stage. No Blender driver is installed here.
    """
    require(all(len(v)==3 and all(map(math.isfinite,v)) for v in (translation,rotation,scale)), 'invalid facial TRS')
    require(source.mirror in (0,1,2) and source.component in ('tx','ty','tz','rx','ry','rz','sx','sy','sz'),'invalid facial input')
    i='xyz'.index(source.component[1]);k=source.mirror
    if source.component[0]=='t':v=translation[i]*TRANSLATION[k][i]-source.translate[i]
    elif source.component[0]=='r':v=rotation[i]*ROTATION[k][i]
    else:v=scale[i]-source.scale[i]
    return min(1.,max(-1.,v))
