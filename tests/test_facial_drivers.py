import math
import unittest
import numpy as np
from io_snowdrop.facial_drivers import plan,validate_control
from io_snowdrop.facial_stage import weight
from io_snowdrop.native_bindings import FacialInput
from io_snowdrop.mmb24 import FormatError


def evaluate(spec,t,q,s):
    props={'location':t,'rotation_quaternion':q,'scale':s}
    env={k:getattr(math,k) for k in ('asin','atan2')};env.update(min=min,max=max)
    env.update({v:props[p][i] for v,p,i in spec.channels})
    return eval(spec.expression,{'__builtins__':{}},env)


class DriverTests(unittest.TestCase):
    def test_axes_and_signed_weights(self):
        for axes,legacy in ((False,False),(True,False),(False,True)):
            for mirror in range(3):
                for c in ('tx','ty','tz','rx','ry','rz','sx','sy','sz'):
                    source=FacialInput('face','root',c,(.1,.2,.3),(2.,2.,2.),mirror)
                    spec=plan(source,axes,legacy_axes=legacy)
                    t=(.25,-.3,.4);r=(.025,-.04,.07);s=(1.7,2.2,1.5)
                    a,b,d=(v/2 for v in r);ca,cb,cd=map(math.cos,(a,b,d));sa,sb,sd=map(math.sin,(a,b,d))
                    x=sa*cb*cd-ca*sb*sd;y=ca*sb*cd+sa*cb*sd;z=ca*cb*sd-sa*sb*cd;w=ca*cb*cd+sa*sb*sd
                    if axes: bt,bq,bs=t,(w,x,y,z),s
                    elif legacy:bt,bq,bs=(t[0],-t[2],t[1]),(w,x,-z,y),(s[0],s[2],s[1])
                    else:bt,bq,bs=(-t[0],-t[2],t[1]),(w,x,z,-y),(s[0],s[2],s[1])
                    for k in (1.,-1.,.8):
                        self.assertAlmostEqual(evaluate(spec,bt,tuple(k*v for v in bq),bs),weight(source,t,r,s),places=12)
                    self.assertLess(len(spec.expression),256)

    def test_constant_and_control_gate(self):
        self.assertEqual(plan(0.).channels,());self.assertEqual(plan(-.5).expression,'-0.5')
        src=FacialInput('face','root','rx',(0,)*3,(2,)*3,0);rest=np.eye(4).ravel()
        validate_control('root',src,rest,rest)
        with self.assertRaises(FormatError):validate_control('other',src,rest,rest)
        with self.assertRaises(FormatError):validate_control('root',src,rest,rest+1)
        with self.assertRaises(FormatError):validate_control('root',src,rest,rest,constrained=True)
        with self.assertRaises(FormatError):plan(2.)
        with self.assertRaises(FormatError):plan({'unknown':1})
