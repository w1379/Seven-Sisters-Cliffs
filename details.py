"""Editable native vegetation for the South Downs chalk grassland.

build(anchors=[(along_coast_m, inland_from_lip_m), ...]) creates detailed meadow
patches at camera stopping points. Lower-density vegetation follows the entire
coastal margin. All botanical meshes, animal meshes and shaders are original.
"""
from math import sin, cos, pi, sqrt, exp, atan2, hypot, tau
import random

import bpy
from mathutils import Quaternion, Vector


class Geometry:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.material = []
        self.age = []

    def point(self, p, age=.5):
        self.verts.append(tuple(p))
        self.age.append(min(1.0, max(0.0, age)))
        return len(self.verts) - 1

    def polygon(self, verts, mat):
        self.faces.append(tuple(verts))
        self.material.append(mat)

    def ellipsoid(self, centre, radii, mat, rings=4, sides=7, roll=0.0, age=.7):
        x,y,z=centre
        a,b,c=radii
        bottom=self.point((x,y,z-c),age*.72)
        loops=[]
        for row in range(1,rings):
            theta=pi*row/rings
            loop=[]
            for j in range(sides):
                ang=tau*j/sides
                xx=a*sin(theta)*cos(ang)
                yy=b*sin(theta)*sin(ang)
                loop.append(self.point((x+xx*cos(roll)-yy*sin(roll),
                                        y+xx*sin(roll)+yy*cos(roll),z-c*cos(theta)),
                                       age*(.72+.28*row/rings)))
            loops.append(loop)
        top=self.point((x,y,z+c),age)
        for j in range(sides):
            k=(j+1)%sides
            self.polygon((bottom,loops[0][k],loops[0][j]),mat)
            for first,second in zip(loops,loops[1:]):
                self.polygon((first[j],first[k],second[k],second[j]),mat)
            self.polygon((loops[-1][j],loops[-1][k],top),mat)

    def stem(self, p, q, r1, r2, mat, sides=4, shade=.55):
        p,q=Vector(p),Vector(q)
        axis=q-p
        if axis.length<.000001:
            return
        axis.normalize()
        a=axis.cross(Vector((0,1,0)))
        if a.length_squared<.001:
            a=axis.cross(Vector((1,0,0)))
        a.normalize()
        b=axis.cross(a)
        low=[]; high=[]
        for j in range(sides):
            normal=a*cos(tau*j/sides)+b*sin(tau*j/sides)
            low.append(self.point(p+normal*r1,shade*.74))
            high.append(self.point(q+normal*r2,shade))
        for j in range(sides):
            k=(j+1)%sides
            self.polygon((low[j],low[k],high[k],high[j]),mat)

    def blade(self, root, az, length, rise, width, bend, mat, rng, shade=1.0, leaf=False):
        # Folded midrib, drooping distal third and a twist prevent card-like silhouettes.
        rx,ry,rz=root
        skew=rng.uniform(-.36,.36)
        curl=rng.uniform(.05,.24)
        strips=[]
        for t in (0.,.22,.52,.78,.94):
            turn=az+skew*t
            h=rise*(t-curl*t*t*t)
            l=length*(t*t*(1-bend)+t*bend)
            x=rx+cos(turn)*l+.034*t*t*rise
            y=ry+sin(turn)*l
            if leaf:
                w=width*(sin(pi*(.02+.96*t))**.70)
            else:
                w=width*(.80+.20*sin(pi*t))*(1-t**2.15)
            dx=-sin(turn)*w
            dy=cos(turn)*w
            tint=shade*(.21+.73*t**.64)
            strips.append((self.point((x-dx,y-dy,rz+h),tint*.95),
                           self.point((x,y,rz+h+w*.30),tint),
                           self.point((x+dx,y+dy,rz+h-w*.13),tint*.89)))
        for last,cur in zip(strips,strips[1:]):
            self.polygon((last[0],cur[0],cur[1],last[1]),mat)
            self.polygon((last[1],cur[1],cur[2],last[2]),mat)
        tip=self.point((rx+cos(az+skew)*length+.034*rise,
                        ry+sin(az+skew)*length,rz+rise*(1-curl)),shade)
        self.polygon((strips[-1][0],tip,strips[-1][1]),mat)
        self.polygon((strips[-1][1],tip,strips[-1][2]),mat)

    def make_object(self,name,collection,materials):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.materials.clear()
        for material in materials:
            mesh.materials.append(material)
        mesh.polygons.foreach_set('material_index',self.material)
        attr=mesh.attributes.new('Tissue age','FLOAT','POINT')
        attr.data.foreach_set('value',self.age)
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        return obj


def pigment(name,low,high,translucence=.15):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*high,1)
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    def node(kind,xy):
        n=tree.nodes.new(kind)
        n.location=xy
        return n
    attr=node('ShaderNodeAttribute',(-660,130))
    attr.attribute_name='Tissue age'
    mix=node('ShaderNodeMixRGB',(-260,100))
    mix.inputs[1].default_value=(*low,1)
    mix.inputs[2].default_value=(*high,1)
    tree.links.new(attr.outputs['Fac'],mix.inputs[0])
    p=node('ShaderNodeBsdfPrincipled',(0,140))
    p.inputs['Roughness'].default_value=.79
    p.inputs['Specular IOR Level'].default_value=.23
    tree.links.new(mix.outputs[0],p.inputs['Base Color'])
    out=node('ShaderNodeOutputMaterial',(460,120))
    if translucence>0:
        tr=node('ShaderNodeBsdfTranslucent',(0,-120))
        tree.links.new(mix.outputs[0],tr.inputs[0])
        m=node('ShaderNodeMixShader',(235,130))
        m.inputs[0].default_value=translucence
        tree.links.new(p.outputs[0],m.inputs[1])
        tree.links.new(tr.outputs[0],m.inputs[2])
        tree.links.new(m.outputs[0],out.inputs[0])
    else:
        tree.links.new(p.outputs[0],out.inputs[0])
    return mat


def palette():
    return [pigment("Grass | new tor-grass blades",(.049,.067,.016),(.205,.259,.058),.23),
            pigment("Grass | glaucous fescue",(.044,.063,.026),(.176,.220,.086),.22),
            pigment("Grass | faded straw",(.092,.067,.025),(.495,.395,.196),.23),
            pigment("Grass | flowering culm",(.072,.081,.029),(.392,.326,.156),.16),
            pigment("Grass | bronze glumes",(.105,.076,.039),(.494,.373,.205),.19),
            pigment("Wildflowers | leaf",(.018,.047,.016),(.119,.194,.051),.19),
            pigment("Wildflowers | vetch corolla",(.396,.228,.007),(.840,.628,.034),.19),
            pigment("Wildflowers | knapweed florets",(.221,.046,.122),(.580,.151,.367),.17),
            pigment("Wildflowers | involucre",(.036,.052,.026),(.135,.153,.081),.11),
            pigment("Wildflowers | plantain anthers",(.215,.178,.105),(.600,.547,.364),.12),
            pigment("Wildflowers | lavender corolla tips",(.318,.057,.185),(.684,.219,.461),.20),
            pigment("Wildflowers | dark-fringed bracts",(.023,.022,.020),(.109,.093,.073),.10),
            pigment("Pasture | closely grazed fescue",(.078,.122,.035),(.348,.423,.110),.28),
            pigment("Pasture | salt-worn blade tips",(.092,.132,.048),(.344,.407,.154),.24),
            pigment("Pasture | short dry straw",(.138,.114,.047),(.513,.425,.200),.25)]


def grass_clump(rng,blue=False,rough=False):
    g=Geometry()
    count=rng.randint(24,41)
    radius=.062 if blue else .095
    for _ in range(count):
        phi=rng.random()*tau
        dist=radius*sqrt(rng.random())
        pos=(cos(phi)*dist,sin(phi)*dist,-.008)
        az=phi+rng.uniform(-1.,1.)
        long=rng.uniform(.033,.105)*(1.35 if rough else 1)
        height=rng.uniform(.051,.135)*(1.43 if rough else 1)
        w=rng.uniform(.0018,.0036)*(1.45 if not blue else .75)
        u=rng.random()
        mat=2 if u<(.24 if rough else .11) else (1 if blue or u<.32 else 0)
        if mat==2 and rng.random()<.68:
            height*=.42; long*=1.35
        g.blade(pos,az,long,height,w,rng.uniform(.10,.35),mat,rng,rng.uniform(.75,1.))
    return g


def spike(rng):
    # Loose, unilateral Brachypodium raceme with angled, alternating spikelets.
    g=grass_clump(rng,rough=True)
    for _ in range(rng.randint(2,4)):
        x=rng.uniform(-.045,.045); y=rng.uniform(-.05,.05)
        h=rng.uniform(.27,.52)
        bend=rng.uniform(.022,.082)
        p=(x,y,-.005)
        at=(x+bend*.18,y+.006,h*.54)
        q=(x+bend,y+.012,h*.90)
        g.stem(p,at,.00165,.00115,3); g.stem(at,q,.00115,.00080,3)
        g.blade((at[0],at[1],at[2]-.03),rng.random()*tau,.089,.072,.0035,.32,0,rng)
        tilt=rng.uniform(.5,1.1)
        last=q
        for j in range(rng.randint(5,8)):
            to=(last[0]+.0058,last[1]+.0007,last[2]+.0062*tilt)
            g.stem(last,to,.00078,.00059,3,3)
            side=-1 if j%2 else 1
            lx=to[0]+rng.uniform(.009,.018)
            ly=to[1]+side*rng.uniform(.002,.009)
            lz=to[2]+rng.uniform(.007,.016)
            g.stem(to,(lx,ly,lz),.0015,.0003,4,4,rng.uniform(.65,1.0))
            g.stem((lx,ly,lz),(lx+.003,ly+side*.001,lz+.004),.00032,.00005,2,3)
            last=to
    return g


def vetch(rng):
    g=Geometry()
    for i in range(rng.randint(5,9)):
        az=rng.random()*tau
        l=rng.uniform(.04,.10)
        x=l*cos(az); y=l*sin(az)
        z=rng.uniform(.04,.11)
        g.stem((0,0,0),(x,y,z),.0019,.0008,5)
        for j in range(2,6):
            t=j/7
            for sign in (-1,1):
                g.blade((x*t,y*t,z*t),az+sign*.80,.014,.009,.0038,.8,5,rng,leaf=True)
        if i%2==0:
            for j in range(5):
                a=tau*j/5+rng.uniform(-.20,.20)
                xx=x+.0055*cos(a); yy=y+.0055*sin(a)
                zz=z+rng.uniform(-.003,.003)
                g.ellipsoid((xx,yy,zz),(.006,.0038,.0043),6,3,5,a)
                g.ellipsoid((xx+cos(a)*.003,yy+sin(a)*.003,zz+.0041),
                            (.0031,.0044,.0039),6,3,5,a,1.)
    return g


def knapweed(rng):
    g=Geometry()
    for i in range(rng.randint(2,4)):
        az=rng.random()*tau
        l=rng.uniform(.028,.088)
        x=l*cos(az); y=l*sin(az); z=rng.uniform(.19,.33)
        crotch=(x*.33,y*.33,z*.58)
        g.stem((0,0,0),crotch,.0023,.00135,5)
        g.stem(crotch,(x,y,z),.00135,.0010,5)
        for j in range(3):
            f=rng.uniform(.18,.77)
            g.blade((x*f,y*f,z*f),rng.random()*tau,.032,.025,.0058,.6,5,rng,leaf=True)
        r=rng.uniform(.0078,.011)
        head_begin=len(g.verts)
        g.ellipsoid((x,y,z),(r*.80,r*.80,r),8,7,12)
        fine=random.Random(int((az+tau)*8243)+i*29)
        # Imbricate, dark-tipped bracts distinguish the base of C. nigra from a thistle.
        for j in range(34):
            h=(j+.5)/34*1.55-.78
            a=j*2.39996
            rr=r*.804*sqrt(1-h*h)
            side=Vector((-sin(a),cos(a),0))
            out=Vector((cos(a),sin(a),0))
            centre=Vector((x+cos(a)*rr,y+sin(a)*rr,z+h*r))
            # Thin, overlapping scales carry a dark fringed edge. A fringe can
            # project beyond the silhouette without turning each bract into a bead.
            low=g.point(centre+Vector((0,0,-.25*r))-.055*r*out,.66)
            left=g.point(centre-.20*r*side,.75)
            middle=g.point(centre+.045*r*out+Vector((0,0,.06*r)),.87)
            right=g.point(centre+.20*r*side,.72)
            top=g.point(centre+.085*r*out+Vector((0,0,.24*r)),.63)
            g.polygon((low,left,middle,right),8)
            g.polygon((left,top,middle),11);g.polygon((middle,top,right),11)
            for sign in (-1,1):
                for jj in range(3):
                    t=(jj+.25)/3
                    foot=centre+side*(sign*.18*r*(1-t))+out*(.07*r)+Vector((0,0,.03*r+.16*r*t))
                    end=foot+out*(.065*r)+side*(sign*.115*r)+Vector((0,0,.079*r))
                    a0=g.point(foot-side*.018*r,.57);b0=g.point(foot+side*.018*r,.59)
                    c0=g.point(end,.82)
                    g.polygon((a0,b0,c0),11)
        petals_begin=len(g.verts)
        for j in range(38):
            a=j*2.39996+.41
            rr=r*sqrt((j+.5)/38)
            pp=(x+rr*.56*cos(a),y+rr*.56*sin(a),z+r*.68)
            reach=rr*(.6+fine.random()*.70)+.002
            tip=(x+reach*cos(a),y+reach*sin(a),z+r*(1.57+.51*(1-rr/r)))
            g.stem(pp,tip,.00078,.00057,7,4,fine.uniform(.75,1.))
            for sign in (-1,1):
                fl=a+sign*.54
                l=fine.uniform(.0027,.0053)
                g.stem(tip,(tip[0]+l*cos(fl),tip[1]+l*sin(fl),tip[2]+l*.72),.00074,.00013,
                       10 if j%3 else 7,3,fine.uniform(.74,1.))
        # Outer florets open sideways at different stages. Their diverging lobes
        # break up the even outline of the dense central disc.
        opening=fine.uniform(.65,1.18)
        for j in range(17):
            a=tau*j/17+fine.uniform(-.11,.11)
            bx=x+.64*r*cos(a);by=y+.64*r*sin(a)
            mid=(x+r*cos(a),y+r*sin(a),z+r*fine.uniform(1.23,1.57))
            g.stem((bx,by,z+.54*r),mid,.00092,.00068,7,4)
            for off in (-.32,.08,.33):
                ray=a+off+fine.uniform(-.10,.10)
                length=r*opening*fine.uniform(.48,1.04)
                bend=(mid[0]+length*.48*cos(ray),mid[1]+length*.48*sin(ray),
                      mid[2]+r*fine.uniform(.23,.43))
                tip=(mid[0]+length*cos(ray+.15),mid[1]+length*sin(ray+.15),
                     bend[2]+r*fine.uniform(-.21,.26))
                g.stem(mid,bend,.00076,.00066,10,3,fine.uniform(.77,.99))
                g.stem(bend,tip,.00067,.00009,10,3,fine.uniform(.90,1.))
        for j in range(32):
            ph=tau*(j*.61803398875)
            radial=sqrt((j+.5)/32)
            rr=r*radial
            pp=(x+rr*.60*cos(ph),y+rr*.60*sin(ph),z+r*.72)
            ll=rr+rng.uniform(.0008,.0034)
            dest=(x+ll*cos(ph),y+ll*sin(ph),z+r*(1.57+.35*(1-radial))+rng.uniform(-.0015,.0015))
            g.stem(pp,dest,.00081,.00063,7,3,rng.uniform(.7,1.))
            if j%2==0:
                for s in (-1,1):
                    ph2=ph+s*.65
                    g.stem(dest,(dest[0]+.0035*cos(ph2),dest[1]+.0035*sin(ph2),
                                 dest[2]+.0026),.00058,.00012,7,3)
        # A single branching plant has opening buds, fully rayed disks and
        # wind-leaning mature blooms. Each disk sits on its own stem tangent.
        openness=(1.08,.47,1.19,.78)[i]*fine.uniform(.92,1.09)
        lean=(.24,-.43,.39,-.21)[i]+fine.uniform(-.075,.075)
        rotation=Quaternion((-sin(az+.47),cos(az+.47),0),lean)
        pivot=Vector((x,y,z-.82*r))
        for k in range(head_begin,len(g.verts)):
            vx,vy,vz=g.verts[k]
            if k>=petals_begin:
                dx=vx-x;dy=vy-y
                angle=atan2(dy,dx)
                f=max(0,min(1.4,(vz-z-.62*r)/(1.39*r)))
                spread=(.90+.97*(openness-.78)*f)*(1+.085*sin(angle*3.0+az)*f)
                vx=x+dx*spread
                vy=y+dy*spread
                radial=hypot(dx,dy)/r
                dz=(vz-z-.57*r)*(.43+.49*openness)
                # Open rays fall just outside the dome. The unopened head is compact.
                vz=z+.57*r+dz-(max(0,radial-.78)**1.25)*.48*r*openness
            g.verts[k]=tuple(pivot+rotation@(Vector((vx,vy,vz))-pivot))
    return g


def plantain(rng):
    g=Geometry()
    for i in range(10):
        a=rng.random()*tau
        g.blade((0,0,0),a,rng.uniform(.033,.082),rng.uniform(.015,.051),rng.uniform(.004,.008),
                .62,5,rng,leaf=True)
    for i in range(rng.randint(2,4)):
        a=rng.random()*tau
        x=.024*cos(a); y=.024*sin(a); z=rng.uniform(.105,.205)
        g.stem((0,0,0),(x,y,z),.0013,.0009,5)
        g.ellipsoid((x,y,z+.011),(.0039,.0040,.0135),8,5,6)
        for j in range(8):
            az=tau*j/8
            g.ellipsoid((x+.0042*cos(az),y+.0042*sin(az),z+.009+(.001 if j%2 else 0)),
                        (.0018,.0017,.0014),9,3,4)
    return g


def clipped_sward(rng,variant=0):
    """Several short, interlocking mats of grazed grass, clover and dry leaf tips."""
    g=Geometry()
    # Botanical scale is centimetres. Distributed roots avoid a ring of identical clumps.
    for i in range(148):
        a=rng.random()*tau
        d=.259*sqrt(rng.random())
        px=d*cos(a);py=.80*d*sin(a)
        az=a+rng.uniform(-.86,.86)
        green=rng.choices((12,13,14),weights=((.74,.21,.05),(.54,.36,.10),(.40,.35,.25))[variant])[0]
        length=rng.uniform(.013,.043)
        height=rng.uniform(.020,.057)
        width=rng.uniform(.0016,.0033)
        g.blade((px,py,-.005),az,length,height,width,rng.uniform(.25,.66),
                green,rng,rng.uniform(.79,1))
    for i in range(12):
        a=rng.uniform(0,tau);d=.22*sqrt(rng.random())
        root=(d*cos(a),d*sin(a)*.78,.001)
        az=rng.random()*tau
        for j in range(3):
            g.blade(root,az+j*tau/3,.015,.009,.0046,.72,5,rng,.89,leaf=True)
    return g


def prototypes():
    collection=bpy.data.collections.new("Specimens | South Downs chalk grassland")
    materials=palette()
    # Alphabetical object order supplies deterministic Collection Info instance indices.
    specs=[]
    for i in range(9):
        specs.append(('Sward',lambda r,j=i: grass_clump(r,blue=(j in (1,4,7)),rough=(j in (3,6,8)))))
    specs+=([('Tor-grass in seed',spike)]*3+[('Horseshoe vetch',vetch)]*2
            +[('Common knapweed',knapweed)]*2+[('Ribwort plantain',plantain)]*2
            +[('Fine grazed fescue and clover',lambda r,k=k: clipped_sward(r,k)) for k in range(3)])
    for i,(name,ctor) in enumerate(specs):
        ctor(random.Random(1483+i*721)).make_object(f"{i:02d} | {name}",collection,materials)
    return collection


def instance_group(library):
    tree=bpy.data.node_groups.new("Grassland | instance botanical specimens","GeometryNodeTree")
    tree.interface.new_socket(name="Geometry",in_out='INPUT',socket_type='NodeSocketGeometry')
    wind=tree.interface.new_socket(name="Breeze strength",in_out='INPUT',socket_type='NodeSocketFloat')
    wind.default_value=.19
    wind.min_value=0.
    wind.max_value=.6
    wind.description="Maximum additional flex in radians under passing gusts"
    tree.interface.new_socket(name="Geometry",in_out='OUTPUT',socket_type='NodeSocketGeometry')
    nodes=tree.nodes
    inp=nodes.new('NodeGroupInput'); inp.location=(-560,250)
    out=nodes.new('NodeGroupOutput'); out.location=(260,220)
    collection=nodes.new('GeometryNodeCollectionInfo'); collection.location=(-550,50)
    collection.inputs['Collection'].default_value=library
    collection.inputs['Separate Children'].default_value=True
    collection.inputs['Reset Children'].default_value=True
    place=nodes.new('GeometryNodeInstanceOnPoints'); place.location=(20,220)
    tree.links.new(inp.outputs['Geometry'],place.inputs['Points'])
    tree.links.new(collection.outputs['Instances'],place.inputs['Instance'])
    place.inputs['Pick Instance'].default_value=True
    for i,(typ,attr,sock) in enumerate([('INT','Species','Instance Index'),
                                        ('FLOAT_VECTOR','Lean','Rotation'),
                                        ('FLOAT_VECTOR','Growth','Scale')]):
        n=nodes.new('GeometryNodeInputNamedAttribute'); n.location=(-295,40-150*i)
        n.data_type=typ
        n.inputs['Name'].default_value=attr
        if sock=='Rotation':
            rotation=n
        else:
            tree.links.new(n.outputs['Attribute'],place.inputs[sock])
    # World-oriented, metre-scale gusts rotate the entire specimen around its root.
    clock=nodes.new('GeometryNodeInputSceneTime');clock.location=(-1160,-665)
    speed=nodes.new('ShaderNodeMath');speed.operation='MULTIPLY';speed.location=(-980,-665)
    speed.inputs[1].default_value=.48
    tree.links.new(clock.outputs['Seconds'],speed.inputs[0])
    pos=nodes.new('GeometryNodeInputPosition');pos.location=(-1120,-490)
    noise=nodes.new('ShaderNodeTexNoise');noise.location=(-770,-495)
    noise.noise_dimensions='4D';noise.inputs['Scale'].default_value=.36
    noise.inputs['Detail'].default_value=1.6
    tree.links.new(pos.outputs['Position'],noise.inputs['Vector'])
    tree.links.new(speed.outputs[0],noise.inputs['W'])
    width=nodes.new('ShaderNodeMapRange');width.location=(-550,-472)
    width.inputs['From Min'].default_value=.15
    width.inputs['From Max'].default_value=.85
    width.inputs['To Min'].default_value=-.47
    width.inputs['To Max'].default_value=.88
    tree.links.new(noise.outputs['Fac'],width.inputs['Value'])
    strength=nodes.new('ShaderNodeMath');strength.operation='MULTIPLY';strength.location=(-335,-462)
    tree.links.new(width.outputs['Result'],strength.inputs[0])
    tree.links.new(inp.outputs['Breeze strength'],strength.inputs[1])
    axis=nodes.new('FunctionNodeAxisAngleToRotation');axis.location=(-125,-467)
    axis.inputs['Axis'].default_value=(-.91,.416,0)
    tree.links.new(strength.outputs[0],axis.inputs['Angle'])
    lean=nodes.new('FunctionNodeRotateRotation');lean.rotation_space='GLOBAL';lean.location=(72,-198)
    tree.links.new(axis.outputs['Rotation'],lean.inputs['Rotate By'])
    tree.links.new(rotation.outputs['Attribute'],lean.inputs['Rotation'])
    tree.links.new(lean.outputs['Rotation'],place.inputs['Rotation'])
    place.location=(306,210);out.location=(543,219)
    tree.links.new(place.outputs['Instances'],out.inputs['Geometry'])
    return tree


class Ground:
    def __init__(self,terrain):
        self.terrain=terrain
        self.objects=[]
        deps=bpy.context.evaluated_depsgraph_get()
        for ob in bpy.context.scene.objects:
            if ob.type!='MESH' or not ob.name.startswith('Downland'):
                continue
            ev=ob.evaluated_get(deps)
            box=[ev.matrix_world@Vector(q) for q in ev.bound_box]
            self.objects.append((ev,ev.matrix_world.inverted_safe(),
                                 min(p.x for p in box),max(p.x for p in box),
                                 min(p.y for p in box),max(p.y for p in box)))
    def z(self,x,y,d,with_normal=False):
        for ob,inv,x1,x2,y1,y2 in self.objects:
            if x1<=x<=x2 and y1<=y<=y2:
                source=inv@Vector((x,y,550))
                direction=inv.to_3x3()@Vector((0,0,-1))
                hit,loc,normal,face=ob.ray_cast(source,direction,distance=1200)
                if hit and normal.z>.32:
                    height=(ob.matrix_world@loc).z
                    return (height,normal.copy()) if with_normal else height
        if not self.objects:
            height=self.terrain.top_z(x,d)
            return (height,Vector((0,0,1))) if with_normal else height
        return None


def point_object(name,collection,vertices,kinds,angles,scales,tree):
    me=bpy.data.meshes.new(name)
    me.from_pydata(vertices,[],[])
    for name_attr,kind,field,values in [('Species','INT','value',kinds),
                                        ('Lean','FLOAT_VECTOR','vector',angles),
                                        ('Growth','FLOAT_VECTOR','vector',scales)]:
        a=me.attributes.new(name_attr,kind,'POINT')
        a.data.foreach_set(field,values)
    ob=bpy.data.objects.new(name,me)
    collection.objects.link(ob)
    mod=ob.modifiers.new('Native botanical instances','NODES')
    mod.node_group=tree
    return ob


def scatter(terrain,ground,group,root,proposals,seed,title):
    rng=random.Random(seed)
    verts=[]; kinds=[]; angles=[]; scales=[]
    for x,d,local in proposals:
        if d<.075: continue
        edge=terrain.edge_y(x)
        y=edge+d
        road=abs(d-terrain.path_d(x))
        hw=terrain.path_halfwidth(x)
        if road < hw*.89: continue
        if road<hw+.36 and rng.random()>.11: continue
        z=ground.z(x,y,d)
        if z is None: continue
        # Patches of bare ground and taller grass follow exposure at two distinct scales.
        patch=sin(.107*x+.83*d+.69*sin(.54*d+.49*x))*cos(.123*x-.35*d)
        microsite=sin(.44*x-.32*d+1.68*sin(.091*x+.19*d))
        p=rng.random()
        if patch<-.33 and rng.random()<.23: continue
        if p<.128*(.72+.70*max(0,patch)):
            kind=rng.randint(9,11)
        elif .142<p<.175 and microsite>.54 and patch<.52:
            kind=rng.randint(12,13)
        elif .175<=p<.195 and microsite>.70 and patch>-.06:
            kind=rng.randint(14,15)
        elif .195<=p<.211:
            kind=rng.randint(16,17)
        else:
            kind=rng.randint(0,8)
        k=rng.uniform(.62,1.32)*(1+.16*patch)
        if road<hw+.65: k*=.58
        if d<.60: k*=.76
        angle=rng.uniform(0,tau)
        # Tall seed stems drift broadly inland in the southwesterly sea breeze.
        tilt=rng.uniform(-.10,.10)
        lean=rng.uniform(.06,.21) if kind in (9,10,11,14,15) else rng.uniform(-.09,.09)
        verts.append((x,y,z-.002))
        kinds.append(kind)
        angles.extend((tilt,lean,angle))
        scales.extend((k*rng.uniform(.86,1.14),k*rng.uniform(.86,1.14),k*rng.uniform(.86,1.14)))
    if verts:
        point_object(title,root,verts,kinds,angles,scales,group)
    return len(verts)


def margin_proposals(rng):
    # Grass just inside the lip provides an irregular silhouette in either coastal view.
    for i in range(31000):
        x=rng.uniform(-800,4420)
        d=.12+abs(rng.gauss(0,.76))
        yield x,d,False
    for i in range(12000):
        x=rng.uniform(-800,4420)
        yield x,rng.uniform(.5,10),False


def cottage_lane():
    from mathutils.kdtree import KDTree
    lane=next((o for o in bpy.context.scene.objects if o.name.startswith('Cottage lane |')),None)
    if lane is None or len(lane.data.vertices)<4:
        return lambda x,y,buffer:False
    verts=lane.data.vertices
    samples=[]
    for i in range(0,len(verts)-1,2):
        a=lane.matrix_world@verts[i].co; b=lane.matrix_world@verts[i+1].co
        samples.append(((a.x+b.x)*.5,(a.y+b.y)*.5,hypot(a.x-b.x,a.y-b.y)*.5))
    tree=KDTree(len(samples))
    for i,(x,y,width) in enumerate(samples):tree.insert((x,y,0),i)
    tree.balance()
    xmin=min(p[0] for p in samples)-6;xmax=max(p[0] for p in samples)+6
    ymin=min(p[1] for p in samples)-6;ymax=max(p[1] for p in samples)+6
    def occupied(x,y,buffer):
        if -342<=y<=-251:
            footway=-813+.21*(-282-y)+.007*(y+282)**2
            if abs(x-footway)<.72+buffer:
                return True
        if x<xmin or x>xmax or y<ymin or y>ymax:return False
        location,index,distance=tree.find((x,y,0))
        return distance<samples[index][2]+buffer
    return occupied


def cottage_sward(terrain,ground,group,root):
    # The Cuckmere bank seen over the terraces has close, contiguous turf. Its
    # windier margins contain the long flowering stems seen in clifftop close-ups.
    rng=random.Random(724941)
    lane=cottage_lane()
    vertices=[];kinds=[];angles=[];scales=[]
    # A lawn is not a crop planted on a rectilinear grid. Independent, overlapping
    # root mats avoid rows at a shallow camera angle; higher coverage prevents bald spots.
    for _ in range(259000):
        x=rng.uniform(-958,-736)
        y=rng.uniform(-323,-210)
        r=sqrt(((x+850)/100)**2+((y+266)/51)**2)
        if r>1.04:continue
        feather=max(0,min(1,(1.04-r)/.31))
        if rng.random()>feather:continue
        d=y-terrain.edge_y(x)
        if d<15 or lane(x,y,rng.uniform(-.13,.28)):continue
        hit=ground.z(x,y,d,with_normal=True)
        if hit is None:continue
        z,normal=hit
        size=rng.uniform(.78,1.28)
        # Wind-combed texture has a direction even when the grass is close cropped.
        az=rng.uniform(0,tau)
        slope=Vector((0,0,1)).rotation_difference(normal)
        rot=(slope@Quaternion((0,0,1),az)).to_euler()
        vertices.append((x,y,z-.0035))
        island=.5+.26*sin(.095*x+.148*y)+.24*sin(.132*x-.23*y+.73*sin(y*.12))
        lucky=rng.random()*.63+.37*island
        kinds.append(18 if lucky<.35 else (20 if lucky>.66 else 19))
        angles.extend(rot)
        scales.extend((size*rng.uniform(.93,1.18),size*rng.uniform(.89,1.13),rng.uniform(.72,1.23)))
    clipped=group.copy()
    clipped.name='Cropped pasture | short blades in a gentle breeze'
    wind=next(p for p in clipped.interface.items_tree if p.name=='Breeze strength')
    wind.default_value=.027
    resolve_clipped_blades(clipped)
    point_object('Coastguard pasture | close-grazed fescue and clover',root,vertices,kinds,angles,scales,clipped)
    return len(vertices)


def resolve_clipped_blades(tree):
    """Transition centimetre-scale blades into the measured turf relief below pixel size."""
    if any(n.label=='Grass blade resolving distance' for n in tree.nodes):
        return
    nodes=tree.nodes
    place=next(n for n in nodes if n.bl_idname=='GeometryNodeInstanceOnPoints')
    previous=place.inputs['Scale'].links[0].from_socket
    active=nodes.new('GeometryNodeInputActiveCamera');active.location=(-1100,-1010)
    camera=nodes.new('GeometryNodeObjectInfo');camera.location=(-875,-1010)
    tree.links.new(active.outputs['Active Camera'],camera.inputs['Object'])
    pos=next(n for n in nodes if n.bl_idname=='GeometryNodeInputPosition')
    dist=nodes.new('ShaderNodeVectorMath');dist.operation='DISTANCE';dist.location=(-636,-1000)
    tree.links.new(pos.outputs[0],dist.inputs[0]);tree.links.new(camera.outputs['Location'],dist.inputs[1])
    fade=nodes.new('ShaderNodeMapRange');fade.location=(-407,-1000)
    fade.label='Grass blade resolving distance';fade.interpolation_type='SMOOTHERSTEP'
    fade.inputs[1].default_value=4.0;fade.inputs[2].default_value=19
    fade.inputs[3].default_value=1;fade.inputs[4].default_value=.445
    tree.links.new(dist.outputs['Value'],fade.inputs[0])
    scale=nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';scale.location=(-139,-850)
    tree.links.new(previous,scale.inputs[0]);tree.links.new(fade.outputs[0],scale.inputs['Scale'])
    tree.links.new(scale.outputs[0],place.inputs['Scale'])


def dress_cottage_ground():
    """Add resolved blade and clover relief across the grazed west-bank pasture."""
    from pathlib import Path
    from coast import group
    mat=bpy.data.materials['Chalk downland | grazed turf and sheep paths']
    tree=mat.node_tree
    if any(n.label=='Close-cropped turf, Cuckmere' for n in tree.nodes):
        return
    g,inp,out=group('The paddock | close-cropped turf and clover',
                    [('Position','Vector'),('Colour','Color'),('Normal','Vector')],
                    [('Colour','Color'),('Normal','Vector')])
    pos=inp['Position']
    survey=Path(__file__).resolve().parent/'assets'/'survey'
    def sample(file,coord,label,clip=False):
        node=g.node('ShaderNodeTexImage',label)
        node.image=bpy.data.images.load(str(survey/file),check_existing=True)
        node.image.colorspace_settings.name='Non-Color'
        node.extension='CLIP' if clip else 'REPEAT'
        g.put(node.inputs[0],coord)
        return node.outputs['Color']
    uv=g.vec('MULTIPLY',g.vec('ADD',pos,(1200,550,0)),(1/2880,1/1770,0))
    mask=g.node('ShaderNodeSeparateColor','Grazed paddock extent')
    g.put(mask.inputs[0],sample('downland-curing.jpg',uv,'Surveyed paddock',True))
    reach=g.f('MULTIPLY',mask.outputs['Green'],
              g.f('SUBTRACT',1,sample('western-paths.png',uv,'Clipped pasture beside the path',True)))
    fine_uv=g.vec('ADD',pos,g.vec('SCALE',g.noise(pos,.23,2.3,color=True),.72))
    grain=sample('grazed-sward.jpg',g.vec('MULTIPLY',fine_uv,(.78,.78,0)),
                 'Short, interwoven blades and clover')
    channels=g.node('ShaderNodeSeparateColor','Blade albedo and relief');g.put(channels.inputs[0],grain)
    blade_tone=g.map(channels.outputs['Red'],.24,.74,.62,1.32,smooth=False)
    tinted=g.vec('SCALE',inp['Colour'],blade_tone)
    g.put(out['Colour'],g.mix(reach,inp['Colour'],tinted,'Microtexture over the summer turf colour'))
    lift=g.node('ShaderNodeBump','Several millimetres of turf relief')
    lift.inputs['Strength'].default_value=.38;lift.inputs['Distance'].default_value=.012
    g.put(lift.inputs['Height'],channels.outputs['Green'])
    normal=g.node('ShaderNodeMix');normal.data_type='VECTOR'
    g.put(normal.inputs[0],reach);g.put(normal.inputs[4],inp['Normal']);g.put(normal.inputs[5],lift.outputs['Normal'])
    g.put(out['Normal'],normal.outputs[1]);g.arrange()
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    raw=bs.inputs['Base Color'].links[0].from_socket
    previous=bs.inputs['Normal'].links[0].from_socket
    node=tree.nodes.new('ShaderNodeGroup');node.node_tree=g.tree;node.label='Close-cropped turf, Cuckmere'
    node.location=(bs.location.x-220,bs.location.y+650)
    p=tree.nodes.new('ShaderNodeNewGeometry');p.location=(node.location.x-180,node.location.y+220)
    tree.links.new(p.outputs['Position'],node.inputs['Position'])
    tree.links.new(raw,node.inputs['Colour']);tree.links.new(previous,node.inputs['Normal'])
    tree.links.new(node.outputs['Colour'],bs.inputs['Base Color'])
    tree.links.new(node.outputs['Normal'],bs.inputs['Normal'])


def field_proposals(rng,x,d,terrain):
    # Dense central ellipse, feathered outer sampling avoids a hard scatter boundary.
    # Compute offsets in ground metres before converting to the changing lip baseline.
    y=terrain.edge_y(x)+d
    for count,sigma_x,sigma_y in [(27500,7.5,5.),(18000,22.,10.),(6800,45.,18.)]:
        for i in range(count):
            px=x+rng.gauss(0,sigma_x)
            py=y+rng.gauss(0,sigma_y)
            yield px,py-terrain.edge_y(px),True


def fulmar_mesh(collection,materials):
    g=Geometry()
    g.ellipsoid((0,0,0),(.195,.055,.060),0,6,10)
    g.ellipsoid((.149,0,.030),(.077,.049,.050),0,5,9)
    g.ellipsoid((.217,0,.025),(.042,.022,.018),3,4,7)
    for side in (-1,1):
        g.ellipsoid((.173,side*.044,.042),(.008,.004,.007),2,3,6)
        rows=[]
        for y,x,z,chord,thickness in [(0.01,.032,.015,.18,.038),(.15,.051,.04,.187,.026),
                    (.285,.094,.058,.157,.020),(.395,.079,.066,.113,.013),
                    (.492,.044,.044,.069,.009),(.55,-.009,.033,.014,.005)]:
            chordback=x-chord
            extra=.010 if side==1 else -.009
            y=side*y; z+=abs(y)*extra
            rows.append([g.point((x,y,z),.88),g.point((x-chord*.34,y,z+thickness),.81),
                         g.point((chordback,y,z-.004),.82),g.point((x-chord*.31,y,z-.010),.91)])
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            for k in range(4):
                ids=[a[k],b[k],b[(k+1)%4],a[(k+1)%4]]
                if side==1: ids.reverse()
                g.polygon(ids,(2 if j==4 else 1) if k<2 else 0)
        # Narrow individual overlapping flight feathers near the tip.
        for j in range(4):
            y=side*(.397+j*.033)
            tip=(.00-j*.011,side*(.509+j*.016),.037-j*.0011)
            a=g.point((.042,y,.049)); b=g.point((-.022,y,.047)); c=g.point(tip)
            g.polygon((a,c,b),2)
    g.ellipsoid((-.164,0,.002),(.112,.064,.018),1,4,9)
    return g.make_object('Fulmar | coastal glider source',collection,materials)


def birds(terrain,root):
    mats=[pigment("Fulmar | warm ivory",(.31,.33,.33),(.71,.72,.68),.03),
          pigment("Fulmar | pearl grey",(.127,.149,.159),(.337,.388,.412),.02),
          pigment("Fulmar | primaries and eye",(.030,.036,.041),(.122,.137,.145),0),
          pigment("Fulmar | bill",(.144,.114,.055),(.42,.337,.177),0)]
    col=bpy.data.collections.new('Fulmars | lift along the chalk')
    root.children.link(col)
    base=fulmar_mesh(col,mats)
    r=random.Random(86)
    for i,(x,off,h,direction) in enumerate([(268,31,38,1),(305,26,41,-1),
                (1195,41,31,1),(1814,60,47,-1),(2780,25,26,1),(3216,35,36,-1),(3246,28,39,-1)]):
        ob=base if i==0 else bpy.data.objects.new(f"Fulmar {i+1:02d} | gliding",base.data)
        if i: col.objects.link(ob)
        else: ob.name="Fulmar 01 | gliding"
        ob.scale=(1,1,1)
        y=terrain.edge_y(x)-off
        phase=r.uniform(0,tau)
        # Wind-lifted, banking glide with an authored six-second path.
        for frame,sec in [(1,0),(73,3),(145,6)]:
            ob.location=(x+direction*7.6*sec,y+sin(sec*.45+phase)*3,h+1.2*sin(sec*.53+phase))
            ob.rotation_euler=(.17*sin(phase+sec*.40),-.057*cos(phase+sec*.53),
                              (0 if direction==1 else pi)+.13*cos(sec*.45+phase))
            ob.keyframe_insert(data_path="location",frame=frame)
            ob.keyframe_insert(data_path="rotation_euler",frame=frame)
        if ob.animation_data and ob.animation_data.action:
            ob.animation_data.action.name=f'Fulmar {i+1:02d} | soaring flight'
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)


def plant_camera():
    """Frame a living knapweed specimen on the Seaford bank against the chalk coastline."""
    import terrain
    from mathutils import Euler
    root=bpy.data.collections['Chalk grassland | living detail']
    library=bpy.data.collections['Specimens | South Downs chalk grassland']
    botanical_group=bpy.data.node_groups['Grassland | instance botanical specimens']
    ground=Ground(terrain)
    bed=root.objects.get('Herb-rich downland | -825 m')
    if bed is None:
        scatter(terrain,ground,botanical_group,root,
                field_proposals(random.Random(7114),-825,3.4,terrain),3321,
                'Herb-rich downland | -825 m')
        bed=root.objects['Herb-rich downland | -825 m']
    import numpy as np
    mesh=bed.data
    preferred=Vector((-831.615,-552.598,25.543))
    species=mesh.attributes['Species'].data
    growth=mesh.attributes['Growth'].data
    lean=mesh.attributes['Lean'].data
    sources=sorted(library.objects,key=lambda ob:ob.name)
    tips=[max(source.data.vertices,key=lambda point:point.co.z).co.copy() for source in sources]
    xyz=np.empty(len(mesh.vertices)*3,dtype='f4')
    mesh.vertices.foreach_get('co',xyz)
    xyz=xyz.reshape(-1,3)
    kinds=np.empty(len(species),dtype='i4')
    species.foreach_get('value',kinds)
    sizes=np.empty(len(growth)*3,dtype='f4')
    growth.foreach_get('vector',sizes)
    sizes=sizes.reshape(-1,3)
    tops=xyz[:,2]+sizes[:,2]*np.array([top.z for top in tips])[kinds]
    proposals=[]
    distance=1.75
    # Hold the distant coast steady and rank living stems by their view past
    # nearby vegetation. This remains valid when a new survey changes a flower's height.
    for i in np.where((kinds==14)|(kinds==15))[0]:
        base=Vector(xyz[i])
        tip=tips[kinds[i]]
        size=Vector(sizes[i])
        head=base+Euler(tuple(lean[i].vector)).to_quaternion()@Vector(
            (tip.x*size.x,tip.y*size.y,tip.z*size.z))
        separation=(base-preferred).length
        if separation>28 or head.z-base.z<.26:
            continue
        for heading in (.34,.37,.399,.427):
            ca,sa=cos(heading),sin(heading)
            location=head-Vector((ca,sa,0))*distance
            location.z=head.z+distance*.061
            soil=ground.z(location.x,location.y,location.y-terrain.edge_y(location.x))
            if soil is None:
                continue
            clearance=location.z-soil
            if clearance<.18:
                continue
            vx=xyz[:,0]-location.x
            vy=xyz[:,1]-location.y
            forward=vx*ca+vy*sa
            sideways=-vx*sa+vy*ca
            crossing=((forward>-.025)&(forward<distance-.12)&(abs(sideways)<.065)
                      &(tops>location.z-.061*forward-.04))
            crowded=float(np.sum(np.clip(1-forward[crossing]/distance,.2,1)))
            score=(crowded*3.1+.08*separation+.18*abs(heading-.37)
                   +3.0*max(0,.32-clearance)-.30*(head.z-base.z))
            proposals.append((score,head,location,heading))
    if not proposals:
        raise ValueError('No visible flowering knapweed in the western botanical study')
    score,head,location,heading=min(proposals,key=lambda item:item[0])
    name='10 | Knapweed above the Channel'
    camera_data=bpy.data.cameras.new(name)
    camera_data.clip_start=.035;camera_data.clip_end=180000
    camera_data.display_size=.20;camera_data.lens=91;camera_data.shift_x=.115
    cam=bpy.data.objects.new(name,camera_data)
    cameras=bpy.data.collections.get('Photography | stills and flight')
    (cameras or bpy.context.scene.collection).objects.link(cam)
    cam.location=location
    direction=Vector((cos(heading),sin(heading),-.032))
    cam.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
    camera_data.dof.use_dof=True
    camera_data.dof.aperture_fstop=16
    camera_data.dof.focus_distance=(head-cam.location).length
    camera_data.dof.aperture_blades=9
    cam['Print format']='4:3 landscape. For example 3200 by 2400 pixels.'
    cam['Subject']='Common knapweed (Centaurea nigra), above the western bank of Cuckmere Haven.'
    return cam


def build(anchors=None):
    import terrain
    if anchors is None:
        anchors=[(300,4.5),(3300,4.5)]
    root=bpy.data.collections.new("Chalk grassland | living detail")
    bpy.context.scene.collection.children.link(root)
    prototypes_collection=prototypes()
    group=instance_group(prototypes_collection)
    ground=Ground(terrain)
    print(f"Grassland: using {len(ground.objects)} downland mesh surfaces",flush=True)
    total=scatter(terrain,ground,group,root,margin_proposals(random.Random(9081)),9082,
                  'Sea wind | rolling cliff margin')
    camera_clearings=list(anchors)
    for i,(x,d) in enumerate(anchors):
        if -1100<x<-690 and d>85:
            total+=cottage_sward(terrain,ground,group,root)
            camera_clearings.extend((xx,-265-terrain.edge_y(xx)) for xx in (-860,-838,-811,-783))
            continue
        total+=scatter(terrain,ground,group,root,field_proposals(random.Random(7111+i),x,d,terrain),
                       3318+i,f'Herb-rich downland | {x:.0f} m')
    import field_camera
    field_camera.add(root,terrain,group,camera_clearings)
    birds(terrain,root)
    print(f"Grassland: {total:,} botanical instances across {len(anchors)} meadow studies and coast",flush=True)
    return root
