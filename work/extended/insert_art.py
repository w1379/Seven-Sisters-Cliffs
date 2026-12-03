"""Three private, native Blender scenes for the extended Seven Sisters cut."""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
for folder in (HERE,HERE.parents[1]):
    if str(folder) not in sys.path:sys.path.insert(0,str(folder))
import insert_botany
import insert_breakers


def shot(source,number,title,travel,lens,shift_y=0):
    s=source.copy();s.name='Insert '+number+' | '+title;s['Insert camera']=number
    s.frame_start=1;s.frame_end=96;s.render.fps=24;s.render.fps_base=1
    s.render.resolution_x=1920;s.render.resolution_y=816;s.render.resolution_percentage=100
    original=next(o for o in source.objects if o.type=='CAMERA' and o.name.startswith(number+' |'))
    camera=original.copy();camera.data=original.data.copy();camera.name='Insert '+number+' | '+title
    camera.data.name=camera.name;camera.animation_data_clear();camera.data.animation_data_clear()
    camera.data.lens=lens;camera.data.shift_y=shift_y
    start=original.location.copy();rotation=original.rotation_euler.to_quaternion()
    # Small dolly moves with fixed sight lines preserve the photographic compositions.
    for f,amount in [(-12,-13/95),(1,0),(96,1),(108,107/95)]:
        camera.location=start+rotation@Vector(travel)*amount
        camera.keyframe_insert('location',frame=f)
    action=camera.animation_data.action;action.name=camera.name+' | camera movement'
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for pt in fc.keyframe_points:pt.interpolation='LINEAR'
    s.collection.objects.link(camera);s.camera=camera
    comp=source.compositing_node_group.copy();s.compositing_node_group=comp;comp.name=camera.name+' | sea air'
    for n in comp.nodes:
        if n.type=='R_LAYERS':n.scene=s
    s.frame_set(1)
    return s,camera


def replace_collection(scene,old,new):
    scene.collection.children.unlink(old);scene.collection.children.link(new)


def build():
    sunset=bpy.data.scenes['Seven Sisters | last light']
    shower=bpy.data.scenes['Seven Sisters | passing shower']
    # Leave room under the shorter fourth blossom through the trough of its wind cycle.
    flower,botanical=shot(sunset,'10','Wind above the Channel',(.006,.001,-.018),72,-.020)
    old=next(c for c in flower.collection.children if c.name.startswith('Chalk grassland'))
    root=bpy.data.collections.new('Insert | flowering western bank');replace_collection(flower,old,root)
    for child in old.children:root.children.link(child)
    for ob in old.objects:
        if ob.name.startswith('Herb-rich downland | -825'):
            insert_botany.replace_bed(flower,root,ob)
        else:root.objects.link(ob)
    print('INSERT 10 READY',flush=True)
    spit,shore=shot(shower,'14','Wave sets at the oak groynes',(.48,.035,-.68),77,-.027)
    old=next(c for c in spit.collection.children if c.name.startswith('Channel  |'))
    water=bpy.data.collections.new('Insert | Channel at the timber groynes');replace_collection(spit,old,water)
    for ob in old.objects:water.objects.link(ob)
    surface=next(o for o in water.objects if 'English Channel' in o.name)
    for child in old.children:
        if not child.name.startswith('Surf |'):
            water.children.link(child);continue
        broken=bpy.data.collections.new('Insert | time-dependent breaking sets');water.children.link(broken)
        for ob in child.objects:
            if ob.name.startswith('Spindrift |'):insert_breakers.round_spray(ob,broken)
            else:broken.objects.link(ob)
        insert_breakers.add(broken,surface)
    print('INSERT 14 READY',flush=True)
    cottage,gate=shot(shower,'06','Passing rain at Coastguard Cottages',(.77,.08,-1.28),52,-.003)
    print('INSERT 06 READY',flush=True)
    return {'10':(flower,botanical),'14':(spit,shore),'06':(cottage,gate)}
