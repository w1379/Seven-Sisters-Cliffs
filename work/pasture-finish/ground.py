"""Editable, metre-scale surface correction for the eastern chalk pasture."""
from pathlib import Path
import bpy
import numpy as np

HERE=Path(__file__).resolve().parent
KEY='Birling | pasture survey relief'
GROUP='Birling | pasture grain on the eastern scarp'
MATERIAL='Chalk downland | grazed turf and sheep paths'


def _sample(delta,origin,x,y):
    x0,y0,step=origin
    u=(x-x0)/step;v=(y-y0)/step
    inside=(u>=0)&(v>=0)&(u<delta.shape[1]-1)&(v<delta.shape[0]-1)
    out=np.zeros_like(u)
    if not inside.any():return out
    u=u[inside];v=v[inside];i=u.astype('i4');j=v.astype('i4')
    u-=i;v-=j
    out[inside]=((1-v)*((1-u)*delta[j,i]+u*delta[j,i+1])+v*((1-u)*delta[j+1,i]+u*delta[j+1,i+1]))
    return out


def _terrain():
    # This array is consumed at authoring time. The finished shape keys are native
    # Blender data and need no companion file when the project is opened elsewhere.
    with np.load(HERE/'birling-ground.npz') as ar:
        origin=ar['origin'];delta=.001*ar['adjust_mm'].astype('f4')
    changed=[]
    for obj in bpy.data.objects:
        if obj.type!='MESH':continue
        land=obj.name.startswith('Downland |')
        rooted=obj.name.startswith(('Herb-rich downland |','Coombe thickets and field hedges |','Haven Brow and coombes |','Friston Forest and inland hedge crowns |'))
        if not(land or rooted):continue
        me=obj.data
        if me.shape_keys and me.shape_keys.key_blocks.get(KEY):continue
        points=np.empty(len(me.vertices)*3,'f4')
        me.vertices.foreach_get('co',points);points=points.reshape(-1,3)
        if not len(points) or not np.any((points[:,0]>2910)&(points[:,0]<3690)):continue
        dz=_sample(delta,origin,points[:,0],points[:,1]);active=np.abs(dz)>.0001
        if not active.any():continue
        if me.shape_keys is None:obj.shape_key_add(name='Basis',from_mix=False)
        k=obj.shape_key_add(name=KEY,from_mix=False)
        k.slider_min=0;k.slider_max=1.;k.value=1.
        positions=np.empty_like(points);k.data.foreach_get('co',positions.ravel());positions[:,2]+=dz
        k.data.foreach_set('co',positions.ravel())
        changed.append((obj.name,int(active.sum()),round(float(np.max(np.abs(dz))),3)))
    return changed


def _surface():
    mat=bpy.data.materials.get(MATERIAL)
    if mat is None:raise RuntimeError('The downland material was not found')
    nt=mat.node_tree
    if any(n.type=='GROUP' and n.node_tree and n.node_tree.name==GROUP for n in nt.nodes):
        return
    original=next(n for n in nt.nodes if n.label=='Interleaved grass scales')
    photo=next(n.image for n in nt.nodes if n.type=='TEX_IMAGE' and n.label=='Grazed grass, chalk flecks and moss')
    old=original.outputs[0]
    colour_recipient=next(n for n in nt.nodes if n.label=='Measured albedo variation').inputs[0]
    height_recipient=next(n for n in nt.nodes if n.label=='Grass hummocks and coarse grains').inputs['Height']
    t=bpy.data.node_groups.get(GROUP) or bpy.data.node_groups.new(GROUP,'ShaderNodeTree')
    if not t.interface.items_tree:
        for name,direction,kind in [('Survey position','INPUT','NodeSocketVector'),('Original sample','INPUT','NodeSocketColor'),
                ('Surface colour','OUTPUT','NodeSocketColor'),('Surface height','OUTPUT','NodeSocketFloat')]:
            t.interface.new_socket(name=name,in_out=direction,socket_type=kind)
        def node(blid,label):
            n=t.nodes.new(blid);n.label=label;return n
        link=t.links.new
        def feed(v,slot):
            if isinstance(v,bpy.types.NodeSocket):link(v,slot)
            else:slot.default_value=v
        def vmath(op,a,b,label):
            n=node('ShaderNodeVectorMath',label);n.operation=op;feed(a,n.inputs[0]);feed(b,n.inputs['Scale'] if op=='SCALE' else n.inputs[1]);return n.outputs[0]
        def maths(op,a,b,label):
            n=node('ShaderNodeMath',label);n.operation=op;feed(a,n.inputs[0]);feed(b,n.inputs[1]);return n.outputs[0]
        def scalar(a,low,high,outlow,outhigh,label):
            n=node('ShaderNodeMapRange',label);n.interpolation_type='SMOOTHSTEP'
            for s,v in zip(n.inputs[:5],(a,low,high,outlow,outhigh)):feed(v,s)
            return n.outputs[0]
        def noise(v,size,detail,label):
            n=node('ShaderNodeTexNoise',label);feed(v,n.inputs['Vector']);n.inputs['Scale'].default_value=size;n.inputs['Detail'].default_value=detail;n.inputs['Roughness'].default_value=.56
            return n
        def mix(f,a,b,label):
            n=node('ShaderNodeMixRGB',label);feed(f,n.inputs[0]);feed(a,n.inputs[1]);feed(b,n.inputs[2]);return n.outputs[0]
        ins=node('NodeGroupInput','Birling survey coordinates');out=node('NodeGroupOutput','Locally blended pasture');pos=ins.outputs[0]
        xyz=node('ShaderNodeSeparateXYZ','Local coastal survey metres');link(pos,xyz.inputs[0]);x,y=xyz.outputs['X'],xyz.outputs['Y']
        west=scalar(x,2170,2670,0,1,'Ease out of the western pasture')
        east=scalar(x,3575,4000,1,0,'Return to the eastern continuation')
        north=scalar(y,420,790,1,0,'Inland field transition')
        region=maths('MULTIPLY',maths('MULTIPLY',west,east,'Eastern scarp'),north,'Patch coverage')

        drift=noise(pos,.033,2.6,'Gradually changing grazing direction').outputs['Color']
        p=vmath('ADD',pos,vmath('SCALE',drift,7.6,'Metres of survey-space variation'),'Independent pasture coordinates')
        cone=vmath('MULTIPLY',p,(.83,1.14,.95),'Irregular footing among the chalk')
        macro=noise(cone,.081,3.3,'Heterogeneous grazing patches').outputs['Fac']
        mid=noise(p,.31,2.4,'Grass and exposed flints at field scale').outputs['Fac']
        # Both fields vary in world space. The original CC0 ground scan is retained
        # only for close grain, using independent projections below the metre scale.
        grain=[]
        for j,(angle,period,offset) in enumerate(((22.,2.8,(.39,.17,0)),(-49.,4.6,(.08,.61,0)))):
            rot=node('ShaderNodeVectorRotate','Independent direction of grazing sample');rot.rotation_type='Z_AXIS'
            rot.inputs['Angle'].default_value=np.radians(angle);feed(p,rot.inputs[0])
            uv=vmath('ADD',vmath('SCALE',rot.outputs[0],1/period,'Local ground field of view'),offset,'Different part of the measured ground')
            sample=node('ShaderNodeTexImage','Actual grass, chalk and worn soil');sample.image=photo;sample.extension='REPEAT';feed(uv,sample.inputs[0])
            red=node('ShaderNodeSeparateColor','Achromatic reflectance of the scan');feed(sample.outputs[0],red.inputs[0])
            grain.append(red.outputs['Red'])
        local=mix(scalar(mid,.24,.75,.06,.94,'Changes in local sward composition'),grain[0],grain[1],'Mixed ground grain')
        variation=mix(.34,macro,mid,'Several scales of grazing and regrowth')
        measured=mix(.30,variation,local,'Measured grain around aperiodic field variation')
        # Preserve the approximately 0.512 mean reflectance used by the old scan.
        measured=maths('ADD',measured,.012,'Keep the original mean field lightness')
        albedo=mix(region,ins.outputs[1],measured,'Survey-space pasture')
        height=mix(region,ins.outputs[1],maths('MULTIPLY',local,.29,'Subtle microrelief on turf'),'Near-view grass relief')
        link(albedo,out.inputs['Surface colour']);link(height,out.inputs['Surface height'])
        depths={}
        def visit(n,depth):
            if depths.get(n.name,-1)>=depth:return
            depths[n.name]=depth
            for i in n.inputs:
                for edge in i.links:visit(edge.from_node,depth+1)
        visit(out,0);row={}
        for n in t.nodes:
            d=depths.get(n.name,0);j=row.get(d,0);row[d]=j+1;n.location=(-220*d,-230*j);n.width=175
    flag=nt.nodes.new('ShaderNodeGroup');flag.node_tree=t;flag.name=GROUP;flag.label='Birling • survey-space grazing and plant grain'
    flag.parent=original.parent;flag.location=(original.location.x+235,original.location.y+85)
    geom=next(n for n in nt.nodes if n.type=='NEW_GEOMETRY' and n.label=='World position in metres')
    nt.links.new(geom.outputs['Position'],flag.inputs['Survey position']);nt.links.new(old,flag.inputs['Original sample'])
    nt.links.new(flag.outputs['Surface colour'],colour_recipient);nt.links.new(flag.outputs['Surface height'],height_recipient)


def apply():
    modified=_terrain()
    _surface()
    return modified
