"""Spilling Channel waves, airborne spindrift and rock-contact wakes in local metres."""
from math import pi, tau

import bpy
import numpy as np

from coast import Graph
from terrain import shore_y


LIFE='Wave-set clock'
TRAVEL='Landward excursion (m)'
ENERGY='Aerated crest'
FLUTTER='Lip turbulence (m)'
THROW='Spray arc (m)'
SEED='Spray age offset'


def phase(x,d):
    return d*.355+x*.014+1.65*np.sin(.029*x+.019*d)+2.35*np.sin(.008*x-.014*d)+.51*np.sin(.087*x+.063*d)


def mean_shore(x):
    return sum(shore_y(x+delta) for delta in (-16,-8,0,8,16))/5


def crest_material():
    mat=bpy.data.materials.new('Breaking water | translucent curl to frothing lip');mat.use_nodes=True;mat.diffuse_color=(.33,.48,.45,1)
    t=mat.node_tree;t.nodes.clear();g=Graph(t)
    xyz=g.node('ShaderNodeNewGeometry').outputs['Position']
    a=g.node('ShaderNodeAttribute','Air in the lip and the falling face');a.attribute_name=ENERGY
    roll=g.noise(xyz,1.68,3.2,label='Swirling pockets of water in the roller')
    fine=g.noise(xyz,11.8,3.0,.62,'Sunlit bubbles, torn edges')
    tint=g.mix(roll,(.067,.163,.155,1),(.186,.258,.217,1),'Sediment carried inside the curl')
    v=g.node('ShaderNodeTexVoronoi','Interlocking air pockets');v.feature='DISTANCE_TO_EDGE';v.inputs['Scale'].default_value=3.2
    warp=g.vec('ADD',xyz,g.vec('SCALE',g.noise(xyz,1.34,2.4,color=True),.62))
    g.put(v.inputs['Vector'],warp)
    veins=g.map(v.outputs['Distance'],.016,.21,1,.06)
    broken=g.f('ADD',g.map(roll,.31,.70,-.39,.32),g.f('MULTIPLY',veins,.44))
    bubbles=g.map(g.f('ADD',a.outputs['Fac'],broken),.15,.86,0,1,'Torn foam clinging to the curl')
    channel=g.noise(warp,4.6,2.6,.58,'Wet cavities travelling around foam lobes')
    pore=g.f('ADD',channel,g.f('MULTIPLY',g.f('SUBTRACT',fine,.5),.34))
    bubbles=g.f('MULTIPLY',bubbles,g.map(pore,.315,.52,.13,1,'Small windows through a frothing crest'))
    white=g.mix(g.map(fine,.29,.69,0,1),(.37,.46,.45,1),(.92,.94,.88,1),'Light and shadow in aerated water')
    colour=g.mix(bubbles,tint,white)
    relief=g.f('ADD',g.f('MULTIPLY',roll,.66),g.f('MULTIPLY',veins,.24))
    relief=g.f('ADD',relief,g.f('MULTIPLY',fine,.23))
    b=g.node('ShaderNodeBump','Folded bubble skin');b.inputs['Distance'].default_value=.105;b.inputs['Strength'].default_value=.69
    g.put(b.inputs['Height'],relief)
    bs=g.node('ShaderNodeBsdfPrincipled','Clear water on the back of a spilling breaker');bs.inputs['IOR'].default_value=1.333
    g.put(bs.inputs['Roughness'],g.map(bubbles,0,1,.13,.53));g.put(bs.inputs['Transmission Weight'],g.map(bubbles,0,1,.12,.015))
    g.put(bs.inputs['Normal'],b.outputs['Normal']);g.put(bs.inputs['Base Color'],colour)
    out=g.node('ShaderNodeOutputMaterial');g.put(out.inputs['Surface'],bs.outputs[0]);g.arrange()
    return mat


def spray_material():
    m=bpy.data.materials.new('Spindrift | sunlit saltwater droplets');m.use_nodes=True;m.diffuse_color=(.73,.80,.80,1)
    b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=(.65,.76,.77,1);b.inputs['IOR'].default_value=1.333
    b.inputs['Roughness'].default_value=.145;b.inputs['Transmission Weight'].default_value=.34
    return m


def motion_tree(water=None):
    tree=bpy.data.node_groups.new('Surf | a breaking set crosses the chalk shelf','GeometryNodeTree')
    for direction in ['INPUT','OUTPUT']:tree.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    g=Graph(tree);source=g.node('NodeGroupInput');end=g.node('NodeGroupOutput')
    def read(key):
        n=g.node('GeometryNodeInputNamedAttribute',key);n.data_type='FLOAT';n.inputs['Name'].default_value=key;return n.outputs['Attribute']
    pos=g.node('GeometryNodeInputPosition').outputs[0];xyz=g.node('ShaderNodeSeparateXYZ');g.put(xyz.inputs[0],pos)
    t=g.node('GeometryNodeInputSceneTime').outputs['Seconds']
    age=g.f('FRACT',g.f('ADD',read(LIFE),g.f('MULTIPLY',t,1.02/tau)))
    envelope=g.f('MULTIPLY',g.map(age,.06,.31,0,1,'The wave stands up'),g.map(age,.71,.97,1,0,'The lip dissolves into the wash'))
    gust=g.f('SINE',g.f('ADD',g.f('MULTIPLY',t,3.27),g.f('MULTIPLY',xyz.outputs['X'],2.29)))
    gust=g.f('MULTIPLY',read(FLUTTER),gust)
    lift=g.f('ADD',xyz.outputs['Z'],gust)
    # Each loose bead leaves the crest on its own small ballistic arc.
    flight=g.f('FRACT',g.f('ADD',read(SEED),g.f('MULTIPLY',t,1.76)))
    arc=g.f('MULTIPLY',flight,g.f('SUBTRACT',1,flight))
    lift=g.f('ADD',lift,g.f('MULTIPLY',read(THROW),g.f('MULTIPLY',arc,4.0)))
    z=g.f('ADD',-.84,g.f('MULTIPLY',envelope,g.f('ADD',lift,.84)))
    surge=g.f('ADD',g.f('MULTIPLY',age,read(TRAVEL)),g.f('MULTIPLY',flight,g.f('MULTIPLY',read(THROW),.40)))
    final=g.node('ShaderNodeCombineXYZ');g.put(final.inputs['X'],xyz.outputs['X']);g.put(final.inputs['Y'],g.f('ADD',xyz.outputs['Y'],surge));g.put(final.inputs['Z'],z)
    geometry=source.outputs['Geometry'];target=final.outputs[0]
    if water:
        tree.name='Surf | flatten the backwash onto the moving water'
        ocean=g.node('GeometryNodeObjectInfo','Evaluated water surface');ocean.inputs['Object'].default_value=water
        cast=g.node('GeometryNodeRaycast','Drape the broken foam onto the waves');g.put(cast.inputs['Target Geometry'],ocean.outputs['Geometry'])
        g.put(cast.inputs['Source Position'],g.vec('ADD',target,(0,0,4)));cast.inputs['Ray Direction'].default_value=(0,0,-1);cast.inputs['Ray Length'].default_value=10
        target=g.vec('ADD',cast.outputs['Hit Position'],(0,0,.022))
        attr=g.node('GeometryNodeStoreNamedAttribute','Active foam in this wave set');attr.data_type='FLOAT';attr.domain='POINT';attr.inputs['Name'].default_value='Active surf'
        g.put(attr.inputs['Geometry'],geometry);g.put(attr.inputs['Value'],envelope);geometry=attr.outputs['Geometry']
    move=g.node('GeometryNodeSetPosition','Roll, break and recede');g.put(move.inputs['Geometry'],geometry);g.put(move.inputs['Position'],target);g.put(end.inputs[0],move.outputs[0]);g.arrange();return tree


def wake_material():
    mat=bpy.data.materials.new('Surf lace | reticulated foam and streamers');mat.use_nodes=True;mat.diffuse_color=(.72,.78,.74,1)
    g=Graph(mat.node_tree);mat.node_tree.nodes.clear()
    p=g.node('ShaderNodeNewGeometry').outputs['Position'];coord=g.vec('MULTIPLY',p,(.62,1.42,.63))
    warp=g.noise(coord,.38,3.0,.57,'Elongated receding eddies',color=True);swirl=g.vec('ADD',coord,g.vec('SCALE',warp,2.65))
    v=g.node('ShaderNodeTexVoronoi','Reticulated film around clear holes');v.feature='DISTANCE_TO_EDGE';v.voronoi_dimensions='2D';v.inputs['Scale'].default_value=2.08;g.put(v.inputs['Vector'],swirl)
    lace=g.map(v.outputs['Distance'],.019,.14,1,.013,'Sharp, narrow strings of bubbles')
    swirl2=g.noise(swirl,.81,3.4,.57,'Torn white patches');fine=g.noise(swirl,8.9,2.1,.61,'Packed bubbles inside the edges')
    mask=g.node('ShaderNodeAttribute','Density across the trailing foam');mask.attribute_name=ENERGY
    life=g.node('ShaderNodeAttribute','Wave strength');life.attribute_name='Active surf'
    patch=g.map(g.f('ADD',mask.outputs['Fac'],g.f('MULTIPLY',g.f('SUBTRACT',swirl2,.50),1.35)),.07,.86,0,1,'Foam tears into islands toward its edge')
    vein2=g.node('ShaderNodeTexVoronoi','Smaller cells inside ragged foam streaks');vein2.feature='DISTANCE_TO_EDGE';vein2.voronoi_dimensions='2D';vein2.inputs['Scale'].default_value=5.60;g.put(vein2.inputs['Vector'],swirl)
    lace=g.f('MULTIPLY',lace,g.map(swirl2,.34,.65,.28,1.0))
    net=g.f('MULTIPLY',g.map(vein2.outputs['Distance'],.022,.14,.78,0),g.map(swirl2,.39,.68,.02,.88))
    skin=g.f('MAXIMUM',g.f('MAXIMUM',net,lace),g.map(swirl2,.48,.7,.015,.91));skin=g.f('MULTIPLY',skin,g.map(fine,.27,.69,.47,1.0))
    patch=g.f('MULTIPLY',patch,g.map(mask.outputs['Fac'],0,.14,0,1,'Filaments run out before the mesh boundary'))
    opacity=g.f('MULTIPLY',g.f('MULTIPLY',patch,skin),life.outputs['Fac'])
    col=g.mix(fine,(.55,.67,.65,1),(.92,.94,.89,1));b=g.node('ShaderNodeBsdfPrincipled');g.put(b.inputs['Base Color'],col);b.inputs['Roughness'].default_value=.52;b.inputs['IOR'].default_value=1.33;g.put(b.inputs['Alpha'],opacity)
    bump=g.node('ShaderNodeBump');bump.inputs['Distance'].default_value=.015;bump.inputs['Strength'].default_value=.65;g.put(bump.inputs['Height'],fine);g.put(b.inputs['Normal'],bump.outputs[0]);out=g.node('ShaderNodeOutputMaterial');g.put(out.inputs['Surface'],b.outputs[0]);g.arrange();return mat


class Mesh:
    def __init__(self):self.points=[];self.faces=[];self.attrs={k:[] for k in [LIFE,TRAVEL,ENERGY,FLUTTER,THROW,SEED]};self.n=0
    def add(self,xyz,faces,values):
        points=np.asarray(xyz,dtype='f4').reshape(-1,3);self.points.append(points)
        self.faces.append(np.asarray(faces,dtype='i4').reshape(-1,3)+self.n)
        for k in self.attrs:self.attrs[k].append(np.broadcast_to(values.get(k,0.),(len(points),)).astype('f4'))
        self.n+=len(points)
    def make(self,name,mat,collection,motion):
        if not self.n:return
        pts=np.concatenate(self.points);faces=np.concatenate(self.faces);m=bpy.data.meshes.new(name)
        m.vertices.add(len(pts));m.vertices.foreach_set('co',pts.ravel());m.loops.add(faces.size);m.loops.foreach_set('vertex_index',faces.ravel())
        m.polygons.add(len(faces));m.polygons.foreach_set('loop_start',np.arange(len(faces),dtype='i4')*3);m.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype='?'));m.update(calc_edges=True)
        for k,v in self.attrs.items():m.attributes.new(k,'FLOAT','POINT').data.foreach_set('value',np.concatenate(v))
        o=bpy.data.objects.new(name,m);collection.objects.link(o);o.data.materials.append(mat);o.modifiers.new('Incoming Channel swell','NODES').node_group=motion
        return o


def grid_tris(nx,ny):
    i=(np.arange((nx-1)*ny).reshape(nx-1,ny)[:,:-1]).ravel()
    return np.concatenate((np.stack((i,i+ny,i+ny+1),1),np.stack((i,i+ny+1,i+1),1)))


def drops(mesh,rng,xyz,radii,clock,travel,thrown):
    axes=np.array([[-1,0,0],[1,0,0],[0,-1,0],[0,1,0],[0,0,-1.35],[0,0,1.35]])
    points=xyz[:,None,:]+axes[None,:,:]*radii[:,None,None]
    face=np.array([[0,2,5],[2,1,5],[1,3,5],[3,0,5],[2,0,4],[1,2,4],[3,1,4],[0,3,4]])
    faces=(np.arange(len(xyz))[:,None,None]*6+face[None,:,:]).reshape(-1,3)
    mesh.add(points,faces,{LIFE:clock,TRAVEL:np.repeat(np.broadcast_to(travel,(len(xyz),)),6),THROW:np.repeat(thrown,6),SEED:np.repeat(rng.random(len(xyz)),6),FLUTTER:.025})


def boils(mesh,rng,xx,y,z,ii,travel,clock):
    """Lumps of entrained air at different stages of collapse along the breaking edge."""
    n=len(ii);step=7
    rad=rng.uniform(.047,.15,n);width=rad*rng.uniform(.86,1.6,n);depth=rad*rng.uniform(.79,1.75,n)
    amp=rad*rng.uniform(.58,1.07,n);rot=rng.uniform(0,tau,n)
    side=np.arange(step)*tau/step
    radius=np.array([.62,1,.89,.46,.11]);height=np.array([-.62,-.17,.38,.74,.88]);nz=len(radius)
    phi=side[None,:,None]+rot[:,None,None];jitter=rng.uniform(.76,1.21,(n,step,nz))
    cx=xx[ii]+rng.normal(0,.070,n);cy=y[ii]+rng.normal(.055,.093,n);cz=z[ii]-.025
    x=cx[:,None,None]+np.cos(phi)*width[:,None,None]*radius[None,None,:]*jitter
    y=cy[:,None,None]+np.sin(phi)*depth[:,None,None]*radius[None,None,:]*jitter
    z=cz[:,None,None]+amp[:,None,None]*(height[None,None,:]+rng.uniform(-.18,.18,(n,step,nz)))
    faces=[]
    for j in range(step):
        k=(j+1)%step
        for h in range(nz-1):faces.extend(((j*nz+h,k*nz+h,k*nz+h+1),(j*nz+h,k*nz+h+1,j*nz+h+1)))
    counts=step*nz;ff=np.arange(n)[:,None,None]*counts+np.array(faces)[None,:,:]
    mesh.add(np.stack((x,y,z),-1),ff,{LIFE:clock,TRAVEL:np.repeat(travel[ii],counts),ENERGY:.86,FLUTTER:.043})


def rollers(lips,spray,wake,rng):
    profile=np.array([[-3.45,-.65,.0],[-2.15,-.36,.10],[-1.35,-.04,.26],[-.77,.19,.41],[-.37,.36,.62],[-.09,.52,.82],[.16,.66,.97],[.31,.69,.98],[.37,.51,.94],[.34,.40,.84],[.57,.31,.87],[.99,.20,.79],[1.44,.10,.57],[2.1,-.56,.19]])
    screen=profile.shape[0]
    for family in range(2):
        cx=-1950.+rng.uniform(0,20)
        while cx<5950:
            cx+=rng.uniform(12,28) if family==0 else rng.uniform(28,54)
            width=rng.uniform(6.2,22.8) if family==0 else rng.uniform(8.5,29.)
            dmax=rng.uniform(11.,21.) if family==0 else rng.uniform(20.,31.)
            k=float((phase(cx,dmax+1)-phase(cx,dmax-1))*.5);wave_len=np.clip(tau/k,13.,22.)
            clock=float(((phase(cx,dmax)-pi*.5)/tau)%1)
            step=.125 if 1900<cx<2680 else .32 if 0<cx<3950 else .53
            xx=np.linspace(cx-width/2,cx+width/2,int(width/step)+1);u=(xx-xx[0])/width
            edge=np.clip(np.minimum(u,1-u)/.28,0,1);taper=edge*edge*(3-2*edge)
            span=xx-cx;phi=rng.uniform(0,tau,5)
            jag=.105*np.sin(span*2.5+phi[2])+.046*np.sin(span*7.2+phi[3])+.028*rng.normal(0,1,len(xx))
            amp=rng.uniform(.73,1.04)*(.98+.075*np.sin(span*.92+phi[0])+.055*np.sin(span*1.83+phi[1]))
            d=dmax-(phase(xx,dmax)-phase(cx,dmax))/k+.68*np.sin(span*.41+phi[0])+.26*np.sin(span*1.08+phi[1])+jag
            slope=(mean_shore(xx+2)-mean_shore(xx-2))/4
            stretch=np.sqrt(1+np.clip(slope,-1.45,1.45)**2)
            base_y=.85*shore_y(xx)+.15*mean_shore(xx)-d*stretch
            # Across the crest, the leading lip folds back over itself and catches broken light.
            y=base_y[:,None]+profile[:,0][None,:]*(.74+.45*amp)[:,None]+jag[:,None]*profile[:,2]
            z=-.62+(profile[:,1][None,:]+.62)*amp[:,None]*taper[:,None]
            z+=jag[:,None]*profile[:,2][None,:]*taper[:,None]
            energy=np.broadcast_to(profile[:,2],z.shape)*(taper[:,None]**.2)
            z+=rng.normal(0,.034,z.shape)*energy;y+=rng.normal(0,.055,z.shape)*energy
            pts=np.stack([np.broadcast_to(xx[:,None],y.shape),y,z],axis=-1)
            travel=wave_len*stretch
            lips.add(pts,grid_tris(len(xx),screen),{LIFE:clock,TRAVEL:np.repeat(travel,screen),ENERGY:energy.ravel(),FLUTTER:(.10*energy).ravel()})
            # Brief torn fans break the silhouette. Wider bases thin into translucent fingers.
            nr=max(1,int(width*rng.uniform(.8,1.75)));ii=rng.choice(len(xx),nr,p=taper/taper.sum());bw=rng.uniform(.043,.115,nr)
            x0=xx[ii];y0=base_y[ii]+rng.uniform(.0,.34,nr);z0=z[ii,7]-.052;hh=rng.uniform(.044,.149,nr)*taper[ii]
            su=np.array([-1.,-.08,1.])[None,:,None];vv=np.array([0,.48,.83,1])[None,None,:]
            xs=x0[:,None,None]+su*bw[:,None,None]*(1.1-vv*.94)+vv**2*rng.uniform(-.13,.13,nr)[:,None,None]
            yy=np.broadcast_to(y0[:,None,None]+vv*.17+vv**2*rng.uniform(-.1,.1,nr)[:,None,None],xs.shape)
            zz=z0[:,None,None]+vv*hh[:,None,None]*(1-.25*su**2)
            pts=np.stack((xs,yy,zz),axis=-1);ff=(np.arange(nr)[:,None,None]*12+grid_tris(3,4)[None,:,:]).reshape(-1,3)
            lips.add(pts,ff,{LIFE:clock,TRAVEL:np.repeat(travel[ii],12),ENERGY:.92,FLUTTER:.067})
            nb=int(width*(3.0 if 1900<cx<2680 else .90));bi=rng.choice(len(xx),size=nb,p=taper/taper.sum());boils(lips,rng,xx,y[:,7],z[:,7],bi,travel,clock)
            # The following whitewater spreads into an irregular lace instead of ending at the lip.
            wi=np.arange(0,len(xx),2);off=np.array([-7.4,-5.1,-3.4,-1.6,-.65,.38,1.15,2.10]);density=np.array([0,.14,.34,.63,.91,.97,.56,0])
            wx=np.broadcast_to(xx[wi,None],(len(wi),len(off)));wy=base_y[wi,None]+off[None,:]*(1+.24*np.sin(span[wi,None]*.47+phi[3]))
            we=np.minimum(taper[wi,None],density[None,:])
            wake.add(np.stack((wx,wy,np.zeros_like(wx)),-1),grid_tris(len(wi),len(off)),{LIFE:clock,TRAVEL:np.repeat(travel[wi],len(off)),ENERGY:we.ravel()})
            n=int(width*(rng.uniform(7,15) if 1900<cx<2680 else rng.uniform(3,7)))
            ix=rng.choice(len(xx),size=n,p=taper/taper.sum());xxd=xx[ix]+rng.normal(0,.13,n)
            yd=base_y[ix]+rng.normal(.38,.19,n);zd=z[ix,7]-.05+rng.normal(0,.065,n)
            radii=np.clip(rng.lognormal(np.log(.018),.54,n),.006,.067)
            thrown=rng.uniform(.09,.39,n)*amp[ix]*taper[ix]
            drops(spray,rng,np.column_stack((xxd,yd,zd)),radii,clock,travel[ix],thrown)


def rock_wash(lips,spray,rng):
    # Read the actual rockfall mesh, so splashes occur against visible blocks at the waterline.
    rock=next((o for o in bpy.context.scene.objects if o.name.startswith('Chalkfall | jointed blocks')),None)
    if not rock:return 0
    vals=np.empty(len(rock.data.vertices)*3,dtype='f4');rock.data.vertices.foreach_get('co',vals)
    if len(vals)%(18*3):return 0
    v=vals.reshape(-1,18,3);lo=v.min(axis=1);hi=v.max(axis=1);centre=(lo+hi)*.5
    depth=shore_y(centre[:,0])-centre[:,1];diameter=(hi-lo)[:,0]
    good=np.flatnonzero((depth>-1.4)&(depth<16)&(hi[:,2]>.19)&(lo[:,2]<.32)&(diameter>.71))
    occupied=set();count=0
    face=np.array([[-.53,-.56,.04],[-.32,-.19,.22],[-.16,.1,.61],[-.05,.46,.89],[.05,.61,1.],[.19,.39,.94],[.47,.20,.70],[.80,.08,.51],[1.23,-.61,.18]])
    for j in good[np.argsort(-diameter[good])]:
        cx,cy,_=centre[j];cell=int(cx//4.7)
        if cell in occupied:continue
        occupied.add(cell);count+=1;r=float(np.clip(diameter[j]*.49,.36,2.0))
        clock=float(((phase(cx,depth[j])-pi*.5)/tau+.5)%1.)
        a=np.linspace(-1.4,1.4,int(13+r*8))+rng.uniform(-.25,.25)
        taper=np.sin(np.linspace(0,pi,len(a))).clip(0,1)**.55
        rip=rng.uniform(-.12,.12,len(a));height=np.clip(hi[j,2]*.83,.37,1.05)*rng.uniform(.72,1.08)
        rr=r+face[:,0][None,:]+rip[:,None];xx=cx+rr*np.sin(a[:,None]);yy=cy-rr*np.cos(a[:,None]);z=-.61+(face[:,1][None,:]+.61)*taper[:,None]*height
        z+=rip[:,None]*taper[:,None]*face[:,2][None,:]*1.8
        en=taper[:,None]**.2*face[:,2][None,:]
        lips.add(np.stack([xx,yy,z],-1),grid_tris(len(a),len(face)),{LIFE:clock,TRAVEL:.22,ENERGY:en.ravel(),FLUTTER:(.092*en).ravel()})
        n=int(16+28*r);ix=rng.choice(len(a),n,p=taper/taper.sum());rr=r+rng.uniform(.08,.39,n)
        xx=cx+np.sin(a[ix])*rr+rng.normal(0,.05,n);yy=cy-np.cos(a[ix])*rr
        zz=z[ix,4]+rng.uniform(-.09,.035,n);radii=np.clip(rng.lognormal(np.log(.021),.6,n),.007,.065)
        drops(spray,rng,np.stack([xx,yy,zz],1),radii,clock,.22,rng.uniform(.10,.66,n)*height*taper[ix])
    return count


def build(parent,water):
    rng=np.random.default_rng(75481);waves=Mesh();rocks=Mesh();spray=Mesh();wake=Mesh()
    rollers(waves,spray,wake,rng);stations=rock_wash(rocks,spray,rng)
    collection=bpy.data.collections.new('Surf | breaking sets and spray');parent.children.link(collection)
    fluid=crest_material();salt=spray_material();motion=motion_tree()
    waves.make('Shoaling waves | folded green backs and spilling lips',fluid,collection,motion)
    rocks.make('Rock wash | splash fans against the actual chalk blocks',fluid,collection,motion)
    spray.make('Spindrift | saltwater lifted from breaking crests',salt,collection,motion)
    raft=wake.make('Foam wakes | broken filaments riding the water',wake_material(),collection,motion_tree(water))
    # These thin bubble films sit on the water; secondary rays should see the underlying water response.
    raft.visible_shadow=False;raft.visible_glossy=False;raft.visible_transmission=False;raft.visible_diffuse=False
    print(f'Surf: {stations} rock-contact fans, {waves.n+rocks.n:,} roller mesh points, {spray.n//6:,} droplets',flush=True)
