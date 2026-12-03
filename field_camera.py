"""Scatter close-up meadow detail wherever an artist moves the active camera."""
import bpy
from mathutils import Vector

def add(root, terrain, botanical_group, anchors):
    surfaces=[ob for ob in bpy.context.scene.objects if ob.type=='MESH' and ob.name.startswith('Downland')]
    if not surfaces:
        return
    tree=bpy.data.node_groups.new("Grassland | camera-distance detail","GeometryNodeTree")
    tree.interface.new_socket(name="Geometry",in_out='INPUT',socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name="Geometry",in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def node(typ,xy,label):
        n=tree.nodes.new(typ);n.location=xy;n.label=label
        return n
    link=tree.links.new
    def assign(socket,value):
        if isinstance(value,bpy.types.NodeSocket):
            link(value,socket)
        else:
            socket.default_value=value
    def math(op,a,b,xy,label):
        n=node('ShaderNodeMath',xy,label);n.operation=op
        assign(n.inputs[0],a);assign(n.inputs[1],b)
        return n.outputs[0]
    def distance(a,b,xy,label):
        n=node('ShaderNodeVectorMath',xy,label);n.operation='DISTANCE'
        assign(n.inputs[0],a);assign(n.inputs[1],b)
        return n.outputs['Value']
    def fade(source,a,b,c,d,xy,label):
        n=node('ShaderNodeMapRange',xy,label)
        for i,value in enumerate([source,a,b,c,d]):
            assign(n.inputs[i],value)
        n.interpolation_type='SMOOTHERSTEP'
        return n.outputs[0]
    pos=node('GeometryNodeInputPosition',(-1260,-410),'Ground position').outputs[0]
    cam=node('GeometryNodeInputActiveCamera',(-1580,780),'Active camera')
    where=node('GeometryNodeObjectInfo',(-1360,755),'Camera position');link(cam.outputs[0],where.inputs['Object'])
    cam_pos=where.outputs['Location']
    split=node('ShaderNodeSeparateXYZ',(-1160,800),'Select nearby survey sections');link(cam_pos,split.inputs[0])
    cam_x=split.outputs['X']
    joined=node('GeometryNodeJoinGeometry',(-110,845),'Nearby grassland')
    for i,ob in enumerate(surfaces):
        bounds=[(ob.matrix_world@Vector(v)).x for v in ob.bound_box]
        lo=min(bounds);hi=max(bounds)
        y=850-i*135
        info=node('GeometryNodeObjectInfo',(-920,y),ob.name)
        info.inputs['Object'].default_value=ob
        info.hide=True
        pass_x=node('ShaderNodeMath',(-700,y),'Within range of survey section');pass_x.operation='COMPARE'
        link(cam_x,pass_x.inputs[0]);pass_x.inputs[1].default_value=(lo+hi)/2;pass_x.inputs[2].default_value=(hi-lo)/2+55
        pass_x.hide=True
        gate=node('GeometryNodeSwitch',(-465,y),'Cull distant section');gate.input_type='GEOMETRY'
        link(pass_x.outputs[0],gate.inputs['Switch']);link(info.outputs['Geometry'],gate.inputs['True']);gate.hide=True
        link(gate.outputs[0],joined.inputs[0])
    d=distance(pos,cam_pos,(-1010,-1240),'Camera falloff')
    proximity=fade(d,3.,37.,58.,0.,(-780,-1250),'Tufts per square metre')
    path=node('GeometryNodeInputNamedAttribute',(-1130,-1490),'South Downs Way')
    path.data_type='FLOAT';path.inputs['Name'].default_value='path_margin'
    margin=fade(path.outputs['Attribute'],-.02,.71,0,1,(-900,-1500),'Grass along path verge')
    elevation=node('ShaderNodeSeparateXYZ',(-1020,-1740),'Keep shingle and river open');link(pos,elevation.inputs[0])
    upland=fade(elevation.outputs['Z'],1.9,4.4,0,1,(-795,-1750),'Exclude saltwater')
    density=math('MULTIPLY',proximity,margin,(-545,-1260),'Exposed grassland')
    density=math('MULTIPLY',density,upland,(-310,-1290),'Dry turf')
    for i,(x,offset) in enumerate(anchors):
        target=(x,float(terrain.edge_y(x))+offset,float(terrain.top_z(x,offset)))
        dist=distance(pos,target,(-845+i*265,-2090),'Authored botanical study')
        feather=fade(dist,20.,42.,0,1,(-790+i*265,-2310),'Feather existing planting')
        density=math('MULTIPLY',density,feather,(-70+i*190,-1450),'Distance from planted study')
    place=node('GeometryNodeDistributePointsOnFaces',(45,535),'Surface-rooted vegetation')
    link(joined.outputs[0],place.inputs['Mesh'])
    link(density,place.inputs['Density'])
    place.inputs['Seed'].default_value=839
    near=math('GREATER_THAN',proximity,.02,(-320,-1050),'Only distribute inside camera radius')
    link(near,place.inputs['Selection'])
    def random_value(typ,a,b,seed,xy,label):
        n=node('FunctionNodeRandomValue',xy,label);n.data_type=typ
        n.inputs['Min'].default_value=a;n.inputs['Max'].default_value=b;n.inputs['Seed'].default_value=seed
        return n.outputs[0]
    grass=random_value('INT',0,8,504,(270,150),'Fescue and tor-grass')
    herbs=random_value('INT',9,17,587,(270,-20),'Seed culms and broadleaves')
    vari=random_value('FLOAT',0.,1.,174,(50,-105),'Species diversity')
    choose=node('GeometryNodeSwitch',(495,195),'Local species');choose.input_type='INT'
    link(math('GREATER_THAN',vari,.90,(270,-230),'Occasional taller flora'),choose.inputs['Switch'])
    link(grass,choose.inputs['False']);link(herbs,choose.inputs['True'])
    spin=random_value('FLOAT_VECTOR',(-.08,-.09,0),(.08,.09,6.283185),364,(506,-140),'Individual lean')
    size=random_value('FLOAT',.63,1.25,638,(704,-164),'Growth variation')
    data=place.outputs['Points']
    for i,(typ,name,socket) in enumerate([('INT','Species',choose.outputs[0]),('FLOAT_VECTOR','Lean',spin),('FLOAT_VECTOR','Growth',size)]):
        attr=node('GeometryNodeStoreNamedAttribute',(350+i*175,576),name)
        attr.data_type=typ;attr.inputs['Name'].default_value=name
        link(data,attr.inputs['Geometry']);link(socket,attr.inputs['Value'])
        data=attr.outputs['Geometry']
    species=node('GeometryNodeGroup',(943,572),'Wind-swept botanical collection');species.node_tree=botanical_group
    link(data,species.inputs['Geometry'])
    out=node('NodeGroupOutput',(1174,570),'Close-up details');link(species.outputs['Geometry'],out.inputs[0])
    me=bpy.data.meshes.new('Procedural meadow host')
    host=bpy.data.objects.new('Walking camera | supplementary meadow detail',me)
    root.objects.link(host)
    host['Placement']='Adds close-range botanical geometry across the full dry downland under the active camera.'
    mod=host.modifiers.new('Grassland at walking distance','NODES');mod.node_group=tree
    return host
