"""Belle Tout lighthouse: a distant but geographically placed summit landmark."""
from math import cos, sin, tau, pi

import bpy
from mathutils import Vector

import terrain
from haven import Builder, surface_material


def _shell(g, profile, material, sides=48, x=0., y=0.):
    points=[(x+r*cos(tau*i/sides),y+r*sin(tau*i/sides),z) for r,z in profile for i in range(sides)]
    faces=[(k*sides+i,k*sides+(i+1)%sides,(k+1)*sides+(i+1)%sides,(k+1)*sides+i)
           for k in range(len(profile)-1) for i in range(sides)]
    faces.append(tuple(range((len(profile)-1)*sides,len(profile)*sides)))
    g.part(points,faces,material)


def _strut(g, start, end, rad, mat):
    a,b=Vector(start),Vector(end)
    direction=(b-a).normalized()
    u=direction.cross(Vector((1,0,0) if abs(direction.x)<.90 else (0,1,0))).normalized()*rad
    v=direction.cross(u)
    pts=[tuple(k+cos(i*tau/6)*u+sin(i*tau/6)*v) for k in (a,b) for i in range(6)]
    g.part(pts,[(i,(i+1)%6,6+(i+1)%6,6+i) for i in range(6)],mat)


def build():
    col=bpy.data.collections.new('Belle Tout  |  lighthouse and keeper’s house');bpy.context.scene.collection.children.link(col)
    pivot=bpy.data.objects.new('Belle Tout  |  surveyed tower centre',None);col.objects.link(pivot)
    # The single-metre EA 2022 surface-model peak confirms the modern footprint after the 1999 move.
    east,north=556359.5,95518.5
    c=(1+.455**2)**-.5;s=.455*c
    x=c*(east-552120)-s*(north-97600);y=s*(east-552120)+c*(north-97600)
    pivot.location=(x,y,float(terrain.top_z(x,y-terrain.edge_y(x))))
    pivot.rotation_euler.z=.119
    pivot.empty_display_type='PLAIN_AXES';pivot.empty_display_size=1.1
    pivot['National Grid reference']='TV5636095518 | Historic England NHLE 1353108'
    pivot['Survey']='Environment Agency 2022 1 m composite DSM/DTM; approximate tower height 16.5 m.'
    g=Builder(col)
    stone=surface_material('Belle Tout  |  Aberdeen granite',(.40,.336,.262),1.65,.24,.84)
    coping=surface_material('Belle Tout  |  carved stonework',(.49,.419,.32),2.6,.18,.79)
    timber=surface_material('Belle Tout  |  weathered upper storey',(.119,.109,.079),3.8,.35,.82)
    iron=surface_material('Belle Tout  |  gallery ironwork and lantern cap',(.051,.056,.053),4,.19,.44)
    trim=surface_material('Belle Tout  |  painted lantern framework',(.65,.65,.592),4,.08,.48)
    glass=surface_material('Belle Tout  |  lantern and window glass',(.084,.132,.15),.77,.18,.19)
    ledge=surface_material('Belle Tout  |  lead and slate',(.135,.14,.132),2.7,.18,.72)
    def finish(name):
        ob=g.finish('Belle Tout  |  '+name);ob.parent=pivot
        return ob
    _shell(g,[(3.26,-1.05),(3.26,1.76),(3.36,1.84),(3.36,2.02),(3.17,2.11),(2.94,10.52)],stone)
    _shell(g,[(2.95,9.87),(3.19,10.04),(3.21,10.58),(3.58,10.69),(3.62,10.86),(3.48,10.97)],coping)
    for k in range(25):
        a=tau*k/25
        g.origin=(3.16*cos(a),3.16*sin(a),0);g.rotation=a
        g.box(0,0,10.39,.39,.26,.47,coping)
    g.origin=(0,0,0);g.rotation=0
    # The seaward tower has a blind arched recess and a narrow high window.
    for angle,z,w,h in [(-pi/2,4.52,.85,1.61),(-pi/2,8.52,.41,1.03),(0,7.5,.40,.82),(pi,7.5,.40,.82)]:
        g.origin=(3.10*cos(angle),3.10*sin(angle),z);g.rotation=angle+pi/2
        g.box(0,0,0,w+.20,.17,h+.26,coping);g.box(0,-.102,0,w,.07,h,iron)
        g.box(0,-.14,0,.055,.025,h,trim)
    g.origin=(0,0,0);g.rotation=0
    finish('round granite tower and corbelled balcony')
    _shell(g,[(2.68,10.95),(2.68,11.50)],iron,16)
    _shell(g,[(2.57,11.48),(2.57,14.80)],glass,16)
    for k in range(16):
        a=tau*k/16
        _strut(g,(2.58*cos(a),2.58*sin(a),11.46),(2.58*cos(a),2.58*sin(a),14.82),.066,trim)
    for z in (11.55,12.16,13.40,14.76):
        _shell(g,[(2.62,z),(2.62,z+.062)],trim,16)
    for k in range(32):
        a=tau*k/32;r=3.46
        _strut(g,(r*cos(a),r*sin(a),10.94),(r*cos(a),r*sin(a),11.88),.028,iron)
    for z in (11.24,11.60,11.88):
        for k in range(32):
            a=tau*k/32;b=tau*(k+1)/32;r=3.46
            _strut(g,(r*cos(a),r*sin(a),z),(r*cos(b),r*sin(b),z),.028,iron)
    _shell(g,[(2.72,14.78),(2.71,14.95),(1.35,15.21),(.55,15.27),(.54,15.55),(.39,15.76),(.12,15.90),(.035,16.44)],iron,32)
    finish('lantern, finial and gallery rail')
    # Flat-roofed accommodation footprint runs immediately north of the tower.
    w,dep,mid=12.45,8.35,4.45
    g.box(0,mid,1.28,w,dep,5.2,stone)
    g.box(0,mid,3.80,w+.16,dep+.16,.22,coping)
    g.box(0,mid,5.80,w,dep,3.85,timber)
    g.box(0,mid,7.90,w+.22,dep+.22,.29,coping)
    g.box(0,mid,8.06,w,dep,.075,ledge)
    def window(xx,yy,zz,angle,width,height):
        g.origin=(xx,yy,zz);g.rotation=angle
        g.box(0,0,0,width+.12,.10,height+.12,trim)
        g.box(0,-.064,0,width,.055,height,glass)
        g.box(0,-.103,0,.057,.045,height,trim)
        g.box(0,-.104,.09,width,.046,.047,trim)
    for zz in (2.25,5.77):
        for xx in (-4.0,0,4.0):window(xx,mid+dep/2+.04,zz,pi,1.66,1.46)
        for side,angle in [(-1,-pi/2),(1,pi/2)]:
            for yy in (2.00,5.4):window(side*(w/2+.04),yy,zz,angle,1.55,1.48)
        for xx in (-4.6,4.6):window(xx,mid-dep/2-.05,zz,0,1.39,1.51)
    g.origin=(0,0,0);g.rotation=0
    finish('keeper’s house')
    return pivot
