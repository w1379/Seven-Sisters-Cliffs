"""Photographic visible world grading for the Seven Sisters cameras (Blender 5.2)."""
import bpy

from coast import Graph, group


def _grade():
    g, i, o = group('Marine sky  •  distant air and cumulus colour',
                    [('Photograph','Color'), ('Ray elevation','Float')], [('Colour','Color')])
    src, h = i['Photograph'], i['Ray elevation']
    split = g.node('ShaderNodeSeparateColor', 'Measured colour of the sky')
    g.put(split.inputs['Color'], src)
    r, b = split.outputs['Red'], split.outputs['Blue']
    ratio = g.f('DIVIDE', r, g.f('MAXIMUM', b, .001))
    # The same clear blue is less saturated closer to the horizon. Cloud droplets scatter more neutrally.
    clean = g.map(h, -.015, .23, .62, .32, 'Expected blue at this elevation')
    purity = g.f('DIVIDE', g.f('SUBTRACT',ratio,clean),g.f('SUBTRACT',1,clean))
    clouds = g.map(purity,.01,.87,0,1,'Photographed cloud opacity')
    ramp = g.node('ShaderNodeValToRGB','Blue air rising from the Channel horizon')
    cr=ramp.color_ramp;cr.interpolation='EASE'
    cr.elements.remove(cr.elements[1]);cr.elements[0].position=0;cr.elements[0].color=(.58,.88,1.17,1)
    for idx, value in [(0.056,(.285,.605,1.08)),(.18,(.086,.343,.88)),(.49,(.041,.207,.615)),(1,(.03,.151,.48))]:
        c=cr.elements.new(idx);c.color=(*value,1)
    g.put(ramp.inputs['Fac'],h)
    light = g.vec('MULTIPLY',src,(2.00,1.94,1.76),'Natural contrast on sunlit vapour')
    light = g.vec('ADD',light,(.03,.055,.087),'Cool reflected light on cloud bases')
    sky = g.mix(clouds,ramp.outputs['Color'],light,'Retain the cloud shapes from the photograph')
    original=g.vec('MULTIPLY',src,(1.27,1.49,1.51),'Preserve colour variation across azimuths')
    sky=g.mix(.18,sky,original)
    veil=g.map(h,-.014,.045,.55,0,'Thin haze over the sea horizon')
    sky=g.mix(veil,sky,(.60,.86,1.04,1))
    g.put(o['Colour'],sky);g.arrange()
    return g.tree


def apply(world):
    """After studio.shape_daylight, grade only the background seen by cameras and glossy rays."""
    t=world.node_tree;g=Graph(t)
    if any(n.label=='Channel sky • photographic grade' for n in t.nodes):
        return
    env=next(n for n in t.nodes if n.type=='TEX_ENVIRONMENT')
    bg=next(n for n in t.nodes if n.type=='BACKGROUND' and n.label!='Blue fill in cliff shadows')
    coord=next(n for n in t.nodes if n.type=='TEX_COORD')
    # Sample a few degrees higher to shift the bank of fair-weather cumulus down the sky dome.
    # The actual light source and world irradiance still use the original unclipped capture.
    direction=env.inputs['Vector'].links[0].from_socket
    tracer=g.node('ShaderNodeVectorMath','Cloud height over the sea');tracer.operation='MULTIPLY_ADD'
    g.put(tracer.inputs[0],direction);tracer.inputs[1].default_value=(1,1,1.13)
    tracer.inputs[2].default_value=(0,0,.087);tracer.location=(-500,860)
    photo=g.node('ShaderNodeTexEnvironment','Photographic sky • visible atmosphere')
    photo.image=env.image;photo.interpolation='Linear';photo.location=(-280,875)
    g.put(photo.inputs['Vector'],tracer.outputs['Vector'])
    h=g.node('ShaderNodeSeparateXYZ','True ray elevation');h.location=(-250,690)
    g.put(h.inputs[0],coord.outputs['Generated'])
    grade=g.node('ShaderNodeGroup','Channel sky • photographic grade');grade.node_tree=_grade();grade.location=(10,775)
    g.put(grade.inputs['Photograph'],photo.outputs['Color']);g.put(grade.inputs['Ray elevation'],h.outputs['Z'])
    g.put(bg.inputs['Color'],grade.outputs['Colour'])
