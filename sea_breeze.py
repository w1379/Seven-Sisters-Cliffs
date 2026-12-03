"""Directional wind seas, short crossing trains and streaks of compressed surface foam."""
import bpy
from coast import Graph,group

def apply():
    wind=next(n for n in bpy.data.node_groups if n.name.startswith('Wind  •  crossing'))
    g=Graph(wind);inp=next(n for n in wind.nodes if n.type=='GROUP_INPUT').outputs
    out=next(n for n in wind.nodes if n.type=='GROUP_OUTPUT').inputs
    base=out['Normal'].links[0].from_socket
    p,sec=inp['Position'],inp['Seconds']
    moved=g.vec('ADD',p,g.vec('SCALE',(-.43,-.27,0),sec))
    gust=g.noise(g.vec('MULTIPLY',moved,(.69,1.18,.1)),.025,3.1,label='Gusts roughen short stretches of the surface')
    stretch=g.noise(moved,.12,2.7,.59,label='Short-crested wind sea')
    def train(wavevec,speed,distort,am):
        dot=g.node('ShaderNodeVectorMath','Crest travel in local metres');dot.operation='DOT_PRODUCT'
        g.put(dot.inputs[0],p);g.put(dot.inputs[1],wavevec)
        theta=g.f('ADD',dot.outputs['Value'],g.f('ADD',g.f('MULTIPLY',sec,speed),g.f('MULTIPLY',stretch,distort)))
        crest=g.f('SINE',theta)
        return g.f('MULTIPLY',g.f('ADD',crest,g.f('MULTIPLY',g.f('MULTIPLY',crest,crest),.26)),am)
    fetch=g.f('ADD',train((.57,2.49,0),-1.76,12.8,.032),train((1.73,.98,0),-1.40,8.1,.029))
    fetch=g.f('ADD',fetch,train((-.24,.85,0),-.92,5.4,.074))
    # Unresolved wave crests blend into a broader slope towards the horizon.
    dist=g.node('ShaderNodeCameraData').outputs['View Distance']
    visible=g.map(dist,310,3650,.88,.09)
    height=g.f('MULTIPLY',fetch,g.map(gust,.24,.73,.37,1.28))
    b=g.node('ShaderNodeBump','Intersecting wind seas');g.put(b.inputs['Normal'],base)
    g.put(b.inputs['Strength'],visible);b.inputs['Distance'].default_value=.88
    g.put(b.inputs['Height'],height);g.put(out['Normal'],b.outputs[0]);g.arrange()
    foam=next(n for n in bpy.data.node_groups if n.name.startswith('Surf  •  spilling'))
    g=Graph(foam);i=next(n for n in foam.nodes if n.type=='GROUP_INPUT').outputs
    o=next(n for n in foam.nodes if n.type=='GROUP_OUTPUT').inputs
    old=o['Foam'].links[0].from_socket
    xy=g.vec('ADD',i['Position'],g.vec('SCALE',(-.46,.35,0),i['Seconds']))
    warp=g.vec('ADD',xy,g.vec('SCALE',g.noise(xy,.14,2.6,color=True),3.7))
    cells=g.noise(g.vec('MULTIPLY',warp,(.23,.95,.08)),.34,1.7,.55,label='Small collapsing wind crests')
    patch=g.noise(xy,.027,3,.49,label='Wind streak, then a calm interval')
    caps=g.f('MULTIPLY',g.map(cells,.676,.749,0,.82),g.map(patch,.45,.69,0,.95))
    caps=g.f('MULTIPLY',caps,g.map(i['Bank distance'],9,36,0,1))
    o_far=g.map(g.node('ShaderNodeCameraData').outputs['View Distance'],900,3200,1,.26)
    g.put(o['Foam'],g.f('MAXIMUM',old,g.f('MULTIPLY',caps,o_far)));g.arrange()
    m=next(m for m in bpy.data.materials if m.name.startswith('English Channel  |'))
    bs=next(k for k in m.node_tree.nodes if k.type=='BSDF_PRINCIPLED')
    bs.inputs['Specular IOR Level'].default_value=.41
    offshore_swell()
def offshore_swell():
    """Resolved wind waves grow outside the swash zone; mark broken crest tips for the surface shader."""
    water=next(ob for ob in bpy.data.objects if ob.name.startswith('English Channel  •'))
    tree=water.modifiers[0].node_group;g=Graph(tree)
    out=next(v for v in tree.nodes if v.type=='GROUP_OUTPUT');prev=out.inputs['Geometry'].links[0].from_socket
    pos=g.node('GeometryNodeInputPosition').outputs[0];sec=g.node('GeometryNodeInputSceneTime').outputs['Seconds']
    d=g.node('GeometryNodeInputNamedAttribute');d.data_type='FLOAT';d.inputs['Name'].default_value='Distance from strand (m)'
    reach=g.f('MULTIPLY',g.map(d.outputs['Attribute'],5,35,0,1),g.map(d.outputs['Attribute'],190,530,1,0))
    wind=g.noise(pos,.014,2.8,rough=.58,label='Short wind fetches crossing the ebb')
    warp=g.vec('ADD',pos,g.vec('SCALE',g.noise(pos,.017,2.8,color=True),19.6))
    def wave(k,speed):
        v=g.node('ShaderNodeVectorMath');v.operation='DOT_PRODUCT';g.put(v.inputs[0],warp);g.put(v.inputs[1],k)
        return g.f('SINE',g.f('ADD',v.outputs['Value'],g.f('MULTIPLY',sec,speed)))
    a=wave((.16,.243,0),-1.58);b=wave((-.092,.297,0),-1.71);c=wave((.252,.094,0),-1.43)
    combo=g.f('ADD',g.f('ADD',g.f('MULTIPLY',a,.48),g.f('MULTIPLY',b,.34)),g.f('MULTIPLY',c,.18))
    amp=g.f('MULTIPLY',reach,g.map(wind,.28,.73,.24,.69))
    z=g.f('MULTIPLY',amp,g.f('ADD',combo,g.f('MULTIPLY',g.f('MULTIPLY',combo,combo),.32)))
    offset=g.node('ShaderNodeCombineXYZ');g.put(offset.inputs['Z'],z)
    shape=g.node('GeometryNodeSetPosition','Wind swell across the Channel');g.put(shape.inputs['Geometry'],prev);g.put(shape.inputs['Offset'],offset.outputs[0])
    grow=g.node('GeometryNodeStoreNamedAttribute','Small white horses in the stronger gusts');grow.data_type='FLOAT';grow.domain='POINT'
    grow.inputs['Name'].default_value='Breaking wind wave';g.put(grow.inputs['Geometry'],shape.outputs[0])
    g.put(grow.inputs['Value'],g.f('MULTIPLY',reach,g.f('MULTIPLY',g.map(combo,.50,.86,0,1),g.map(wind,.40,.63,0,1))))
    g.put(out.inputs['Geometry'],grow.outputs[0]);g.arrange()
    gem=next(n for n in bpy.data.node_groups if n.name.startswith('Surf  •  spilling'))
    g=Graph(gem);i=next(v for v in gem.nodes if v.type=='GROUP_INPUT').outputs
    out=next(v for v in gem.nodes if v.type=='GROUP_OUTPUT').inputs['Foam'];old=out.links[0].from_socket
    tips=g.node('ShaderNodeAttribute','Foam on the steepest windward crests');tips.attribute_name='Breaking wind wave'
    coords=g.vec('ADD',i['Position'],g.vec('SCALE',(-.31,-.54,0),i['Seconds']))
    edge=g.noise(g.vec('MULTIPLY',coords,(.63,1.17,.3)),.68,3.4,rough=.61)
    tip=g.f('MULTIPLY',g.map(tips.outputs['Fac'],.26,.84,0,.89),g.map(edge,.34,.69,.01,1))
    g.put(out,g.f('MAXIMUM',old,tip));g.arrange()
