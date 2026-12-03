"""Summer plant colour and mapped paths across the two banks of the Cuckmere."""
from pathlib import Path
import math
import bpy
from mathutils import Vector
from coast import Graph, group

ROOT=Path(__file__).resolve().parent

def apply():
    g,inp,out=group('Cuckmere | summer curing, grazed paddock and chalk paths',
                    [('Field colour','Color'),('Position','Vector')],[('Colour','Color')])
    p=inp['Position'];base=inp['Field colour']
    uv=g.vec('MULTIPLY',g.vec('ADD',p,(1200,550,0)),(1/2880,1/1770,0))
    def read(filename,coord,label):
        node=g.node('ShaderNodeTexImage',label)
        node.image=bpy.data.images.load(str(ROOT/'assets/survey'/filename),check_existing=True)
        node.image.colorspace_settings.name='Non-Color';node.extension='CLIP'
        g.put(node.inputs['Vector'],coord)
        return node.outputs['Color']
    mask=read('downland-curing.jpg',uv,'Crown exposure and meadow management')
    split=g.node('ShaderNodeSeparateColor','Standing hay, clipped lawn, patch variation')
    g.put(split.inputs[0],mask)
    dry,lawn,patch=[split.outputs[k] for k in ('Red','Green','Blue')]
    cured=g.mix(g.map(patch,.27,.72,.01,.99),(.209,.174,.074,1),(.530,.389,.171,1),'Tall summer fescue and straw')
    gage=g.noise(p,.43,3.5,label='Fine field variation')
    mod=g.map(gage,.20,.78,.83,1.13)
    lum=g.node('ShaderNodeRGBToBW','Retain surveyed pasture markings');g.put(lum.inputs[0],base)
    richness=g.map(lum.outputs[0],.060,.260,.70,1.22)
    cured=g.vec('SCALE',cured,g.f('MULTIPLY',mod,richness))
    col=g.mix(g.f('MULTIPLY',dry,.91),base,cured,'Grade from grass to late-summer straw')
    green=g.mix(patch,(.198,.268,.059,1),(.32,.365,.110,1),'Sward clipped to two to six centimetres')
    green=g.vec('SCALE',green,g.map(gage,.20,.76,.82,1.15))
    col=g.mix(g.f('MULTIPLY',lawn,.83),col,green,'Open cottage paddock')
    path=read('western-paths.png',uv,'West bank and Haven Brow footpaths')
    soil=g.mix(gage,(.285,.232,.145,1),(.59,.53,.398,1),'Exposed chalk and worn flint')
    undulation=g.noise(p,.073,2.4,label='Changes in the worn tread')
    trod=g.f('MULTIPLY',path,g.map(undulation,.22,.76,.53,1))
    col=g.mix(trod,col,soil,'Worn footpaths on the shoulders and in the dry valley')
    pasture_uv=g.vec('MULTIPLY',g.vec('ADD',p,(1140,350,0)),(1/3810,1/1760,0))
    atlas=read('chalk-pasture-fabric.jpg',pasture_uv,'Continuous multi-hectare Sussex pasture study')
    channels=g.node('ShaderNodeSeparateColor','Field grain, grazing patches and rougher coombes')
    g.put(channels.inputs[0],atlas)
    grit,brown,rough=[channels.outputs[k] for k in ('Red','Green','Blue')]
    coverage=g.map(g.f('ADD',grit,brown),.0,.15,0,1)
    rough=g.f('MULTIPLY',g.map(rough,.48,.86,.0,.77),g.f('SUBTRACT',1,lawn))
    clumps=g.mix(brown,(.092,.122,.047,1),(.260,.271,.096,1),'Tangled grass in broken patches')
    col=g.mix(rough,col,clumps,'Rough and grazed ground on the valley slopes')
    variation=g.f('MULTIPLY',g.map(grit,.20,.80,.82,1.13),g.map(brown,.25,.77,.82,1.17))
    col=g.mix(coverage,col,g.vec('SCALE',col,variation),'Photographed variation across the open grass')
    coast_uv=g.vec('MULTIPLY',g.vec('ADD',p,(865,510,0)),(1/975,1/770,0))
    barrier=read('haven-barrier.png',coast_uv,'Observed shingle and saltmarsh across the river mouth')
    cover=g.node('ShaderNodeSeparateColor','Gravel bar, pioneer plants, patch margins');g.put(cover.inputs[0],barrier)
    cobbles=read('../mineral/foreshore-cobbles.jpg',g.vec('MULTIPLY',p,(.78,.83,1)),'Natural flint pebbles')
    cobbles.node.extension='REPEAT'
    gravel=g.node('ShaderNodeSeparateColor','Flint value');g.put(gravel.inputs[0],cobbles)
    pebbles=g.mix(gravel.outputs[0],(.265,.201,.150,1),(.66,.55,.43,1),'Dry pale bank of shingle')
    drift=g.noise(g.vec('MULTIPLY',p,(.042,.086,.05)),1,3.4,label='Storm-drift bands in the dry shingle')
    pebbles=g.vec('SCALE',pebbles,g.map(drift,.2,.78,.78,1.24))
    saltgrass=g.mix(g.noise(p,.079,3.7),(.058,.078,.033,1),(.214,.232,.096,1),'Olive reeds above the brackish water')
    col=g.mix(g.f('MULTIPLY',cover.outputs['Green'],.87),col,saltgrass,'Floodplain vegetation behind the berm')
    col=g.mix(cover.outputs['Red'],col,pebbles,'Broad pebble bar at Cuckmere')
    axis=g.node('ShaderNodeSeparateXYZ','The western bank of the cottage approach');g.put(axis.inputs[0],p)
    xx,yy=axis.outputs['X'],axis.outputs['Y']
    rel=g.f('ADD',yy,282)
    centre=g.f('ADD',-813,g.f('ADD',g.f('MULTIPLY',rel,-.21),g.f('MULTIPLY',g.f('MULTIPLY',rel,rel),.007)))
    edge=g.f('ADD',g.f('ABSOLUTE',g.f('SUBTRACT',xx,centre)),g.f('MULTIPLY',g.f('SUBTRACT',gage,.5),.42))
    tread=g.f('MULTIPLY',g.map(edge,.52,1.04,.93,0),g.f('MULTIPLY',g.map(yy,-343,-339,0,1),g.map(yy,-255,-250,1,0)))
    col=g.mix(tread,col,g.mix(gage,(.234,.196,.133,1),(.468,.397,.269,1)),'Trampled chalk at the field gate')
    g.put(out['Colour'],col);g.arrange()
    mat=bpy.data.materials['Chalk downland | grazed turf and sheep paths'];tree=mat.node_tree
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    raw=bs.inputs['Base Color'].links[0].from_socket
    node=tree.nodes.new('ShaderNodeGroup');node.node_tree=g.tree;node.label='Western downland in July'
    node.location=(bs.location.x-220,bs.location.y+125)
    pos=tree.nodes.new('ShaderNodeNewGeometry');pos.location=(node.location.x-205,node.location.y+185)
    tree.links.new(pos.outputs['Position'],node.inputs['Position'])
    tree.links.new(raw,node.inputs['Field colour']);tree.links.new(node.outputs['Colour'],bs.inputs['Base Color'])

def afternoon(day,cam):
    s=day.copy();s.name='Seven Sisters | Seaford afternoon'
    old=next(o for o in s.collection.objects if o.type=='LIGHT')
    light=old.copy();light.data=old.data.copy();s.collection.objects.unlink(old);s.collection.objects.link(light)
    light.name='Sun | west bank in summer';light.data.energy=4.2;light.data.angle=math.radians(.81)
    light.data.color=(1,.937,.823)
    light.rotation_euler=(-Vector((-.79,-.36,.49))).to_track_quat('-Z','Y').to_euler()
    s.world=day.world.copy();s.world.name='Channel air | midsummer on the west bank'
    rot=next(n for n in s.world.node_tree.nodes if n.type=='MAPPING');rot.inputs['Rotation'].default_value.z=math.radians(-92)
    s.compositing_node_group=day.compositing_node_group.copy()
    s.compositing_node_group.name='Channel air | west bank haze'
    next(n for n in s.compositing_node_group.nodes if n.type=='R_LAYERS').scene=s
    s.view_settings.exposure=-.09
    s.camera=cam
    return s
