"""Oriented washed-oak grain for timber groynes in the Channel."""
import bpy
from pathlib import Path

def grain(mat,horizontal):
    t=mat.node_tree
    bs=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    coord=next(n for n in t.nodes if n.type=='NEW_GEOMETRY')
    sep=t.nodes.new('ShaderNodeSeparateXYZ');t.links.new(coord.outputs['Position'],sep.inputs[0])
    a,b=t.nodes.new('ShaderNodeMath'),t.nodes.new('ShaderNodeMath')
    a.operation=b.operation='MULTIPLY'
    t.links.new(sep.outputs['Z' if horizontal else 'Y'],a.inputs[0]);a.inputs[1].default_value=1.04
    t.links.new(sep.outputs['Y' if horizontal else 'Z'],b.inputs[0]);b.inputs[1].default_value=.68
    # Oblique projection across both sides of a pile, with lengthwise splits on the vertical faces.
    add=t.nodes.new('ShaderNodeMath');add.operation='ADD';t.links.new(a.outputs[0],add.inputs[0]);t.links.new(sep.outputs['X'],add.inputs[1])
    vec=t.nodes.new('ShaderNodeCombineXYZ');t.links.new(add.outputs[0],vec.inputs[0]);t.links.new(b.outputs[0],vec.inputs[1])
    im=t.nodes.new('ShaderNodeTexImage');im.image=bpy.data.images.load(str(Path(__file__).resolve().parent/'assets/mineral/tidal-timber.jpg'),check_existing=True)
    im.image.colorspace_settings.name='Non-Color';t.links.new(vec.outputs[0],im.inputs[0])
    split=t.nodes.new('ShaderNodeSeparateColor');t.links.new(im.outputs[0],split.inputs[0])
    cols=tuple(mat.diffuse_color)[:3]
    grade=t.nodes.new('ShaderNodeValToRGB')
    grade.color_ramp.elements[0].color=(*(c*.30 for c in cols),1)
    grade.color_ramp.elements[1].color=(*(min(c*1.87,1) for c in cols),1)
    t.links.new(split.outputs['Red'],grade.inputs[0]);t.links.new(grade.outputs[0],bs.inputs['Base Color'])
    bump=t.nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.032;bump.inputs['Strength'].default_value=.58
    t.links.new(split.outputs['Green'],bump.inputs['Height']);t.links.new(bump.outputs[0],bs.inputs['Normal'])
    for v,pos in [(sep,(-1300,300)),(a,(-1090,360)),(b,(-1090,130)),(add,(-900,330)),(vec,(-715,310)),(im,(-510,310)),(split,(-250,335)),(grade,(-45,355)),(bump,(-30,112)),(bs,(200,325))]:v.location=pos
