"""Source texture channels confirmed by the supplied native shader definitions."""
import math
from .mmb24 import require


def unpack_normal_and_ao(rgba):
    """Snowdrop AG normal with 128/255 zero and B ambient occlusion.

    Returns source tangent-space XYZ and AO, without Blender UV-axis conversion.
    """
    require(len(rgba)==4 and all(math.isfinite(v) and 0<=v<=1 for v in rgba),'invalid normalized normal texel')
    _,g,b,a=rgba
    x=2*(a-128/255);y=2*(g-128/255)
    return (x,y,math.sqrt(max(0.,min(1.,1-x*x-y*y)))),b


def hair_channels(rgba):
    """Hair material texture: root-to-tip, ID, depth, alpha."""
    require(len(rgba)==4 and all(math.isfinite(v) and 0<=v<=1 for v in rgba),'invalid normalized hair texel')
    return dict(zip(('root_to_tip','id','depth','alpha'),rgba))
