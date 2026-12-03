"""Groyne-scale wave packets, post-contact wake and spindrift for a ninety-six-frame insert."""
import math
import bpy
import numpy as np
from coast import Graph
from terrain import shore_y
from surf_detail import ENERGY


def array_mesh(name,xyz,quads,collection,material):
    mesh=bpy.data.meshes.new(name);v=np.asarray(xyz,dtype='f4').reshape(-1,3);p=np.asarray(quads,dtype='i4').reshape(-1,4)
    mesh.vertices.add(len(v));mesh.vertices.foreach_set('co',v.ravel());mesh.loops.add(p.size)
    mesh.loops.foreach_set('vertex_index',p.ravel());mesh.polygons.add(len(p));mesh.polygons.foreach_set('loop_start',np.arange(0,p.size,4,dtype='i4'))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(p),'?'));mesh.update(calc_edges=True);mesh.materials.append(material)
    o=bpy.data.objects.new(name,mesh);collection.objects.link(o);return o


def grids(nx,ny):
    q=np.arange(nx*ny).reshape(nx,ny);return np.stack([q[:-1,:-1],q[1:,:-1],q[1:,1:],q[:-1,1:]],-1).reshape(-1,4)


def attr(mesh,label,value):
    a=mesh.attributes.new(label,'FLOAT','POINT');a.data.foreach_set('value',np.asarray(value,'f4').ravel())


def shapes(ob,samples):
    ob.shape_key_add(name='Undisturbed form')
    keys=[]
    for j,xyz in enumerate(samples):
        k=ob.shape_key_add(name=f'{j/3:.2f}s | wave action')
        k.data.foreach_set('co',np.asarray(xyz,'f4').ravel())
        frame=1+8*j
        if j:k.value=0;k.keyframe_insert('value',frame=frame-8)
        k.value=1;k.keyframe_insert('value',frame=frame)
        k.value=0;k.keyframe_insert('value',frame=frame+8)
        keys.append(k)
    for layer in ob.data.shape_keys.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for pt in fc.keyframe_points:pt.interpolation='LINEAR'


def drape(surface):
    t=bpy.data.node_groups.new('Insert | white water follows the moving wave field','GeometryNodeTree')
    for side in ('INPUT','OUTPUT'):t.interface.new_socket(name='Geometry',in_out=side,socket_type='NodeSocketGeometry')
    g=Graph(t);i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput');p=g.node('GeometryNodeInputPosition').outputs[0]
    ocean=g.node('GeometryNodeObjectInfo','Evaluated Channel water');ocean.inputs['Object'].default_value=surface
    cast=g.node('GeometryNodeRaycast');g.put(cast.inputs['Target Geometry'],ocean.outputs['Geometry'])
    g.put(cast.inputs['Source Position'],g.vec('ADD',p,(0,0,4)));cast.inputs['Ray Direction'].default_value=(0,0,-1);cast.inputs['Ray Length'].default_value=10
    s=g.node('GeometryNodeSetPosition');g.put(s.inputs['Geometry'],i.outputs[0]);g.put(s.inputs['Position'],g.vec('ADD',cast.outputs['Hit Position'],(0,0,.019)))
    g.put(o.inputs[0],s.outputs[0]);g.arrange();return t


def add(collection,surface):
    roller=bpy.data.materials['Breaking water | translucent curl to frothing lip']
    lace=bpy.data.materials['Surf lace | reticulated foam and streamers']
    floor=drape(surface);rng=np.random.default_rng(201529)
    # The closest post line runs north from approximately (-564,-179).
    stations=[(-566.9,-164.0,14.5,.56,1.47,.4),(-553.0,-160.7,11.2,.42,1.12,1.8),
              (-573.1,-159.9,6.7,.34,.94,3.1),(-527,-156.9,14.3,.49,1.27,5.9),(-497,-162.,17,.51,1.52,3.3)]
    for no,(cx,cy,width,height,v,phase) in enumerate(stations):
        xx=np.linspace(-width,width,int(width*11));u=xx/width
        edge=np.maximum(0,1-u*u)**.8;wig=.25*np.sin(xx*.81+phase)+.17*np.sin(xx*1.89+phase*2)
        crest_y=cy-.26*xx+.55*np.sin(xx*.29+phase)+wig*.46
        xs=cx+xx
        def line(t):
            # Ripples wrap and slow as a wave meets the side of the timber.
            block=np.exp(-((xs+567)/2.65)**2)
            return crest_y+t*v-.82*block*np.sin(.77*t+phase)
        offs=np.array([-2.48,-1.43,-.86,-.51,-.28,-.12,.015,.10,.17,.22,.33,.63,1.08])
        profile=np.array([-.48,-.19,.085,.39,.76,1.0,1.07,1.02,.89,.61,.24,-.09,-.48])
        en=np.array([0,.01,.08,.28,.60,.90,1.0,1.0,.94,.83,.59,.26,.01])
        samples=[];ribbon=[]
        for k in range(13):
            t=k/3.;base=line(t)
            active=.60+.37*np.sin(phase+.96*t+.42*np.sin(xx*.32))+.08*np.sin(xx*.72-2.2*t)
            amp=height*edge*np.clip(active,.16,1.03)
            gaps=np.zeros_like(xx)
            if no==0:
                # Near the posts, distinct sections of the crest spill, submerge
                # below the water, and then breathe open onto the receding flow.
                for centre,span,duration in [(-7.3,.89,1.3),(-2.85,.94,2.9),(1.8,.85,1.1),(5.9,1.05,3.3)]:
                    where=centre+.30*np.sin(t*.89+duration)
                    spread=span*(.91+.20*np.sin(t*1.24+duration))
                    gaps=np.maximum(gaps,np.exp(-((xx-where)/spread)**2)*(.80+.16*np.sin(t*1.16+duration)))
                amp=amp*(1-.93*gaps)
            # Narrow foaming lip alternately lifts, pitches landward and collapses.
            yy=base[:,None]+offs[None,:]*(.78+.14*np.sin(t*.98+phase))+.20*profile[None,:]*amp[:,None]
            zz=-.30+(profile[None,:]+.55)*amp[:,None]+.064*edge[:,None]*np.sin(xx[:,None]*2.1+offs[None,:]*2.41-t*2.8+phase)
            zz-=.26*gaps[:,None]
            samples.append(np.stack([np.broadcast_to(xs[:,None],zz.shape),yy,zz],-1))
            aa=np.linspace(0,1,11)[None,:]
            wy=base[:,None]-.31-aa*(.38+2.34*edge[:,None])+.18*np.sin(xx[:,None]*1.38+aa*3.1-t*1.47)
            wx=xs[:,None]+.14*np.sin(aa*3.15+xx[:,None]*.6+t*1.1)
            ribbon.append(np.stack([wx,wy,np.full(wy.shape,.02)],-1))
        ob=array_mesh(f'Groyne sea | encroaching folded crest {no+1}',samples[0],grids(len(xx),len(offs)),collection,roller)
        density=edge[:,None]*en[None,:]*(.86+.11*np.sin(xx[:,None]*4.3+.78*offs[None,:]))
        attr(ob.data,ENERGY,density);shapes(ob,samples)
        wash=array_mesh(f'Groyne sea | streaming lace {no+1}',ribbon[0],grids(len(xx),11),collection,lace)
        aa=np.linspace(0,1,11)[None,:];amount=edge[:,None]*(1-aa)**.66*np.clip(.77+.17*np.sin(xx[:,None]*1.01+aa*2.43),.15,1)
        attr(wash.data,ENERGY,amount);attr(wash.data,'Active surf',np.full(amount.shape,.92));shapes(wash,ribbon)
        wash.modifiers.new('White water on this moving wave','NODES').node_group=floor


def round_spray(original,collection):
    # Keep the master's trajectories and age attributes, replacing each octahedron
    # by a smaller, rounded drop with the same centre of mass.
    import bmesh
    mesh=original.data;xyz=np.empty(len(mesh.vertices)*3,'f4');mesh.vertices.foreach_get('co',xyz);xyz=xyz.reshape(-1,6,3)
    centres=xyz.mean(1);rad=(xyz[:,1,0]-xyz[:,0,0])*.5
    points=bpy.data.meshes.new('Spindrift | rounded drops, trajectory points')
    points.vertices.add(len(centres));points.vertices.foreach_set('co',centres.ravel());points.update()
    for a in mesh.attributes:
        if a.domain=='POINT' and a.data_type=='FLOAT' and not a.name.startswith('.'):
            q=np.empty(len(mesh.vertices),'f4');a.data.foreach_get('value',q);attr(points,a.name,q[::6])
    attr(points,'Droplet radius',rad*.205)
    obj=original.copy();obj.name='Insert | rounded capillary spray';obj.data=points;collection.objects.link(obj)
    tmpl=bpy.data.meshes.new('Spindrift | droplet surface')
    bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1);bm.to_mesh(tmpl);bm.free()
    tmpl.polygons.foreach_set('use_smooth',np.ones(len(tmpl.polygons),'?'));tmpl.materials.append(mesh.materials[0])
    proto=bpy.data.objects.new('Insert | water droplet specimen',tmpl)
    t=bpy.data.node_groups.new('Insert | rounded suspended droplets','GeometryNodeTree')
    for direction in ('INPUT','OUTPUT'):t.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    g=Graph(t);i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput')
    spec=g.node('GeometryNodeObjectInfo');spec.inputs['Object'].default_value=proto
    a=g.node('GeometryNodeInputNamedAttribute');a.data_type='FLOAT';a.inputs['Name'].default_value='Droplet radius'
    ins=g.node('GeometryNodeInstanceOnPoints');g.put(ins.inputs['Points'],i.outputs[0]);g.put(ins.inputs['Instance'],spec.outputs['Geometry']);g.put(ins.inputs['Scale'],g.vec('SCALE',(.92,1,1.18),a.outputs['Attribute']))
    g.put(o.inputs[0],ins.outputs[0]);g.arrange();obj.modifiers.new('Capillary droplets','NODES').node_group=t
