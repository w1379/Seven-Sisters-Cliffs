"""Small-scale architectural landmarks on the western bank and tidal watercourses."""
import bpy, random, math
from math import sin,cos,tau
from mathutils import Vector


def surface_material(name, color, scale, contrast=.17, rough=.82):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1);m.use_nodes=True
    nt=m.node_tree; nodes=nt.nodes; b=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value=rough
    pos=nodes.new('ShaderNodeNewGeometry');pos.location=(-680,80)
    n=nodes.new('ShaderNodeTexNoise');n.location=(-480,80)
    n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=3.3
    nt.links.new(pos.outputs['Position'],n.inputs['Vector'])
    r=nodes.new('ShaderNodeValToRGB');r.location=(-240,130)
    for elem,mult in zip(r.color_ramp.elements,(1-contrast,1+contrast)):
        elem.color=(*(min(1,x*mult) for x in color),1)
    nt.links.new(n.outputs['Fac'],r.inputs[0]);nt.links.new(r.outputs[0],b.inputs['Base Color'])
    bu=nodes.new('ShaderNodeBump');bu.location=(-180,-90)
    bu.inputs['Strength'].default_value=.22;bu.inputs['Distance'].default_value=.055/max(.1,scale)
    nt.links.new(n.outputs['Fac'],bu.inputs['Height']);nt.links.new(bu.outputs[0],b.inputs['Normal'])
    return m


class Builder:
    def __init__(self, collection):
        self.collection=collection;self.materials=[];self.v=[];self.f=[];self.indices=[]
        self.origin=(0,0,0);self.rotation=0.
    def point(self,p):
        x,y,z=p;c=cos(self.rotation);s=sin(self.rotation);ox,oy,oz=self.origin
        return (ox+c*x-s*y,oy+s*x+c*y,oz+z)
    def part(self,verts,faces,mat,local=True):
        idx=len(self.v)
        self.v.extend(self.point(p) if local else p for p in verts)
        self.f.extend(tuple(idx+i for i in f) for f in faces)
        if mat not in self.materials:self.materials.append(mat)
        self.indices.extend([self.materials.index(mat)]*len(faces))
    def box(self,x,y,z,dx,dy,dz,m):
        a,b,c=dx/2,dy/2,dz/2
        self.part([(x+u*a,y+v*b,z+w*c) for u,v,w in
            [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]],
            [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    def pot(self,x,y,z,r,h,m):
        rows=[(0,r*.85),(h*.78,r),(h*.81,r*1.15),(h,r*1.15),(h,r*.79),(.8*h,r*.77)]
        v=[(x+rr*cos(i*tau/12),y+rr*sin(i*tau/12),z+hh) for hh,rr in rows for i in range(12)]
        f=[(j*12+i,j*12+(i+1)%12,(j+1)*12+(i+1)%12,(j+1)*12+i) for j in range(5) for i in range(12)]
        self.part(v,f,m)
    def finish(self,name):
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(self.v,[],self.f)
        for m in self.materials:mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.indices);mesh.update()
        obj=bpy.data.objects.new(name,mesh);self.collection.objects.link(obj)
        self.v=[];self.f=[];self.indices=[];self.materials=[]
        return obj


def build():
    import terrain
    col=bpy.data.collections.new('Cuckmere Haven | west bank');bpy.context.scene.collection.children.link(col)
    g=Builder(col)
    lime=surface_material('Cottages | warm limewash',(.67,.61,.49),7)
    flint=surface_material('Cottages | exposed flintwork',(.19,.164,.139),7,.70)
    slate=surface_material('Cottages | weathered grey slate',(.14,.139,.143),8,.53)
    lead=surface_material('Cottages | sooty ridge and gutter',(.057,.059,.058),7,.43)
    frame=surface_material('Cottages | chalk-painted joinery',(.72,.703,.625),4)
    glass=surface_material('Cottages | window glass',(.049,.077,.095),2,.29,.23)
    brick=surface_material('Cottages | brick and earthenware',(.30,.121,.066),5,.40)
    door=surface_material('Cottages | painted cottage doors',(.21,.093,.052),4,.19)
    timber=surface_material('Pasture | salt-weathered oak',(.197,.155,.105),6,.46)
    ground=lambda x,y: float(terrain.top_z(x,y-terrain.edge_y(x)))
    cx,cy=-703,-278
    angle=1.03
    def world(u,v):return (cx+u*cos(angle)-v*sin(angle),cy+u*sin(angle)+v*cos(angle))
    def window(x,y,z,side):
        g.box(x,y,z,1.04,.085,1.42,frame)
        g.box(x,y+side*.05,z,.86,.065,1.22,glass)
        for dz in (-.23,.23):g.box(x,y+side*.095,z+dz,.89,.022,.032,frame)
        g.box(x,y+side*.095,z,.029,.022,1.22,frame)
        g.box(x,y+side*.08,z-.72,1.13,.22,.095,frame)
    pale_slate=surface_material('Cottages | lichen on slate',(.198,.182,.154),5,.39)
    green_slate=surface_material('Cottages | blue-grey slate',(.115,.136,.144),7,.35)
    rng=random.Random(1872)
    for i,u in enumerate((-15.2,-7.0,2.5,10.7)):
        x,y=world(u,0);z=ground(x,y)
        if i in (0,1):
            pairx,pairy=world(-10.99,0);z=ground(pairx,pairy)
        g.origin=(x,y,z);g.rotation=angle
        # Each attached pair shares a pitched slate roof, with stepped foundations on the slope.
        w=8.25; a=w/2; e=4.72 if i<2 else 4.46; ridge=7.12 if i<2 else 6.76; halfd=3.72
        g.box(0,0,1.35,w,2*halfd,6.6,lime)
        g.box(0,0,-.34,w+.07,2*halfd+.07,1.0,flint)
        for xx in (-a,a):g.part([(xx,-halfd,e),(xx,halfd,e),(xx,0,ridge)],[(0,1,2)],lime)
        over=a+.10
        for side in (-1,1):
            g.part([(-over,0,ridge+.10),(over,0,ridge+.10),(over,side*(halfd+.20),e),(-over,side*(halfd+.20),e)],[(0,1,2,3)],slate)
            # Staggered coursing and imperfect mineral tones are visible from the west-bank viewpoint.
            for row in range(19):
                t0=row/19;t1=(row+1)/19
                start=-over-(row%2)*.142
                for j in range(32):
                    xx0=max(-over,start+j*.285);xx1=min(over,start+(j+1)*.285-.0065)
                    if xx1<=xx0:continue
                    yy0=t0*(halfd+.20);yy1=t1*(halfd+.20)-.005
                    zz0=ridge+.111+(e-ridge-.10)*t0;zz1=ridge+.125+(e-ridge-.10)*t1
                    r=rng.random()
                    m=green_slate if r<.29 else pale_slate if r<.37 else slate
                    g.part([(xx0,side*yy0,zz0),(xx1,side*yy0,zz0),(xx1,side*yy1,zz1),(xx0,side*yy1,zz1)],[(0,1,2,3)],m)
            g.box(0,side*(halfd+.17),e-.04,w+.22,.16,.15,lead)
            for xx in (-2.32,2.30):window(xx,side*(halfd+.03),3.44,side)
            window(2.05,side*(halfd+.03),1.61,side)
            g.box(-1.52,side*(halfd+.05),1.25,1.19,.16,2.36,frame)
            g.box(-1.52,side*(halfd+.14),1.24,.99,.10,2.18,door)
            g.box(-1.52,side*(halfd+.23),2.53,1.47,.68,.16,slate)
            g.box(-1.52,side*(halfd+.33),.14,1.49,.75,.23,flint)
            g.box(-1.52,side*(halfd+.38),1.87,.66,.075,.59,glass)
            g.box(-a+.18,side*(halfd+.11),2.37,.085,.10,4.57,lead)
        g.box(0,0,ridge+.08,w+.12,.16,.16,lead)
        shaft=7.05+.25*(i//2)
        g.box(-1.67,.39,shaft,.99 if i<2 else .86,.83,2.86,lime if i<2 else flint);g.box(-1.67,.39,shaft+1.42,1.12,.94,.17,brick)
        for dx in (-.23,.23):
            for dy in (-.19,.19):g.pot(-1.67+dx,.39+dy,shaft+1.5,.142,.46,brick)
        if i in (0,3):
            side=-1 if i==0 else 1
            for zz in (1.6,3.55):
                g.box(side*(a+.03),.65,zz,.11,1.0,1.37,frame)
                g.box(side*(a+.093),.65,zz,.065,.83,1.19,glass)
                g.box(side*(a+.138),.65,zz,.028,.035,1.19,frame)
                g.box(side*(a+.138),.65,zz,.028,.84,.037,frame)
        # Rear washhouse and lean-to; attached pairs have different rooflines on the slope.
        ext=2.0 if i in (0,2) else 1.42
        g.box(.9,-halfd-ext/2,1.11,3.65,ext,3.1,lime)
        g.part([(-1.02,-halfd,3.12),(2.82,-halfd,3.12),(2.82,-halfd-ext-.14,2.62),(-1.02,-halfd-ext-.14,2.62)],[(0,1,2,3)],slate)
        g.finish(f'Coastguard Cottages | dwelling {i+1:02d}')
    g.origin=(0,0,0);g.rotation=0.
    def post_and_rail(line):
        old=None
        for u,v in line:
            x,y=world(u,v);z=ground(x,y)
            g.box(x,y,z+.62,.16,.16,1.32,timber)
            if old:
                ox,oy,oz=old
                vx,vy=x-ox,y-oy;ll=(vx*vx+vy*vy)**.5
                off=(vy/ll*.055,-vx/ll*.055)
                for lev in (.39,.97):
                    vs=[(ax+sign*off[0],ay+sign*off[1],az+lev+h) for ax,ay,az in (old,(x,y,z)) for sign,h in ((-1,-.064),(-1,.064),(1,.064),(1,-.064))]
                    g.part(vs,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],timber)
            old=(x,y,z)
    post_and_rail([(u,12+.018*u) for u in range(-51,-20,3)])
    post_and_rail([(u,12+.018*u) for u in range(-16,35,3)])
    post_and_rail([(-24,v) for v in range(-14,12,3)])
    post_and_rail([(u,-15+.06*u) for u in range(-28,30,3)])
    post_and_rail([(20,v) for v in range(-15,13,3)])
    g.finish('Field gate | west bank paddock rails')
    gravel=surface_material('Cottages | flint track and garden paths',(.292,.257,.199),5,.54)
    v=[];f=[]
    for i in range(95):
        u=-122+i*1.8
        offset=14+.003*max(0,-u-17)**2+1.4*sin(u*.048)
        for sign in (-1,1):
            x,y=world(u,offset+sign*(1.36+.18*sin(u*.71)));v.append((x,y,ground(x,y)+.065))
        if i:f.append((2*i-2,2*i-1,2*i+1,2*i))
    g.part(v,f,gravel);g.finish('Cottage lane | flint and rolled chalk')
    water=surface_material('Cuckmere | silty estuarine water',(.051,.140,.127),.95,.25,.18)
    courses=[
        ('Cuckmere | tidal cut',[(-425,-260,28),(-431,-170,25),(-454,-122,24),(-525,-46,22),(-602,14,16),(-642,130,13),(-688,244,15),(-729,332,16),(-736,428,17),(-721,543,17),(-739,628,17),(-842,804,18),(-1020,1055,18),(-1270,1290,17),(-1655,1630,18)]),
        ('Cuckmere | meander pools',[(-722,774,16),(-725,855,15),(-720,947,17),(-744,985,16),(-800,1009,18),(-915,1010,15),(-984,1025,12),(-1005,1051,13),(-985,1098,13),(-910,1172,14),(-833,1231,14),(-756,1249,14),(-712,1245,14),(-701,1265,14),(-708,1310,14),(-736,1350,15),(-787,1361,14),(-849,1350,15),(-914,1311,15),(-956,1304,14),(-988,1323,14),(-1027,1390,15),(-1082,1480,14),(-1107,1533,14),(-1116,1599,14),(-1077,1654,14),(-1034,1699,14)])]
    from mathutils.geometry import interpolate_bezier
    for name,points in courses:
        pts=[Vector(p) for p in points];samples=[]
        for i in range(len(pts)-1):
            a,b=pts[i:i+2]
            m=(b-pts[max(0,i-1)])/6;n=(pts[min(len(pts)-1,i+2)]-a)/6
            samples.extend(interpolate_bezier(a,a+m,b-n,b,12)[:-1])
        samples.append(pts[-1])
        samples=[p for p in samples if p.y>=terrain.shore_y(p.x)-.65]
        longs=[];faces=[]
        across=(-1.,-.75,-.5,-.25,0.,.25,.5,.75,1.) if name.endswith('tidal cut') else (-1.,1.)
        row=len(across)
        for i,p in enumerate(samples):
            t=samples[min(len(samples)-1,i+1)]-samples[max(0,i-1)]
            tl=(t.x*t.x+t.y*t.y)**.5;offset=Vector((-t.y/tl,t.x/tl))*p.z
            centre_z=min(1.01,max(.035,ground(p.x,p.y)+.10))
            for u in across:
                vx,vy=p.x+offset.x*u,p.y+offset.y*u
                # Tide and river overlap here. The outer bank of a wide cross-section
                # reaches the beach before its centreline, so blend each lateral sample.
                d=vy-terrain.shore_y(vx)
                f=max(0.,min(1.,(d-8.)/58.))
                z=min(centre_z,-.48+1.50*f*f*(3-2*f))
                longs.append((vx,vy,z))
            if i:
                for j in range(row-1):
                    k=(i-1)*row+j
                    faces.append((k,k+1,k+row+1,k+row))
        g.part(longs,faces,water);g.finish(name)
