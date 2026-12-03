"""Wind animation for exact copies of the original chalk-grassland specimens."""
import math
import random
import bpy
from coast import Graph


def bending():
    t=bpy.data.node_groups.new('Insert meadow | rooted, phase-shifted stem flex','GeometryNodeTree')
    t.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    phase=t.interface.new_socket(name='Plant phase',in_out='INPUT',socket_type='NodeSocketFloat')
    t.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    g=Graph(t);i=g.node('NodeGroupInput');o=g.node('NodeGroupOutput')
    pos=g.node('GeometryNodeInputPosition').outputs[0];frame=g.node('GeometryNodeInputSceneTime').outputs['Frame']
    clock=g.f('DIVIDE',g.f('SUBTRACT',frame,1),24)
    sep=g.node('ShaderNodeSeparateXYZ');g.put(sep.inputs[0],pos)
    z=g.f('MAXIMUM',sep.outputs['Z'],0)
    spring=g.f('POWER',z,1.64)
    def cycle(speed,offset,xscale):
        spatial=g.f('ADD',g.f('MULTIPLY',sep.outputs['X'],xscale*2.25),g.f('MULTIPLY',sep.outputs['Y'],xscale*-1.81))
        initial=g.f('ADD',g.f('MULTIPLY',i.outputs['Plant phase'],offset),spatial)
        angle=g.f('ADD',g.f('MULTIPLY',clock,speed),initial)
        return g.f('SUBTRACT',g.f('SINE',angle),g.f('SINE',initial))
    dx=g.f('ADD',g.f('MULTIPLY',cycle(1.58,1,3.7),.113),g.f('MULTIPLY',cycle(3.27,1.48,5.9),.035))
    dy=g.f('ADD',g.f('MULTIPLY',cycle(1.26,1.17,4.3),.055),g.f('MULTIPLY',cycle(2.85,.74,5.9),.023))
    vec=g.node('ShaderNodeCombineXYZ');g.put(vec.inputs[0],g.f('MULTIPLY',dx,spring));g.put(vec.inputs[1],g.f('MULTIPLY',dy,spring))
    g.put(vec.inputs[2],g.f('MULTIPLY',g.f('MULTIPLY',spring,-.88),g.f('ADD',g.f('MULTIPLY',dx,dx),g.f('MULTIPLY',dy,dy))))
    move=g.node('GeometryNodeSetPosition','Quadratic cantilever with a flexible tip')
    g.put(move.inputs['Geometry'],i.outputs[0]);g.put(move.inputs['Offset'],vec.outputs[0]);g.put(o.inputs[0],move.outputs[0]);g.arrange()
    return t,phase.identifier


def replace_bed(scene,root,bed):
    old=bed.modifiers[0].node_group;tree=old.copy();tree.name='Insert meadow | wind passing through the verge'
    info=next(n for n in tree.nodes if n.bl_idname=='GeometryNodeCollectionInfo')
    source=info.inputs['Collection'].default_value;lib=bpy.data.collections.new('Specimens | wind through the knapweed')
    bend,key=bending();rng=random.Random(73121)
    for j,original in enumerate(sorted(source.objects,key=lambda b:b.name)):
        # Preserve the original collection's ordering, meshes, materials and species IDs.
        # Each copy starts from the identical undeformed master specimen on source frame 1.
        ob=original.copy();ob.name=f'{j:02d} | Insert wind | '+original.name.split(' | ',1)[-1];lib.objects.link(ob)
        local=bend.copy();local.name=f'Stem flex | original specimen {j:02d}'
        phase_socket=next(s for s in local.interface.items_tree if s.name=='Plant phase')
        phase_socket.default_value=math.tau*rng.random()
        ob.modifiers.new('Root-anchored flex','NODES').node_group=local
        assert ob.data==original.data
    info.inputs['Collection'].default_value=lib
    repl=bed.copy();repl.name='Insert | wildflowers and grasses above the Channel'
    repl.modifiers[0].node_group=tree;root.objects.link(repl)
    return repl
