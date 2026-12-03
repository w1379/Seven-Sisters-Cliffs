"""Daylight, aerial perspective and photographic viewpoints for Seven Sisters."""
from pathlib import Path
import math, os, bpy, numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parent
TITLE="Seven Sisters"

def gpu():
    scene = bpy.context.scene
    scene.cycles.device = 'CPU'
    if os.environ.get('SS_DEVICE', 'AUTO').upper() == 'CPU':
        return
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX', 'METAL', 'HIP', 'ONEAPI', 'CUDA'):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        if any(d.type == backend for d in prefs.devices):
            for device in prefs.devices:
                device.use = device.type == backend
            scene.cycles.device = 'GPU'
            return

def configure():
    s=bpy.context.scene;s.name='Seven Sisters | Channel daylight'
    s.render.engine='CYCLES';gpu()
    s.cycles.samples=72;s.cycles.preview_samples=20;s.cycles.use_denoising=True
    s.cycles.adaptive_threshold=.022;s.cycles.max_bounces=5
    s.cycles.diffuse_bounces=2;s.cycles.glossy_bounces=3;s.cycles.transmission_bounces=3
    s.cycles.sample_clamp_direct=5.5;s.cycles.sample_clamp_indirect=1.75;s.cycles.caustics_reflective=False;s.cycles.caustics_refractive=False
    s.cycles.transparent_max_bounces=4;s.cycles.volume_bounces=0
    s.render.resolution_x=3840;s.render.resolution_y=2160;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_depth='8'
    s.render.fps=24;s.frame_start=1;s.frame_end=144
    s.unit_settings.system='METRIC'
    s.view_settings.view_transform='Khronos PBR Neutral'
    s.view_settings.look='None';s.view_settings.exposure=-.13
    s.render.film_transparent=False
    s.render.image_settings.color_mode='RGB'
    s.render.use_file_extension=True
    bpy.context.preferences.filepaths.save_version=0
    return s

def daylight():
    s=bpy.context.scene
    world=bpy.data.worlds.new('Channel air | sun from the southeast');s.world=world;world.use_nodes=True
    t=world.node_tree;t.nodes.clear()
    coord=t.nodes.new('ShaderNodeTexCoord');coord.location=(-700,90)
    rot=t.nodes.new('ShaderNodeMapping');rot.location=(-480,90)
    rot.label='Rotate the sun and all sky reflections';rot.inputs['Rotation'].default_value[2]=math.radians(94)
    env=t.nodes.new('ShaderNodeTexEnvironment');env.location=(-235,90)
    env.image=bpy.data.images.load(str(ROOT/'assets/channel-daylight.hdr'),check_existing=True)
    env.image.name='Channel daylight | 8K pure sky • Poly Haven'
    env.label='Unclipped sun and broken fair-weather cumulus'
    bg=t.nodes.new('ShaderNodeBackground');bg.location=(55,100);bg.inputs['Strength'].default_value=.93
    out=t.nodes.new('ShaderNodeOutputWorld');out.location=(305,100)
    t.links.new(coord.outputs['Generated'],rot.inputs[0]);t.links.new(rot.outputs[0],env.inputs[0])
    t.links.new(env.outputs[0],bg.inputs[0]);t.links.new(bg.outputs[0],out.inputs['Surface'])
    shape_daylight(world)
    import skylook
    skylook.apply(world)

def shape_daylight(world):
    """Separate the hard solar disc from soft sky irradiance for controllable raking light."""
    t=world.node_tree;n=t.nodes;link=t.links.new
    coord=next(a for a in n if a.type=='TEX_COORD')
    env=next(a for a in n if a.type=='TEX_ENVIRONMENT')
    bg=next(a for a in n if a.type=='BACKGROUND')
    rot=next(a for a in n if a.type=='MAPPING')
    rot.inputs['Rotation'].default_value[2]=math.radians(14)
    limited=n.new('ShaderNodeVectorMath');limited.operation='MINIMUM';limited.label='Soft skylight without solar disc';limited.location=(30,-100)
    limited.inputs[1].default_value=(2.4,2.55,2.85);link(env.outputs[0],limited.inputs[0])
    sky=n.new('ShaderNodeBackground');sky.label='Blue fill in cliff shadows';sky.location=(285,-100)
    sky.inputs[1].default_value=.70;link(limited.outputs[0],sky.inputs[0])
    elev=n.new('ShaderNodeSeparateXYZ');elev.location=(-460,460);link(coord.outputs['Generated'],elev.inputs[0])
    low=n.new('ShaderNodeMapRange');low.label='Sea-level atmospheric veil';low.location=(-220,480)
    low.inputs[1].default_value=-.025;low.inputs[2].default_value=.27;low.inputs[3].default_value=.86;low.inputs[4].default_value=.06
    link(elev.outputs['Z'],low.inputs[0])
    tint=n.new('ShaderNodeMixRGB');tint.label='Clear blue at the marine horizon';tint.location=(15,360)
    tint.inputs[2].default_value=(.57,.79,1.10,1)
    link(low.outputs[0],tint.inputs[0]);link(env.outputs[0],tint.inputs[1]);link(tint.outputs[0],bg.inputs[0])
    bg.inputs[1].default_value=.98;bg.location=(270,290)
    ray=n.new('ShaderNodeLightPath');ray.location=(55,-390)
    mx=n.new('ShaderNodeMath');mx.operation='MAXIMUM';mx.location=(280,-340);mx.label='Camera and specular reflections'
    link(ray.outputs['Is Camera Ray'],mx.inputs[0]);link(ray.outputs['Is Glossy Ray'],mx.inputs[1])
    mix=n.new('ShaderNodeMixShader');mix.location=(505,100)
    link(mx.outputs[0],mix.inputs[0]);link(sky.outputs[0],mix.inputs[1]);link(bg.outputs[0],mix.inputs[2])
    out=next(a for a in n if a.type=='OUTPUT_WORLD');out.location=(770,100);link(mix.outputs[0],out.inputs[0])
    light=bpy.data.lights.new('Sun | chalk in raking light','SUN');light.energy=4.3;light.angle=math.radians(.92);light.color=(1,.929,.820)
    ob=bpy.data.objects.new('Sun | southeast over the Channel',light);bpy.context.scene.collection.objects.link(ob)
    ob.rotation_euler=Vector((-.64,.71,-.49)).to_track_quat('-Z','Y').to_euler()
    ob.location=(60,-60,280)

def broken_light():
    # A partly cloudy afternoon produces broad, uneven illumination across the downs.
    s=bpy.context.scene;me=bpy.data.meshes.new('Cloud shadow | high sheet')
    me.from_pydata([(-15000,-14000,850),(15000,-14000,850),(15000,13000,850),(-15000,13000,850)],[],[(0,1,2,3)])
    ob=bpy.data.objects.new('Cumulus | shifting shade on the downs',me);s.collection.objects.link(ob)
    ob.visible_camera=False;ob.visible_glossy=False;ob.visible_diffuse=False;ob.visible_transmission=False
    ob.display_type='WIRE';ob.hide_select=True
    mat=bpy.data.materials.new('Cumulus | penumbra');mat.use_nodes=True;t=mat.node_tree;t.nodes.clear();n=t.nodes
    tex=n.new('ShaderNodeTexCoord');tex.location=(-710,0)
    size=n.new('ShaderNodeVectorMath');size.operation='MULTIPLY';size.location=(-515,0)
    size.inputs[1].default_value=(.00132,.00212,.001)
    t.links.new(tex.outputs['Object'],size.inputs[0])
    cloud=n.new('ShaderNodeTexNoise');cloud.location=(-315,0);cloud.inputs['Scale'].default_value=1;cloud.inputs['Detail'].default_value=2.5;cloud.inputs['Roughness'].default_value=.54
    t.links.new(size.outputs[0],cloud.inputs['Vector'])
    r=n.new('ShaderNodeValToRGB');r.label='Sun breaks and cool cloud penumbra';r.location=(-75,0)
    ramp=r.color_ramp;ramp.elements[0].position=.27;ramp.elements[0].color=(.39,.48,.64,1)
    ramp.elements[1].position=.57;ramp.elements[1].color=(1,1,1,1)
    tr=n.new('ShaderNodeBsdfTransparent');tr.location=(170,0);t.links.new(cloud.outputs['Fac'],r.inputs[0]);t.links.new(r.outputs[0],tr.inputs[0])
    out=n.new('ShaderNodeOutputMaterial');out.location=(390,0);t.links.new(tr.outputs[0],out.inputs[0]);me.materials.append(mat)
    ob.keyframe_insert(data_path='location',frame=1);ob.location.x=18;ob.location.y=4;ob.keyframe_insert(data_path='location',frame=144)

def atmosphere():
    s=bpy.context.scene
    # A filtered material pass follows the lens' circle of confusion at the skyline.
    # An unfiltered depth comparison leaves speckles around out-of-focus grass and distant cliff edges.
    label='Marine aerial perspective'
    aov=s.view_layers[0].aovs.add();aov.name=label;aov.type='VALUE'
    depthgroup=bpy.data.node_groups.new('Atmosphere | optical distance','ShaderNodeTree')
    depthgroup.interface.new_socket(name='Attenuation',in_out='OUTPUT',socket_type='NodeSocketFloat')
    distance=depthgroup.nodes.new('ShaderNodeCameraData');distance.location=(-350,0)
    fade=depthgroup.nodes.new('ShaderNodeMapRange');fade.location=(-125,0)
    fade.inputs[1].default_value=65;fade.inputs[2].default_value=6600;fade.inputs[4].default_value=.32
    depthgroup.links.new(distance.outputs['View Distance'],fade.inputs[0])
    dest=depthgroup.nodes.new('NodeGroupOutput');dest.location=(100,0);depthgroup.links.new(fade.outputs[0],dest.inputs[0])
    for mat in bpy.data.materials:
        tree=mat.node_tree
        if not tree:continue
        op=next((v for v in tree.nodes if v.type=='OUTPUT_MATERIAL'),None)
        if not op:continue
        dep=tree.nodes.new('ShaderNodeGroup');dep.node_tree=depthgroup;dep.location=(op.location.x,op.location.y-235)
        output=tree.nodes.new('ShaderNodeOutputAOV');output.aov_name=label;output.location=(op.location.x+210,op.location.y-235)
        tree.links.new(dep.outputs[0],output.inputs['Value'])
    t=bpy.data.node_groups.new('Channel air | distance grading','CompositorNodeTree')
    s.compositing_node_group=t;t.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    n=t.nodes;link=t.links.new
    src=n.new('CompositorNodeRLayers');src.location=(-680,50)
    src.layer=s.view_layers[0].name
    mix=n.new('ShaderNodeMix');mix.data_type='RGBA';mix.location=(55,65);mix.label='Sea air • blue-grey scatter'
    mix.inputs[7].default_value=(.56,.68,.85,1)
    link(src.outputs[label],mix.inputs[0]);link(src.outputs['Image'],mix.inputs[6])
    out=n.new('NodeGroupOutput');out.location=(290,65);link(mix.outputs[2],out.inputs[0])

def summer_fields():
    m=bpy.data.materials.get('Chalk downland | grazed turf and sheep paths')
    if not m:return
    t=m.node_tree;n=t.nodes;link=t.links.new
    bs=next(a for a in n if a.type=='BSDF_PRINCIPLED')
    raw=bs.inputs['Base Color'].links[0].from_socket
    fr=n.new('NodeFrame');fr.label='July fields | Sentinel-2B, 29 July 2024';fr.location=(-1250,1150)
    def add(kind,loc,label):
        a=n.new(kind);a.parent=fr;a.location=loc;a.label=label;return a
    chlor=add('ShaderNodeVectorMath',(650,-400),'Chlorophyll in open summer downland')
    chlor.operation='MULTIPLY';chlor.inputs[1].default_value=(.60,.80,.69)
    link(raw,chlor.inputs[0]);src=chlor.outputs[0]
    pos=add('ShaderNodeNewGeometry',(0,150),'World position in metres')
    scan=bpy.data.images.load(str(ROOT/'assets/pasture-mosaic.jpg'),check_existing=True)
    scan.name='Chalk turf | grazed ground mosaic';scan.colorspace_settings.name='Non-Color'
    mos=add('ShaderNodeTexNoise',(-170,-560),'Gradual changes in turf direction')
    mos.inputs['Scale'].default_value=.023;mos.inputs['Detail'].default_value=2.7
    link(pos.outputs['Position'],mos.inputs['Vector'])
    warp=add('ShaderNodeVectorMath',(30,-550),'Irregular growth and grazing');warp.operation='SCALE';warp.inputs['Scale'].default_value=9.8
    link(mos.outputs['Color'],warp.inputs[0])
    world=add('ShaderNodeVectorMath',(240,-540),'Weathered surface coordinates');world.operation='ADD'
    link(pos.outputs['Position'],world.inputs[0]);link(warp.outputs[0],world.inputs[1])
    grays=[]
    for i,period in enumerate((16.8,37.1)):
        vec=add('ShaderNodeVectorMath',(430,-650-i*290),'Turf sample area');vec.operation='SCALE';vec.inputs['Scale'].default_value=1/period
        if i:
            rotate=add('ShaderNodeVectorRotate',(260,-945),'Cross-direction pasture grain')
            rotate.rotation_type='Z_AXIS';rotate.inputs['Angle'].default_value=math.radians(37)
            link(world.outputs[0],rotate.inputs['Vector']);link(rotate.outputs[0],vec.inputs[0])
        else:link(world.outputs[0],vec.inputs[0])
        tx=add('ShaderNodeTexImage',(650,-650-i*290),'Grazed grass, chalk flecks and moss');tx.image=scan;link(vec.outputs[0],tx.inputs[0]);grays.append(tx.outputs[0])
    stack=add('ShaderNodeMixRGB',(940,-650),'Interleaved grass scales');stack.inputs[0].default_value=.31
    link(grays[0],stack.inputs[1]);link(grays[1],stack.inputs[2])
    fac=add('ShaderNodeVectorMath',(1150,-650),'Measured albedo variation');fac.operation='SCALE';fac.inputs['Scale'].default_value=1.99;link(stack.outputs[0],fac.inputs[0])
    texture=add('ShaderNodeVectorMath',(1370,-540),'Worn and sheltered downland');texture.operation='MULTIPLY';link(src,texture.inputs[0]);link(fac.outputs[0],texture.inputs[1]);src=texture.outputs[0]
    partial=add('ShaderNodeMixRGB',(1570,-510),'Fine texture within larger fields')
    partial.inputs[0].default_value=.72;link(chlor.outputs[0],partial.inputs[1]);link(src,partial.inputs[2]);src=partial.outputs[0]
    bump=add('ShaderNodeBump',(1140,-890),'Grass hummocks and coarse grains')
    bump.inputs['Strength'].default_value=.31;bump.inputs['Distance'].default_value=.083
    link(stack.outputs[0],bump.inputs['Height'])
    if bs.inputs['Normal'].links:link(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],bs.inputs['Normal'])
    off=add('ShaderNodeVectorMath',(200,160),'Survey origin');off.operation='ADD';off.inputs[1].default_value=(4400,1500,0);link(pos.outputs['Position'],off.inputs[0])
    size=add('ShaderNodeVectorMath',(410,160),'12 km × 6.8 km crop');size.operation='MULTIPLY';size.inputs[1].default_value=(1/12000,1/6800,0);link(off.outputs[0],size.inputs[0])
    im=add('ShaderNodeTexImage',(610,160),'Observed field and scrub boundaries')
    im.image=bpy.data.images.load(str(ROOT/'assets/sussex-july.png'),check_existing=True)
    im.image.colorspace_settings.name='Non-Color';im.extension='EXTEND';link(size.outputs[0],im.inputs[0])
    norm=add('ShaderNodeVectorMath',(900,180),'Normalize summer downland colour');norm.operation='MULTIPLY'
    norm.inputs[1].default_value=(3.75,3.38,5.1);link(im.outputs[0],norm.inputs[0])
    macro=add('ShaderNodeVectorMath',(1110,180),'Modulate the living sward');macro.operation='MULTIPLY'
    link(norm.outputs[0],macro.inputs[0]);link(src,macro.inputs[1])
    attr=add('ShaderNodeAttribute',(570,-140),'Protect pale cliff lip');attr.attribute_name='inland'
    fade=add('ShaderNodeMapRange',(880,-120),'Blend away from the cliff lip')
    fade.inputs[1].default_value=15;fade.inputs[2].default_value=70;fade.inputs[3].default_value=0.;fade.inputs[4].default_value=.93
    link(attr.outputs['Fac'],fade.inputs[0])
    blend=add('ShaderNodeMixRGB',(1320,100),'Summer fields');link(fade.outputs[0],blend.inputs[0]);link(src,blend.inputs[1]);link(macro.outputs[0],blend.inputs[2]);link(blend.outputs[0],bs.inputs['Base Color'])

def cameras():
    import terrain as t
    s=bpy.context.scene
    col=bpy.data.collections.new('Photography | stills and flight');s.collection.children.link(col)
    def camera(name,loc,target,lens):
        data=bpy.data.cameras.new(name);data.lens=lens;data.clip_end=180000;data.clip_start=.15
        data.display_size=4;ob=bpy.data.objects.new(name,data);col.objects.link(ob)
        ob.location=loc;ob.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
        return ob
    def height(x,y):return float(t.top_z(x,y-t.edge_y(x)))
    def grass(x,d,h):return (x,float(t.edge_y(x))+d,float(t.top_z(x,d))+h)
    cameras=[
        ('01 | Haven Brow',(-350,-286,43),(610,-91,37),79),
        ('02 | The eastward folds',(702,-245,125),(1395,-46,36),49),
        ('03 | Above Birling Gap',(3707,-278,113),(2920,3,36),53),
        ('04 | Salt and flint',(2065,-87,3.2),(2188,-47,17),29),
        ('05 | On the South Downs Way',grass(355,4,1.15),(1050,-97,51),37),
        ('06 | Cuckmere Haven',(-865,-263,height(-865,-263)+1.82),(435,-188,36),55),
        ('13 | Sunbreak on Haven Brow',(-490,-191,4.1),(675,-117,33),141),
        ('14 | The shingle spit',(-595,float(t.shore_y(-595))+2.6,2.14),(420,-97,29),92),
        ('07 | Tidal shelves',(3050,-145,239),(3130,-40,12),35),
        ('08 | Herb-rich chalk turf',grass(3280,4.2,.62),grass(3287,3,.57),38),
    ]
    obs=[camera(*c) for c in cameras]
    def move(name,lens,keys):
        f,loc,target=keys[0];ob=camera(name,loc,target,lens)
        for f,loc,target in keys:
            ob.location=loc;ob.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
            ob.keyframe_insert(data_path='location',frame=f);ob.keyframe_insert(data_path='rotation_euler',frame=f)
        action=ob.animation_data.action;action.name=name+' • camera move'
        # Steady velocity in the shot, including at its edit boundaries.
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for pt in fc.keyframe_points:
                            pt.interpolation='BEZIER';pt.handle_left_type='AUTO_CLAMPED';pt.handle_right_type='AUTO_CLAMPED'
        return ob
    move('09 | Glide over Haven Brow',42,[(-28,(15,-274,133),(543,-75,35)),(1,(40,-262,133),(562,-74,35)),
        (60,(91,-242,132),(605,-71,33)),(120,(143,-230,128),(658,-69,32)),(147,(166,-227,125),(684,-69,32))])
    move('11 | At the surf line',30,[(-16,(2429,-16,2.70),(2543,38,17)),(1,(2432,-15.6,2.73),(2547,38.2,17.2)),
        (43,(2440,-14.3,2.86),(2556,38.8,17.4)),(84,(2448,-12,3.0),(2565,39.0,17.2)),(100,(2451,-11,3.06),(2569,39.2,17.1))])
    move('12 | Last light at Birling',39,[(-18,(3732,-253,81),(2775,-18,43)),(1,(3721,-250,80),(2760,-17,43)),
        (43,(3697,-244,78.2),(2730,-13,42.3)),(84,(3674,-237,76.7),(2700,-10,41.6)),(103,(3663,-234,76),(2687,-9,41.3))])
    s.frame_set(1);s.camera=obs[1]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.clip_end=180000
                space.region_3d.view_perspective='CAMERA'
                space.region_3d.view_distance=680;space.region_3d.view_location=(600,-67,33)
                space.overlay.show_overlays=False
                space.shading.color_type='MATERIAL'
    return obs

def evening(day,cam):
    s=day.copy();s.name='Seven Sisters | last light';s.cycles.sample_clamp_direct=18.
    sun=next(o for o in s.collection.objects if o.type=='LIGHT' and o.data.type=='SUN')
    s.collection.objects.unlink(sun)
    assert sun.name in day.objects
    sky=bpy.data.worlds.new('Channel air | last light');s.world=sky;sky.use_nodes=True
    t=sky.node_tree;n=t.nodes;n.clear();link=t.links.new
    coord=n.new('ShaderNodeTexCoord');coord.location=(-610,20)
    rot=n.new('ShaderNodeMapping');rot.location=(-398,20);rot.inputs['Rotation'].default_value[2]=math.radians(140)
    hdr=n.new('ShaderNodeTexEnvironment');hdr.location=(-170,20);hdr.image=bpy.data.images.load(str(ROOT/'assets/channel-evening.hdr'),check_existing=True)
    hdr.image.name='Evening light | Qwantani • Poly Haven'
    bg=n.new('ShaderNodeBackground');bg.location=(70,20);bg.inputs[1].default_value=.8
    out=n.new('ShaderNodeOutputWorld');out.location=(300,20)
    link(coord.outputs['Generated'],rot.inputs[0]);link(rot.outputs[0],hdr.inputs[0]);link(hdr.outputs[0],bg.inputs[0]);link(bg.outputs[0],out.inputs[0])
    s.compositing_node_group=day.compositing_node_group.copy()
    s.compositing_node_group.name='Channel air | evening sea mist'
    next(a for a in s.compositing_node_group.nodes if a.type=='R_LAYERS').scene=s
    next(a for a in s.compositing_node_group.nodes if a.type=='MIX').inputs[7].default_value=(.68,.53,.50,1)
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=-.62
    s.camera=cam
    return s
