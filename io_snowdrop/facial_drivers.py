"""Pure driver expression plans for root-relative affine facial controls.

Candidate XYZ/radian convention, not verified against the game's evaluator.
Only simple Blender expressions and direct channel dependencies are used.
"""
from dataclasses import dataclass
import math
from .facial_stage import TRANSLATION, ROTATION
from .native_bindings import FacialInput
from .mmb24 import require
from .coordinates import axis_matrix, axis_determinant


@dataclass(frozen=True)
class DriverPlan:
    expression: str
    channels: tuple  # (variable, pose channel, component index)


def plan(source, raw_axes=False, *, legacy_axes=False):
    if isinstance(source,(int,float)) and not isinstance(source,bool):
        require(math.isfinite(source) and -1<=source<=1,'invalid constant shape weight')
        return DriverPlan(repr(float(source)),())
    require(isinstance(source,FacialInput),'unresolved facial source')
    require(source.mirror in (0,1,2) and source.component in ('tx','ty','tz','rx','ry','rz','sx','sy','sz'),'invalid facial channel')
    require(all(len(v)==3 and all(map(math.isfinite,v)) for v in (source.translate,source.scale)),'invalid facial reference')
    kind=source.component[0];i='xyz'.index(source.component[1]);m=source.mirror
    axis=axis_matrix(raw_axes,legacy_axes)
    mapping=[next((j,row[k]) for j,row in enumerate(axis) if row[k]) for k in range(3)]
    index,sign=mapping[i]
    if kind=='t':
        expr=f'{TRANSLATION[m][i]*sign}*v-({source.translate[i]!r})';channels=(('v','location',index),)
    elif kind=='s':
        expr=f'v-({source.scale[i]!r})';channels=(('v','scale',index),)
    else:
        # Invert the axial-vector quaternion mapping (det(C)*C), not C alone.
        # Homogeneous formulas work for non-unit interpolated quaternions too.
        det=axis_determinant(raw_axes,legacy_axes)
        w='w';x,y,z=tuple('xyz'[j] if sign*det==1 else f'(-{"xyz"[j]})' for j,sign in mapping)
        n=f'({w}*{w}+{x}*{x}+{y}*{y}+{z}*{z})'
        if i==0:angle=f'atan2(2*({w}*{x}+{y}*{z}),{w}*{w}+{z}*{z}-{x}*{x}-{y}*{y})'
        elif i==1:angle=f'asin(max(-1,min(1,2*({w}*{y}-{z}*{x})/max(1e-30,{n}))))'
        else:angle=f'atan2(2*({w}*{z}+{x}*{y}),{w}*{w}+{x}*{x}-{y}*{y}-{z}*{z})'
        expr=f'{ROTATION[m][i]}*{angle}';channels=tuple((v,'rotation_quaternion',j) for j,v in enumerate('wxyz'))
    return DriverPlan(f'max(-1,min(1,{expr}))',channels)


def validate_control(parent_name, source, rest, parent_rest, *, quaternion=True, constrained=False):
    """Reject any rig for which local pose channels are not root-relative TRS."""
    require(parent_name==source.root,'facial control is not a direct child of selected root')
    require(len(rest)==len(parent_rest)==16 and all(map(math.isfinite,(*rest,*parent_rest))) and max(abs(a-b) for a,b in zip(rest,parent_rest))<1e-6,'facial control rest differs from root rest')
    require(quaternion and not constrained,'facial control requires unconstrained quaternion channels')
