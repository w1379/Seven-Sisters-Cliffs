"""A sunbreak crossing Cuckmere after a shower, with its own reflective wet-sky lighting."""
from pathlib import Path
import math
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parent

def build(day,cam):
    s=day.copy();s.name='Seven Sisters | passing shower'
    original=next(o for o in s.collection.objects if o.type=='LIGHT' and o.data.type=='SUN')
    s.collection.objects.unlink(original)
    sun=bpy.data.lights.new('Rain break | westering sun','SUN')
    sun.energy=4.6;sun.angle=math.radians(1.35);sun.color=(1,.899,.767)
    light=bpy.data.objects.new('Rain break | light over Seaford Head',sun)
    s.collection.objects.link(light)
    light.rotation_euler=(-Vector((.52,-.73,.33))).to_track_quat('-Z','Y').to_euler()
    light.location=(-280,-200,300)
    world=bpy.data.worlds.new('Channel air | passing shower');s.world=world;world.use_nodes=True
    t=world.node_tree;n=t.nodes;n.clear();link=t.links.new
    def node(id,name,x,y):
        v=n.new(id);v.label=name;v.location=(x,y);return v
    coord=node('ShaderNodeTexCoord','Sky direction',-950,100)
    rot=node('ShaderNodeMapping','Direction of the passing rain front',-740,100)
    rot.inputs['Rotation'].default_value.z=math.radians(220)
    link(coord.outputs['Generated'],rot.inputs[0])
    vec=node('ShaderNodeVectorMath','Lift ground below the marine horizon',-500,100)
    vec.operation='MULTIPLY_ADD';vec.inputs[1].default_value=(1,1,1.15);vec.inputs[2].default_value=(0,0,.238)
    link(rot.outputs[0],vec.inputs[0])
    env=node('ShaderNodeTexEnvironment','Approaching Storm | calibrated HDR',-260,100)
    env.image=bpy.data.images.load(str(ROOT/'assets/channel-squall.hdr'),check_existing=True)
    env.image.name='Passing rain | Approaching Storm • Poly Haven'
    link(vec.outputs[0],env.inputs[0])
    color=node('ShaderNodeHueSaturation','Slate-grey rain cloud',-40,90)
    color.inputs['Saturation'].default_value=.84;link(env.outputs[0],color.inputs['Color'])
    shade=node('ShaderNodeBackground','Filtered skylight in the chalk recesses',430,-140)
    shade.inputs['Strength'].default_value=.18;link(color.outputs[0],shade.inputs['Color'])
    sky=node('ShaderNodeBackground','Rain bank across the open Channel',440,120)
    sky.inputs['Strength'].default_value=.143;link(color.outputs[0],sky.inputs['Color'])
    ray=node('ShaderNodeLightPath','Camera and sea reflections',-25,-220)
    spec=node('ShaderNodeMath','Visible sky',220,-270);spec.operation='MAXIMUM'
    link(ray.outputs['Is Camera Ray'],spec.inputs[0]);link(ray.outputs['Is Glossy Ray'],spec.inputs[1])
    switch=node('ShaderNodeMixShader','Skylight and background',665,40)
    link(spec.outputs[0],switch.inputs[0]);link(shade.outputs[0],switch.inputs[1]);link(sky.outputs[0],switch.inputs[2])
    out=node('ShaderNodeOutputWorld','Maritime weather',900,40);link(switch.outputs[0],out.inputs[0])
    air=day.compositing_node_group.copy();s.compositing_node_group=air;air.name='Channel air | moisture after rain'
    layers=next(a for a in air.nodes if a.type=='R_LAYERS');layers.scene=s
    mist=next(a for a in air.nodes if a.type=='MIX')
    gain=air.nodes.new('ShaderNodeMath');gain.operation='MULTIPLY';gain.label='Local sea spray and receding headlands'
    gain.location=(-250,-180);gain.inputs[1].default_value=1.95
    air.links.new(layers.outputs['Marine aerial perspective'],gain.inputs[0]);air.links.new(gain.outputs[0],mist.inputs[0])
    mist.inputs[7].default_value=(.26,.37,.48,1)
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.06
    s.camera=cam
    return s
