"""Georeferenced scrub and hedgerows in the Sussex downland.

The 4 m height atlas derives from Environment Agency 2022 first-return DSM
minus DTM, masked with July 2024 Copernicus Sentinel-2 summer reflectance. Native 3D hawthorn, blackthorn and gorse specimens are
original artistic reconstructions. Coordinates are in terrain.py world metres.
"""
import math
from pathlib import Path
import random

import bpy
import numpy as np
from mathutils import Vector

import details


def surveyed_canopy():
    name=Path(__file__).resolve().parent/'assets'/'survey'/'first-return-canopy.png'
    atlas=bpy.data.images.load(str(name),check_existing=True)
    atlas.colorspace_settings.name='Non-Color'
    width,height=atlas.size[:]
    data=np.empty(width*height*4,dtype='f4')
    atlas.pixels.foreach_get(data)
    # Blender stores the bottom raster row first. Model-space Y is northward.
    fields=data.reshape(height,width,4)
    return atlas,fields

def stippled_canopy(name,lo,hi):
    mat=details.pigment(name,lo,hi,.105)
    tree=mat.node_tree
    shade=next(n for n in tree.nodes if n.type=='MIX_RGB')
    attr=next(n for n in tree.nodes if n.type=='ATTRIBUTE')
    pos=tree.nodes.new('ShaderNodeNewGeometry');pos.location=(-1020,-225)
    noise=tree.nodes.new('ShaderNodeTexNoise');noise.location=(-790,-240)
    noise.inputs['Scale'].default_value=24
    noise.inputs['Detail'].default_value=2.3
    tree.links.new(pos.outputs['Position'],noise.inputs['Vector'])
    cr=tree.nodes.new('ShaderNodeValToRGB');cr.location=(-540,-202)
    cr.color_ramp.elements[0].position=.31
    cr.color_ramp.elements[0].color=(.08,.08,.08,1)
    cr.color_ramp.elements[1].position=.69
    cr.color_ramp.elements[1].color=(1,1,1,1)
    tree.links.new(noise.outputs['Fac'],cr.inputs[0])
    comb=tree.nodes.new('ShaderNodeMath');comb.operation='MULTIPLY';comb.location=(-332,-76)
    tree.links.new(cr.outputs['Color'],comb.inputs[0])
    tree.links.new(attr.outputs['Fac'],comb.inputs[1])
    tree.links.new(comb.outputs[0],shade.inputs[0])
    bump=tree.nodes.new('ShaderNodeBump');bump.location=(-274,-270)
    bump.inputs['Strength'].default_value=.28
    bump.inputs['Distance'].default_value=.025
    tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    pr=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    tree.links.new(bump.outputs[0],pr.inputs['Normal'])
    return mat


def leaf(g,p,az,length,width,t,mat,curled=False):
    """Single folded leaf or gorse spray, with a lifted midrib."""
    x,y,z=p
    dx,dy=math.cos(az),math.sin(az)
    h=length*(.40 if curled else .24)
    b=g.point((x,y,z),t*.56)
    a=g.point((x+length*.49*dx-width*dy,y+length*.49*dy+width*dx,z+h*.64),t*.84)
    c=g.point((x+length*.48*dx+width*dy,y+length*.48*dy-width*dx,z+h*.50),t*.72)
    m=g.point((x+length*.48*dx,y+length*.48*dy,z+h*.7+width*.28),t)
    tip=g.point((x+length*dx,y+length*dy,z+h),t*.88)
    g.polygon((b,m,a),mat);g.polygon((b,c,m),mat)
    g.polygon((a,m,tip),mat);g.polygon((m,c,tip),mat)


def crown(g,rng,centre,axes,species):
    """Intersecting leaf sprays clothe the branch ends, with a genuinely leafy outline."""
    x,y,z=centre;rx,ry,rz=axes
    phase=[rng.uniform(0,2*math.pi) for _ in range(4)]
    def wrap(az,el):
        ca=math.cos(az);sa=math.sin(az);ce=math.cos(el);se=math.sin(el)
        rim=1+.14*math.sin(az*3+phase[0]+el*2)*ce+.09*math.cos(az*5-phase[1]-el*4)*ce+.07*math.sin(el*5+az*3+phase[2])*ce
        return (x+rx*ca*ce*rim,y+ry*sa*ce*rim,z+rz*se*(1+.14*math.sin(az*4+phase[3])*ce))
    for j in range(79 if species!=2 else 86):
        el=math.asin(rng.uniform(-1,1));az=rng.uniform(0,math.tau)
        centre_vec=Vector(centre)
        exposed=rng.random()**.48
        outer=Vector(wrap(az,el))
        p=centre_vec.lerp(outer,exposed)
        direction=az+rng.uniform(-1.13,1.13)
        ll=rng.uniform(.063,.157) if species!=2 else rng.uniform(.056,.145)
        tip=p+Vector((math.cos(direction)*ll,math.sin(direction)*ll,ll*rng.uniform(-.36,1.06)))
        g.stem(p,tip,.0022,.00053,0,3,rng.uniform(.42,.86))
        count=5 if species==2 else 4
        for side in (-1,1):
            for n in range(count):
                q=p.lerp(tip,(n+.55)/(count+.15)+rng.uniform(-.056,.056))
                az1=direction+side*rng.uniform(.71,1.68)
                ln=rng.uniform(.027,.061) if species!=2 else rng.uniform(.028,.061)
                wi=ln*rng.uniform(.23,.36) if species!=2 else ln*rng.uniform(.077,.105)
                mat=(4+species) if rng.random()<.86 else (species+1)
                leaf(g,q,az1,ln,wi,rng.uniform(.56,1),mat,True)
        if species==2 and rng.random()<.038:
            g.ellipsoid(tip,(.009,.006,.0067),7,3,4,az)


def make_shrub(name,col,mats,seed,species):
    g=details.Geometry();rng=random.Random(seed)
    count=[9,8,11][species]
    scale=[1.02,1.22,.82][species]
    for i in range(count):
        az=math.tau*(i+.32*rng.random())/count
        vx=math.cos(az);vy=math.sin(az)
        amount=rng.uniform(.27,1.02)
        base=Vector((rng.uniform(-.20,.18),rng.uniform(-.14,.18),-.06))
        p1=base+Vector((.21*vx,.18*vy,.24))*scale
        p2=p1+Vector((.32*vx*amount,.28*vy*amount,.36*(1.21-amount*.25)))*scale
        p3=p2+Vector((vx*.27*amount+.09,vy*.26*amount+.03,.27*rng.uniform(.6,1.34)))*scale
        for a,b,ra,rb in [(base,p1,.030,.021),(p1,p2,.021,.014),(p2,p3,.014,.008)]:
            g.stem(a,b,ra*scale,rb*scale,0,5)
        if i%3!=1 or species==2:
            lower=p1.lerp(p2,rng.uniform(.18,.8))
            end=lower+Vector((vx*rng.uniform(.25,.41),vy*rng.uniform(.22,.37),
                              rng.uniform(-.073,.073)))*scale
            g.stem(lower,end,.011,.0037,0,4)
            r=rng.uniform(.185,.345)*scale
            crown(g,rng,end,(r*1.13,r*.98,r*.93),species)
        for j in range(3):
            da=az+(j-1)*rng.uniform(.59,1.12)
            up=rng.uniform(.08,.30) if j else rng.uniform(-.10,.08)
            length=rng.uniform(.10,.35)*(1.14 if species!=2 else .89)
            end=p3+Vector((math.cos(da)*length+.04,math.sin(da)*length+.025,up))*scale
            g.stem(p3,end,.011*scale,.005*scale,0,4)
            r=rng.uniform(.20,.35)*scale
            crown(g,rng,end,(r*rng.uniform(.89,1.16),r*rng.uniform(.84,1.12),
                             r*rng.uniform(.69,1.03)),species)
    # Crown at centre prevents annular silhouettes, but preserves gaps under leaders.
    for i in range(4):
        q=Vector((rng.uniform(-.20,.26)*scale,rng.uniform(-.2,.20)*scale,
                  rng.uniform(.82,1.12)*scale))
        r=rng.uniform(.22,.32)*scale
        crown(g,rng,q,(r,r*.94,r*.91),species)
    ob=g.make_object(name,col,mats)
    for polygon in ob.data.polygons:
        if 1<=polygon.material_index<=3:
            polygon.use_smooth=True
    return ob


def library():
    col=bpy.data.collections.new('Specimens | Sussex coastal scrub')
    mats=[details.pigment("Scrub | lichened bark",(.043,.034,.023),(.181,.150,.106),0)]
    palette=[("Blackthorn",(.020,.031,.014),(.173,.216,.101)),
             ("Hawthorn",(.026,.040,.017),(.207,.245,.119)),
             ("Gorse",(.037,.046,.014),(.216,.214,.088))]
    for name,lo,hi in palette:
        mats.append(stippled_canopy(f"Scrub | {name} canopy",lo,hi))
    for name,lo,hi in palette:
        m=details.pigment(f"Scrub | {name} leaf",tuple(k*1.48 for k in lo),
                          tuple(k*1.43 for k in hi),.29)
        # Waxy, skylit laminae and thin leaf transmission prevent distant thickets
        # from condensing into uniformly black silhouettes in direct coast light.
        t=m.node_tree
        pr=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
        pr.inputs['Roughness'].default_value=.53 if name!='Gorse' else .62
        pr.inputs['Specular IOR Level'].default_value=.39
        pr.inputs['Coat Weight'].default_value=.11
        pr.inputs['Coat Roughness'].default_value=.35
        out=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
        normal=out.inputs['Surface'].links[0].from_socket
        path=t.nodes.new('ShaderNodeLightPath');path.location=(176,-320)
        strength=t.nodes.new('ShaderNodeMath');strength.operation='MULTIPLY';strength.location=(383,-300)
        strength.inputs[1].default_value=.54
        t.links.new(path.outputs['Is Shadow Ray'],strength.inputs[0])
        thin=t.nodes.new('ShaderNodeBsdfTransparent');thin.location=(393,-91)
        thin.inputs['Color'].default_value=(.76,.84,.65,1)
        blend=t.nodes.new('ShaderNodeMixShader');blend.location=(635,119)
        t.links.new(strength.outputs[0],blend.inputs[0]);t.links.new(normal,blend.inputs[1])
        t.links.new(thin.outputs[0],blend.inputs[2]);t.links.new(blend.outputs[0],out.inputs['Surface'])
        out.location=(870,120)
        mats.append(m)
    mats.append(details.pigment("Gorse | summer blossom",(.252,.127,.013),(.627,.451,.044),.14))
    for i,name in enumerate(["Blackthorn","Hawthorn","Gorse"]):
        for j in range(2):
            make_shrub(f"{2*i+j:02d} | {name}",col,mats,8012+i*400+j*37,i)
    return col


def dress_ground(atlas):
    mat=bpy.data.materials.get('Chalk downland | grazed turf and sheep paths')
    if mat is None: return
    nt=mat.node_tree
    shader=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    base=shader.inputs['Base Color'].links[0].from_socket
    frame=nt.nodes.new('NodeFrame');frame.label='Surveyed thickets and July field colours'
    frame.location=(1350,1700)
    def n(typ,x,y,label):
        v=nt.nodes.new(typ);v.parent=frame;v.location=(x,y);v.label=label;return v
    link=nt.links.new
    pos=n('ShaderNodeNewGeometry',0,400,'Model metres').outputs['Position']
    shift=n('ShaderNodeVectorMath',215,405,'LiDAR tile origin');shift.operation='ADD'
    shift.inputs[1].default_value=(2000,800,0);link(pos,shift.inputs[0])
    uv=n('ShaderNodeVectorMath',435,405,'8.4 by 4 km survey extent');uv.operation='MULTIPLY'
    uv.inputs[1].default_value=(1/8400,1/4000,0);link(shift.outputs[0],uv.inputs[0])
    tex=n('ShaderNodeTexImage',652,400,'First return minus ground height; July grass hue')
    tex.image=atlas;tex.extension='CLIP';link(uv.outputs[0],tex.inputs[0])
    spl=n('ShaderNodeSeparateColor',887,390,'Height, canopy closure and summer drying')
    link(tex.outputs['Color'],spl.inputs[0])
    sheltered=n('ShaderNodeMixRGB',1135,300,'Understorey below the measured canopy')
    link(spl.outputs['Green'],sheltered.inputs[0])
    link(base,sheltered.inputs[1])
    sheltered.inputs[2].default_value=(.099,.126,.054,1)
    link(sheltered.outputs[0],shader.inputs['Base Color'])


def canopy_mesh(fields,terrain,collection):
    # The tall, distant Friston woodland and connected coombe thickets are actual
    # first-return envelopes. Crown height, breaks and field outlines survive aerial views.
    values=fields[::2,::2,0]*(255/12)
    cover=fields[::2,::2,1]
    ny,nx=values.shape
    iy,ix=np.indices(values.shape,dtype='f4')
    x=-1998+8*ix; y=-798+8*iy
    d=y-terrain.edge_y(x)
    inland=np.clip((d-450)/420,0,1)
    # Only the interiors become continuous canopy. Live scrub specimens trace the margins.
    canopy=values*np.clip((cover-.29)/.43,0,1)*inland
    good=(canopy>.65)&(d>470)
    use=(good[:-1,:-1].astype('i1')+good[1:,:-1]+good[:-1,1:]+good[1:,1:])>=2
    j,i=np.where(use)
    if not len(j):return
    faces=np.stack([j*nx+i,j*nx+i+1,(j+1)*nx+i+1,(j+1)*nx+i],axis=1)
    refs,compact=np.unique(faces,return_inverse=True)
    ix2=refs%nx;iy2=refs//nx
    xx=x[iy2,ix2];yy=y[iy2,ix2]
    xx=xx+.68*np.sin(yy*.407+xx*.163);yy=yy+.63*np.sin(xx*.385-yy*.239)
    h=canopy[iy2,ix2]
    zz=terrain.top_z(xx,yy-terrain.edge_y(xx))+np.maximum(.0,h-.43)
    xyz=np.stack((xx,yy,zz),axis=1).astype('f4')
    mat=stippled_canopy('Friston woodland | measured canopy',(.026,.045,.022),(.139,.190,.082))
    ob=terrain._mesh('Friston Forest and inland hedge crowns | first-return envelope',xyz,
                     compact.reshape(-1,4),mat,collection)
    terrain._attribute(ob,'Tissue age',np.clip(.76+.14*np.sin(xx*.067+yy*.11)+.10*np.sin(xx*.33),.46,.99))


def thicket_surfacing(fields,terrain,collection):
    """Measured upper canopy layer, resolving dense tussocks at landscape distance."""
    # The classified first-return layer has 4 m samples. Reconstruct only occupied
    # interiors at 2 m, then cut holes through the canopy so woody margins stay open.
    src=fields[:575,:1820]
    hh=src[:,:,0]*(255/12);cc=src[:,:,1]
    def twice(v):
        q=np.empty((2*v.shape[0]-1,2*v.shape[1]-1),dtype='f4')
        q[::2,::2]=v;q[1::2,::2]=(v[:-1]+v[1:])*.5
        q[:,1::2]=(q[:,:-1:2]+q[:,2::2])*.5
        return q
    h=twice(hh);cover=twice(cc)
    py,px=np.indices(h.shape,dtype='f4')
    x=-1998+px*2;y=-798+py*2
    d=y-terrain.edge_y(x)
    good=(h>.60)&(cover>.38)&(d>40)&(d<950)
    mask=(good[:-1,:-1].astype('i1')+good[1:,:-1]+good[:-1,1:]+good[1:,1:])>=2
    j,i=np.where(mask)
    if not len(j):return
    width=h.shape[1]
    polys=np.stack([j*width+i,j*width+i+1,(j+1)*width+i+1,(j+1)*width+i],axis=1)
    refs,indices=np.unique(polys,return_inverse=True)
    j=refs//width;i=refs%width
    xx=x[j,i];yy=y[j,i]
    xx=xx+.19*np.sin(yy*.53+xx*.348);yy=yy+.19*np.sin(xx*.795-yy*.342)
    occ=np.clip((cover[j,i]-.15)/.65,0,1)
    heights=np.minimum(h[j,i],5.5)
    # Branches under the actual outer leaves share illumination like the
    # continuous olive-brown canopy visible below Haven Brow in summer photographs.
    crown=.13*np.sin(xx*.68+yy*.37)+.095*np.sin(yy*.90-xx*.56)
    z=terrain.top_z(xx,yy-terrain.edge_y(xx))+(np.maximum(.02,heights*.94+.21+crown))*occ
    mat=bpy.data.materials.new('Thicket | light on interwoven hawthorn and gorse')
    mat.diffuse_color=(.162,.167,.088,1);mat.use_nodes=True
    nt=mat.node_tree;nt.nodes.clear()
    def node(kind,x,y,label):
        n=nt.nodes.new(kind);n.location=(x,y);n.label=label;return n
    link=nt.links.new
    pos=node('ShaderNodeNewGeometry',-1140,230,'Actual crown surface').outputs['Position']
    noise=node('ShaderNodeTexNoise',-925,260,'Branches and openings between crowns')
    noise.inputs['Scale'].default_value=.81;noise.inputs['Detail'].default_value=3.2
    noise.inputs['Roughness'].default_value=.64;link(pos,noise.inputs['Vector'])
    color=node('ShaderNodeValToRGB',-635,260,'Leaf, grey twig and warm tip clusters')
    ramp=color.color_ramp
    for k,(f,tint) in enumerate([(.22,(.068,.076,.046)),(.42,(.133,.147,.085)),
                                 (.56,(.176,.180,.115)),(.73,(.231,.225,.148))]):
        el=ramp.elements[k] if k<2 else ramp.elements.new(f);el.position=f;el.color=(*tint,1)
    link(noise.outputs['Fac'],color.inputs[0])
    bs=node('ShaderNodeBsdfPrincipled',-50,310,'Diffuse canopy reflection')
    bs.inputs['Roughness'].default_value=.86;bs.inputs['Specular IOR Level'].default_value=.28
    link(color.outputs[0],bs.inputs['Base Color'])
    relief=node('ShaderNodeBump',-370,170,'Rounded branch silhouettes');relief.inputs['Strength'].default_value=.47
    relief.inputs['Distance'].default_value=.37
    link(noise.outputs['Fac'],relief.inputs['Height']);link(relief.outputs['Normal'],bs.inputs['Normal'])
    holes=node('ShaderNodeMapRange',-620,10,'Canopy windows and woody gaps')
    holes.inputs[1].default_value=.29;holes.inputs[2].default_value=.49
    holes.inputs[3].default_value=.0;holes.inputs[4].default_value=.90
    link(noise.outputs['Fac'],holes.inputs[0])
    view=node('ShaderNodeCameraData',-920,-249,'Landscape viewing distance')
    fade=node('ShaderNodeMapRange',-621,-229,'Transition to real leaf and twig geometry')
    fade.inputs[1].default_value=32;fade.inputs[2].default_value=85
    link(view.outputs['View Distance'],fade.inputs[0])
    mult=node('ShaderNodeMath',-371,-95,'Distant canopy');mult.operation='MULTIPLY'
    link(holes.outputs[0],mult.inputs[0]);link(fade.outputs[0],mult.inputs[1])
    path=node('ShaderNodeLightPath',-640,-490,'Shadows already come from the actual leaves')
    shadow=node('ShaderNodeMath',-361,-314,'Keep understory light');shadow.operation='SUBTRACT'
    shadow.inputs[0].default_value=1;link(path.outputs['Is Shadow Ray'],shadow.inputs[1])
    back=node('ShaderNodeMath',-135,-135,'Crown visibility');back.operation='MULTIPLY'
    link(mult.outputs[0],back.inputs[0]);link(shadow.outputs[0],back.inputs[1])
    transparent=node('ShaderNodeBsdfTransparent',-42,21,'Open spaces between branches')
    mix=node('ShaderNodeMixShader',207,222,'Internal leafy canopy')
    link(back.outputs[0],mix.inputs[0]);link(transparent.outputs[0],mix.inputs[1]);link(bs.outputs[0],mix.inputs[2])
    out=node('ShaderNodeOutputMaterial',418,219,'Thicket');link(mix.outputs[0],out.inputs['Surface'])
    ob=terrain._mesh('Haven Brow and coombes | interwoven woody canopy',
                     np.stack((xx,yy,z),axis=1).astype('f4'),indices.reshape(-1,4),mat,collection)
    return ob


def pattern(rng,fields,terrain):
    # Every 4 m cell is registered to observed canopy. Individual crowns overlap within
    # measured thickets; the abrupt shelter-line on the side of Haven Brow is preserved.
    height=fields[:,:,0]*(255/12)
    cover=fields[:,:,1]
    jj,ii=np.where((height>.32)&(cover>.13))
    for j,i in zip(jj,ii):
        x=-1998+4*i;y=-798+4*j
        d=y-terrain.edge_y(x)
        if d<32 or d>1730 or x>5580 or x<-1540: continue
        if (x+703)**2+(y+278)**2<28**2: continue
        hh=float(height[j,i]); cc=float(cover[j,i])
        if hh>10 and d>850: continue
        # Near walls are often low, broad sea-pruned blackthorn, not tall round trees.
        near=max(0,min(1,(1020-d)/500))
        density=(.59+2.45*near)*min(1,.41+cc*1.45)*min(1.,2.7/max(hh,.2))
        if d>975: density*=.51
        count=int(density)+int(rng.random()<density-int(density))
        for _ in range(count):
            xx=x+rng.uniform(-2.05,2.05);yy=y+rng.uniform(-2.02,2.02)
            # A family of smaller specimens at the margin, with broad, joined taller crowns inside.
            hscale=max(.25,min(3.9,(hh*.70+.25)*rng.uniform(.78,1.19)))
            spread=(.88+.50*hscale+.64*cc)*rng.uniform(.86,1.16)
            kind=2 if hh<1.3 and rng.random()<.47 else (1 if hh>2.8 or rng.random()<.23 else 0)
            yield xx,yy,kind,spread,hscale
    # Windbreaks to either side, open towards the sea-facing facade.
    for cx,cy,spread,n in [(-752,-263,6.8,38),(-735,-247,7.4,31),(-689,-244,6.1,26),
                           (-663,-261,5.5,23),(-762,-285,4.1,14)]:
        for _ in range(n):
            x=cx+rng.gauss(0,spread);y=cy+rng.gauss(0,spread*.58)
            if (x+703)**2+(y+278)**2<27**2:continue
            crown=rng.uniform(.9,1.73)
            yield x,y,rng.choices([0,1,2],weights=[5,3,1])[0],crown*rng.uniform(1.1,1.66),crown

def shrub_group(col):
    group=bpy.data.node_groups.new("Hedgerows | instantiate native scrub","GeometryNodeTree")
    group.interface.new_socket(name="Geometry",in_out='INPUT',socket_type='NodeSocketGeometry')
    group.interface.new_socket(name="Geometry",in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def n(typ,x,y):
        result=group.nodes.new(typ);result.location=(x,y);return result
    data=n('NodeGroupInput',-490,241);out=n('NodeGroupOutput',205,241)
    c=n('GeometryNodeCollectionInfo',-480,42)
    c.inputs['Collection'].default_value=col
    c.inputs['Separate Children'].default_value=True;c.inputs['Reset Children'].default_value=True
    inst=n('GeometryNodeInstanceOnPoints',0,241);inst.inputs['Pick Instance'].default_value=True
    group.links.new(data.outputs[0],inst.inputs['Points']);group.links.new(c.outputs[0],inst.inputs['Instance'])
    for i,(typ,key,sock) in enumerate([('INT','Species','Instance Index'),('FLOAT_VECTOR','Lean','Rotation'),('FLOAT_VECTOR','Growth','Scale')]):
        a=n('GeometryNodeInputNamedAttribute',-245,80-136*i);a.data_type=typ;a.inputs['Name'].default_value=key
        group.links.new(a.outputs['Attribute'],inst.inputs[sock])
    group.links.new(inst.outputs[0],out.inputs[0])
    return group


def build():
    import terrain
    root=bpy.data.collections.new("Field margins | blackthorn, hawthorn and gorse")
    bpy.context.scene.collection.children.link(root)
    atlas,fields=surveyed_canopy()
    dress_ground(atlas)
    canopy_mesh(fields,terrain,root)
    thicket_surfacing(fields,terrain,root)
    lib=library()
    group=shrub_group(lib)
    ground=details.Ground(terrain)
    rng=random.Random(2057001)
    lane=details.cottage_lane()
    verts=[];kinds=[];rot=[];sc=[]
    for x,y,kind,spread,height in pattern(rng,fields,terrain):
        d=y-terrain.edge_y(x)
        if d<3 or abs(d-terrain.path_d(x))<terrain.path_halfwidth(x)+1.4 or lane(x,y,.80*spread):continue
        z=ground.z(x,y,d)
        if z is None or z<6: continue
        verts.append((x,y,z-.07))
        kinds.append(2*kind+rng.randrange(2))
        rot.extend((rng.uniform(-.10,.10),rng.uniform(-.09,.09),rng.uniform(0,math.tau)))
        sc.extend((spread*rng.uniform(.94,1.27),spread*rng.uniform(.85,1.12),height*rng.uniform(.83,1.08)))
    details.point_object("Coombe thickets and field hedges | LiDAR canopy and summer cover",root,
                         verts,kinds,rot,sc,group)
    print(f'Scrub: {len(verts):,} native bushes within 2022 LiDAR canopy / July 2024 Sentinel-2 classification',flush=True)
    return root
