"""Approximate spherical Lambert preview, independent of model geography."""
from math import pi,radians,degrees,tan,atan,atan2,sin,cos,hypot,copysign

def preview(r):
    grids=r.plan()['grids']
    phi=radians(r.lat)
    n=sin(phi)
    F=cos(phi)*tan(pi/4+phi/2)**n/n
    radius=6370000.
    rho0=radius*cos(phi)/n
    def inverse(x,y):
        rho=copysign(hypot(x,rho0-y),n)
        theta=atan2(x/rho,(rho0-y)/rho)
        return [r.lon+degrees(theta/n),degrees(2*atan((radius*F/rho)**(1/n))-pi/2)]
    features=[]
    for g in grids:
        w,h=[(v-1)*g['dx']/2 for v in (r.nx,r.ny)]
        corners=[(-w,-h),(w,-h),(w,h),(-w,h),(-w,-h)]
        ring=[inverse(x+(u-x)*i/16,y+(v-y)*i/16) for (x,y),(u,v) in zip(corners,corners[1:]) for i in range(16)]
        if any(abs(x)>180 for x,y in ring):raise ValueError('Antimeridian preview unsupported')
        features.append(dict(type='Feature',properties=g,geometry=dict(type='Polygon',coordinates=[ring+[ring[0]]])))
    return dict(type='FeatureCollection',features=features)

