"""Weathered timber groynes and the approach to the Coastguard Cottages."""
import math
import random
import bpy
from mathutils import Vector
from haven import Builder, surface_material
import terrain


def build():
    collection=bpy.data.collections['Cuckmere Haven | west bank']
    g=Builder(collection)
    dry=surface_material('Groynes | bleached oak above the tide',(.207,.185,.151),8,.58)
    wet=surface_material('Groynes | soaked oak and wrack',(.062,.068,.044),7,.57,.42)
    end=surface_material('Groynes | shattered end grain',(.26,.217,.174),12,.52)
    iron=surface_material('Ironwork | darkened iron',(.088,.078,.060),13,.32,.45)
    from timber import grain
    grain(dry,False);grain(wet,False)
    paled=surface_material('Groynes | split oak planks',(.159,.135,.089),9,.55)
    soaked=surface_material('Groynes | saturated timber',(.077,.075,.055),7,.49,.49)
    grain(paled,True);grain(soaked,True)
    rng=random.Random(947)
    def pile(x,y,z,rad,tall):
        # Square-sawn trunks erode to uneven octagons at the corners.
        poly=[(-.61,-1),(.63,-1),(1,-.67),(1,.66),(.61,1),(-.64,1),(-1,.68),(-1,-.62)]
        vertices=[];radii=[rad*rng.uniform(.9,1.07) for p in poly]
        leanx,leany=rng.uniform(-.10,.10),rng.uniform(-.08,.08)
        cap=[rng.uniform(-.093,.047) for p in poly]
        for zz,frac in [(z,.94),(.37,.95),(tall-.17,1),(tall,.89)]:
            for k,((px,py),r) in enumerate(zip(poly,radii)):
                s=max(0,zz-z)/(tall-z)
                vertices.append((x+px*r*frac+s*leanx,y+py*r*frac+s*leany,zz+(cap[k] if zz==tall else 0)))
        for j in range(3):
            g.part(vertices,[(8*j+k,8*j+(k+1)%8,8*(j+1)+(k+1)%8,8*(j+1)+k) for k in range(8)],wet if j==0 else dry)
        g.part(vertices,[tuple(range(24,32))],end)
    for index,(cx,length,lean) in enumerate([(-571,39,.22),(-518,36,.32),(-458,49,.20)]):
        shore=float(terrain.shore_y(cx));top=shore+10
        posts=[]
        for j in range(round(length/2.28)):
            d=j*2.28;px=cx+d*lean;py=top-d
            height=1.37-.031*d+.19*math.sin(.41*j+index)+rng.uniform(-.20,.13)
            if j>8 and j%5==2:height-=.46
            pile(px,py,-1.45,.14+rng.uniform(0,.065),height)
            posts.append((px,py,height))
        for j,(a,b) in enumerate(zip(posts,posts[1:])):
            if j>6 and rng.random()<.70:continue
            for row in range(12 if j<6 else 8):
                ceiling=min(a[2],b[2])-.24-.184*row
                if j>6:ceiling-=.16+.09*math.sin(j)
                verts=[]
                for p in (a,b):
                    for dx,dz in [(-.04,0),(.055,0),(.055,-.174),(-.04,-.174)]:
                        verts.append((p[0]+.14+dx,p[1],ceiling+dz+rng.uniform(-.012,.012)))
                g.part(verts,[(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],soaked if ceiling<.57 else paled)
        g.finish('Cuckmere | remnant oak groyne '+str(index+1))
    oak=surface_material('Paddock | weathered silver oak',(.204,.206,.168),11,.63)
    from details import Ground
    surface=Ground(terrain)
    def ground(x,y):
        d=y-terrain.edge_y(x);z=surface.z(x,y,d)
        return float(terrain.top_z(x,d)) if z is None else z
    def beam(a,b,width,depth,mat):
        a,b=Vector(a),Vector(b)
        axis=(b-a).normalized()
        side=axis.cross(Vector((0,0,1)))
        if side.length<.01:side=Vector((1,0,0))
        side.normalize();up=axis.cross(side).normalized()
        g.part([p+i*side*depth/2+j*up*width/2 for p in (a,b) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],
               [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)
    # Gate on the field side of the access track, hinged back against a lightly leaning fence.
    def xy(i):return (-811+.33*i,-272-i)
    def pt(i,h):
        x,y=xy(i);return (x,y,ground(x,y)+h)
    points=[-3,0,4.0,7.2,10.5,13.7,16.8,20.,23.7,26.9,30.3]
    for i in points:
        x,y=xy(i);g.rotation=.11
        g.origin=(x,y,ground(x,y));g.box(0,0,.64,.15,.18,1.45,oak)
    g.rotation=0;g.origin=(0,0,0)
    for a,b in zip(points,points[1:]):
        heights=[.23,.45,.68,.91,1.17] if a==0 else [.38,.79,1.09]
        for h in heights:beam(pt(a,h),pt(b,h+.015*math.sin(a)),.077,.057,oak)
        if a==0:
            beam(pt(a,.22),pt(b,1.16),.12,.071,oak)
            for h in (.31,1.00):beam(pt(a-.14,h),pt(a+.62,h),.047,.082,iron)
    g.finish('Paddock | five-bar field gate and approach fence')
