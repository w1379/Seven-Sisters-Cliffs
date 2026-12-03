"""Editable, metre-scale English Channel water and foreshore; Blender 5.x."""
import math

import bpy
import numpy as np


DIST = "Distance from strand (m)"
PHASE = "Refracted swell phase"
CROSS = "Cross sea phase"
RESOLVE = "Resolved swell"


class Graph:
    """A small node-graph authoring vocabulary. All generated nodes are native Blender nodes."""
    def __init__(self, tree):
        self.tree = tree

    def node(self, kind, label=""):
        n = self.tree.nodes.new(kind)
        if label:
            n.label = label
        return n

    def put(self, dest, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, dest)
        else:
            dest.default_value = value

    def f(self, op, a, b=None, label=""):
        n = self.node("ShaderNodeMath", label)
        n.operation = op
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def vec(self, op, a, b, label=""):
        n = self.node("ShaderNodeVectorMath", label)
        n.operation = op
        self.put(n.inputs[0], a)
        self.put(n.inputs[3] if op == 'SCALE' else n.inputs[1], b)
        return n.outputs[0]

    def map(self, x, a, b, c=0., d=1., label="", smooth=True):
        n = self.node("ShaderNodeMapRange", label)
        n.interpolation_type = 'SMOOTHERSTEP' if smooth else 'LINEAR'
        n.clamp = True
        for i, v in enumerate((x, a, b, c, d)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def noise(self, p, scale, detail=2., rough=.53, label="", color=False):
        n = self.node('ShaderNodeTexNoise', label)
        self.put(n.inputs['Vector'], p)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return n.outputs['Color' if color else 'Fac']

    def mix(self, fac, a, b, label=""):
        n = self.node('ShaderNodeMixRGB', label)
        for i, v in enumerate((fac, a, b)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def arrange(self):
        # Place operators according to their inputs so every branch can be followed from left to right.
        levels = {}
        def level(n):
            if n.name not in levels:
                levels[n.name] = max((level(k.from_node) + 1 for s in n.inputs for k in s.links), default=0)
            return levels[n.name]
        used = {}
        for n in self.tree.nodes:
            col = level(n)
            n.location = (col * 230, -used.get(col, 0))
            used[col] = used.get(col, 0) + (720 if n.type == 'BSDF_PRINCIPLED' else 300)
            n.width = 185


def group(name, inputs, outputs):
    t = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    for desc, direction in ((inputs, 'INPUT'), (outputs, 'OUTPUT')):
        for label, stype in desc:
            t.interface.new_socket(name=label, in_out=direction, socket_type='NodeSocket'+stype)
    g = Graph(t)
    return g, g.node('NodeGroupInput').outputs, g.node('NodeGroupOutput').inputs


def pigment_group():
    g, i, o = group('Water colour  •  chalk bank and suspended sediment',
                    [('Position', 'Vector'), ('Bank distance', 'Float')], [('Water colour', 'Color')])
    p, d = i['Position'], i['Bank distance']
    # Wind and tidal streaks feather the offshore margin of the chalk suspension plume.
    ribbon = g.noise(g.vec('MULTIPLY', p, (.65, 1.15, .1)), .012, 3.2, label='Tidal eddies')
    cloudy = g.noise(p, .0038, 3.5, label='Suspended chalk clouds')
    mapped = g.f('ADD', d, g.f('MULTIPLY', g.f('SUBTRACT', cloudy, .5), 211))
    mapped = g.f('ADD', mapped, g.f('MULTIPLY', g.f('SUBTRACT', ribbon, .5), 68))
    shelf = g.map(mapped, 12, 200, 1, 0, 'Chalk dissolving offshore')
    deep = g.mix(cloudy, (.008, .033, .074, 1), (.015, .063, .115, 1), 'Channel blue')
    shallow = g.mix(ribbon, (.022, .103, .096, 1), (.047, .177, .156, 1), 'Mineral green')
    base = g.mix(shelf, deep, shallow)
    shoal_edge = g.f('ADD',d,g.f('MULTIPLY',g.f('SUBTRACT',cloudy,.5),245))
    shoal_edge = g.f('ADD',shoal_edge,g.f('MULTIPLY',g.f('SUBTRACT',ribbon,.5),60))
    chalk = g.map(shoal_edge,15,72,.48,0,'Milky chalk falling away at the shelf')
    base = g.mix(chalk,base,(.072,.266,.196,1),'Light returned by powdered chalk')
    # Local rockfall scars shed pale sediment. Tidal drift draws each plume along the shore.
    axis=g.node('ShaderNodeSeparateXYZ','Alongshore position');g.put(axis.inputs[0],p)
    along=g.f('SUBTRACT',axis.outputs['X'],g.f('MULTIPLY',d,.72))
    stations=[]
    for source in (340,1280,1970,3080):
        distance=g.f('ABSOLUTE',g.f('SUBTRACT',along,source))
        stations.append(g.map(distance,30,335,1,0,'Local chalk release'))
    release=g.f('MAXIMUM',g.f('MAXIMUM',stations[0],stations[1]),g.f('MAXIMUM',stations[2],stations[3]))
    drift=g.vec('ADD',p,g.vec('SCALE',g.noise(p,.012,3.1,color=True),74))
    filaments=g.noise(g.vec('MULTIPLY',drift,(.78,1.52,.1)),.020,3.4,label='Tidal streaks in suspended chalk')
    front=g.f('ADD',shoal_edge,g.f('MULTIPLY',g.f('SUBTRACT',filaments,.5),96))
    fade=g.map(front,19,159,.76,0,'Dissolving sediment front')
    density=g.f('MULTIPLY',g.f('MULTIPLY',fade,release),g.map(filaments,.30,.71,.07,.93))
    base=g.mix(density,base,(.118,.325,.274,1),'Sunlight through a chalk plume')
    # Long trains of submerged flint and chalk on the abrasion platform.
    rockfield = g.noise(g.vec('MULTIPLY', p, (.36, 1.3, .3)), .10, 3.4, label='Submerged strata')
    patches = g.map(rockfield, .45, .67, 0, .60)
    peeking = g.map(d, 3, 74, 1, 0, 'Submerged platform visibility')
    peeking = g.f('MULTIPLY', peeking, patches)
    estuary=g.map(d,-65,-8,1,0,'Sheltered river channel')
    base=g.mix(peeking, base, (.022, .096, .081, 1), 'Dark joints through the water')
    g.put(o['Water colour'],g.mix(estuary,base,(.045,.092,.074,1),'Water in the estuary'))
    g.arrange()
    return g.tree


def foam_group():
    g, i, o = group('Surf  •  spilling crests, swash and bubble rafts',
                    [('Position','Vector'), ('Bank distance','Float'), ('Phase','Float'), ('Seconds','Float')],
                    [('Foam','Float'), ('Aerated water','Float'), ('Bubble relief','Float')])
    p, d, phase, sec = (i[k] for k in ('Position', 'Bank distance', 'Phase', 'Seconds'))
    advected = g.vec('ADD', p, g.vec('SCALE', (.24,-.85,0), sec), 'Foam drift')
    large = g.noise(advected, .043, 2.5, label='Breaks in each crest')
    eddy = g.noise(advected, .35, 2.6, label='Rolled crest turbulence')
    phase = g.f('ADD', phase, g.f('MULTIPLY', sec, 1.02))
    phase = g.f('ADD', phase, g.f('MULTIPLY', g.f('SUBTRACT', eddy, .5), 1.25))
    roller = g.f('SINE', phase)
    lip = g.map(roller, .62, .97, 0, 1, 'Tumbling white lip')
    spill = g.map(g.f('SINE', g.f('ADD',phase,.69)), .03, .94, 0, 1, 'Wake behind lip')
    breakup = g.map(large, .32, .62, .03, 1.0, 'Crests form in sections')
    set_phase = g.f('ADD', g.f('MULTIPLY',d,.155),g.f('MULTIPLY',large,9.8))
    set_phase = g.f('ADD',set_phase,g.f('MULTIPLY',sec,.34))
    gap = g.map(g.f('SINE',set_phase),-.84,.45,.08,1., 'Gaps between breaking sets')
    breakup = g.f('MULTIPLY',breakup,gap)
    # Shoaling extends farther out over particular chalk reefs. Gaps between rollers remain green.
    shelfvar = g.noise(p, .009, 2.0, label='Reef shoals')
    depth = g.f('SUBTRACT', d, g.f('MULTIPLY',g.f('SUBTRACT',shelfvar,.5),65))
    zone = g.map(depth, 4, 32, 1, 0, 'Break point on chalk shelf')
    breakers = g.f('MULTIPLY', zone, breakup)
    wake = g.f('MULTIPLY', breakers, spill)
    aerated = g.f('MULTIPLY', wake, .72)
    crest = g.f('MULTIPLY', breakers, lip)
    # A continuous but narrow and highly uneven band of wash, with lacy trailing edges.
    reach = g.f('ADD', g.f('MULTIPLY', g.f('SUBTRACT',large,.5),17),
                g.f('MULTIPLY', g.f('SUBTRACT',eddy,.5),3.8))
    strand = g.map(g.f('SUBTRACT', d, reach), -1.5, 4.25, 1, 0, 'Backwash against shingle')
    filaments = g.noise(advected, .53, 2.7, label='Streaks of blown froth')
    n = g.node('ShaderNodeTexVoronoi','Cell walls in old foam')
    n.feature = 'DISTANCE_TO_EDGE'
    warp = g.noise(advected, .26, 2.4, label='Stretching and curling cells', color=True)
    warp = g.vec('ADD', advected, g.vec('SCALE',warp,3.8))
    g.put(n.inputs['Vector'], warp)
    n.inputs['Scale'].default_value = .88
    lace = g.map(n.outputs['Distance'], .025, .29, 1, .06, 'Thin polygonal bubble rafts')
    lace = g.f('MULTIPLY',lace,g.map(filaments,.28,.70,.22,1))
    core = g.f('MAXIMUM', crest, g.f('MULTIPLY',strand,.95))
    boiling = g.map(eddy, .28,.70,.39,1)
    core = g.f('MULTIPLY',core,boiling)
    core = g.f('MULTIPLY',core,.75)
    network = g.f('MULTIPLY',g.f('MAXIMUM',wake,strand),lace)
    foam = g.f('ADD',core, g.f('MULTIPLY', network,.84))
    # Water circulating inside the white roller makes fine, irregular bubble cells.
    shear=g.vec('MULTIPLY',advected,(.88,1.64,.7))
    swirled=g.vec('ADD',shear,g.vec('SCALE',g.noise(shear,2.8,2.5,label='Eddy filaments',color=True),.36))
    holes=g.node('ShaderNodeTexVoronoi','Air and clear water in the foam skin')
    holes.feature='DISTANCE_TO_EDGE';holes.inputs['Scale'].default_value=6.4;g.put(holes.inputs['Vector'],swirled)
    microfroth=g.map(holes.outputs['Distance'],.018,.24,1.08,.34,'Fine bubble web')
    speckle=g.noise(swirled,19.5,2.1,label='Bursting bubbles and spray droplets')
    froth=g.f('ADD',g.f('MULTIPLY',microfroth,.72),g.f('MULTIPLY',g.map(speckle,.27,.72,.18,1),.43))
    # Unresolved bubbles merge cleanly at landscape distances.
    detail=g.map(g.node('ShaderNodeCameraData').outputs['View Distance'],9,110,1,0)
    foam=g.f('MULTIPLY',foam,g.mix(detail,(1,1,1,1),froth))
    # Sparse offshore wind rows are short, disconnected, and much dimmer than surf.
    whitecap_field = g.noise(g.vec('MULTIPLY', advected, (.21, 1.22, .12)), .35, 1.8, label='Short windrows')
    whitecap = g.map(whitecap_field,.685,.79,0,.73)
    whitecap = g.f('MULTIPLY', whitecap, g.map(large,.49,.70,0,.8))
    foam = g.f('MAXIMUM', whitecap, foam)
    seaward=g.map(d,-10,-2,0,1,'The upper reach of the swash')
    g.put(o['Foam'], g.f('MULTIPLY',seaward,g.map(foam,.03,1.0,0,1,smooth=False)))
    aerated=g.f('MAXIMUM', aerated, g.f('MULTIPLY',strand,.40))
    g.put(o['Aerated water'],g.f('MULTIPLY',aerated,seaward))
    g.put(o['Bubble relief'],g.f('ADD',g.f('MULTIPLY',filaments,.58),g.f('MULTIPLY',microfroth,.42)))
    g.arrange()
    return g.tree


def ripples_group():
    g, i, o = group('Wind  •  crossing capillary waves',
                    [('Position','Vector'), ('Seconds','Float'), ('Foam','Float'), ('Bubble relief','Float')],
                    [('Normal','Vector'), ('Roughness','Float')])
    p, sec, foam = (i[k] for k in ('Position','Seconds','Foam'))
    windp = g.vec('ADD',p,g.vec('SCALE',(-.18,-.27,0),sec))
    wind = g.noise(g.vec('MULTIPLY',windp,(.47,1.32,.05)), .60, 2.6, .52, 'Overlapping wind waves')
    scale = g.node('ShaderNodeCameraData').outputs['View Distance']
    longchop = g.noise(g.vec('MULTIPLY',windp,(.41,1.13,.04)), .081, 2.2, .53, 'Longer wind seas beyond the breakers')
    broad = g.node('ShaderNodeBump','Slopes of open-water chop')
    g.put(broad.inputs['Strength'],g.map(scale,1800,12500,.86,.13))
    broad.inputs['Distance'].default_value = .73
    g.put(broad.inputs['Height'],longchop)
    visible = g.map(scale, 240, 2550,1,.20, 'Soften unresolved facets')
    b1 = g.node('ShaderNodeBump','Wind-driven wavelets')
    g.put(b1.inputs['Strength'],visible)
    b1.inputs['Distance'].default_value = .235
    g.put(b1.inputs['Height'],wind)
    g.put(b1.inputs['Normal'],broad.outputs['Normal'])
    micro = g.noise(g.vec('MULTIPLY',windp,(1.23,2.95,.15)),3.4,1.2,.46, 'Capillary roughness')
    visible_fine = g.map(scale,12,240,.65,0, 'Only resolve close ripples')
    b2 = g.node('ShaderNodeBump', 'Wind skin and bubble skin')
    g.put(b2.inputs['Strength'],visible_fine)
    b2.inputs['Distance'].default_value = .013
    g.put(b2.inputs['Normal'],b1.outputs['Normal'])
    g.put(b2.inputs['Height'],g.mix(foam,micro,i['Bubble relief']))
    cloud = g.noise(p,.018,2,label='Wind lanes and quiet patches')
    rough = g.map(cloud,.28,.72,.105,.22, 'Changing wind speed')
    g.put(o['Normal'],b2.outputs['Normal'])
    g.put(o['Roughness'],g.f('ADD',rough,g.f('MULTIPLY',foam,.46)))
    g.arrange()
    return g.tree


def water_material():
    mat = bpy.data.materials.new('English Channel  |  chalk suspension, water and surf')
    mat.diffuse_color=(.036,.196,.199,1)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    g = Graph(tree)
    p = g.node('ShaderNodeNewGeometry').outputs['Position']
    d = g.node('ShaderNodeAttribute','Distance seaward in metres')
    d.attribute_name=DIST
    phase = g.node('ShaderNodeAttribute','Refraction over local platform')
    phase.attribute_name=PHASE
    time=g.node('ShaderNodeValue','Animation time in seconds')
    time.outputs[0].driver_add('default_value').driver.expression = 'frame / 24.0'
    col, foam, wind = [g.node('ShaderNodeGroup') for _ in range(3)]
    col.node_tree, foam.node_tree, wind.node_tree = pigment_group(), foam_group(), ripples_group()
    for n in [col, foam, wind]:
        g.put(n.inputs['Position'],p)
    for n in [col, foam]:
        g.put(n.inputs['Bank distance'],d.outputs['Fac'])
    for n in [foam,wind]:
        g.put(n.inputs['Seconds'],time.outputs[0])
    g.put(foam.inputs['Phase'],phase.outputs['Fac'])
    g.put(wind.inputs['Foam'],foam.outputs['Foam'])
    g.put(wind.inputs['Bubble relief'],foam.outputs['Bubble relief'])
    base = g.mix(foam.outputs['Aerated water'],col.outputs[0],(.20,.45,.42,1),'Water below a spilling wave')
    color = g.mix(foam.outputs['Foam'],base,(.83,.91,.88,1),'Diffuse scattered through foam')
    bs=g.node('ShaderNodeBsdfPrincipled','Water surface and light returned from below')
    bs.inputs['IOR'].default_value=1.333
    bs.inputs['Specular IOR Level'].default_value=.29
    shallows=g.map(d.outputs['Fac'],-1.8,26,.52,0,'See the submerged flint platform')
    clear=g.f('SUBTRACT',1,foam.outputs['Foam'])
    g.put(bs.inputs['Transmission Weight'],g.f('MULTIPLY',shallows,clear))
    g.put(bs.inputs['Base Color'],color)
    g.put(bs.inputs['Roughness'],wind.outputs['Roughness'])
    bubble_bump=g.node('ShaderNodeBump','Foamy aerated skin')
    bubble_bump.inputs['Distance'].default_value=.033
    g.put(bubble_bump.inputs['Strength'],g.f('MULTIPLY',foam.outputs['Foam'],.52))
    g.put(bubble_bump.inputs['Height'],foam.outputs['Bubble relief'])
    g.put(bubble_bump.inputs['Normal'],wind.outputs['Normal'])
    g.put(bs.inputs['Normal'],bubble_bump.outputs[0])
    out=g.node('ShaderNodeOutputMaterial')
    g.put(out.inputs['Surface'],bs.outputs[0])
    g.arrange()
    return mat


def animate_surface(obj):
    tree=bpy.data.node_groups.new('Tidal motion  •  refracted swell and cross sea', 'GeometryNodeTree')
    for direction in ['INPUT','OUTPUT']:
        tree.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    g=Graph(tree)
    inp=g.node('NodeGroupInput')
    out=g.node('NodeGroupOutput')
    time=g.node('GeometryNodeInputSceneTime').outputs['Seconds']
    def read(name):
        a=g.node('GeometryNodeInputNamedAttribute',name)
        a.data_type='FLOAT'
        a.inputs['Name'].default_value=name
        return a.outputs['Attribute']
    def swell(p, velocity):
        return g.f('SINE',g.f('ADD',p,g.f('MULTIPLY',time,velocity)))
    refracted = g.f('ADD', read(PHASE),g.f('MULTIPLY',time,1.02))
    s1=g.f('SINE',refracted)
    s2=swell(read(CROSS),1.43)
    steep=g.f('MULTIPLY',g.f('MULTIPLY',s1,s1),.11)
    z=g.f('ADD',g.f('ADD',g.f('MULTIPLY',s1,.29),steep),g.f('MULTIPLY',s2,.125))
    xyz=g.node('ShaderNodeCombineXYZ')
    damp=read(RESOLVE)
    g.put(xyz.inputs['Z'],g.f('MULTIPLY',z,damp))
    surge=g.f('MULTIPLY',g.f('COSINE',refracted),-.91,'Gerstner orbit steepens the leading face')
    g.put(xyz.inputs['Y'],g.f('MULTIPLY',surge,damp))
    displace=g.node('GeometryNodeSetPosition','Displace the surface in metres')
    g.put(displace.inputs['Geometry'],inp.outputs['Geometry'])
    g.put(displace.inputs['Offset'],xyz.outputs[0])
    g.put(out.inputs['Geometry'],displace.outputs['Geometry'])
    g.arrange()
    mod=obj.modifiers.new('Swell  |  play timeline at 24 fps','NODES')
    mod.node_group=tree


def mesh_water(shore_y):
    # Topology follows the foreshore so close surfaces receive more sampling than the horizon.
    xs=np.unique(np.concatenate(([-90000.,-32000.,-16000.,-8000.,-4500.],np.arange(-2700,-1060,12),
                   np.arange(-1060,4630,1.95),np.arange(4630,8320,15),[10100.,13000.,18000.,31000.,90000.])))
    rows=np.unique(np.concatenate(([-10000.,-3000.,-1100.,-450.,-240.,-150.,-96.,-60.,-36.,-22.],
                    np.arange(-15,58,1.15),np.arange(58,220,1.9),np.arange(220,400,3.4),np.arange(400,725,10.),
                    [750.,800.,900.,1050.,1300.,1700.,2200.,2900.,4000.,5700.,8000.,11500.,16000.,23000.,33000.,49000.,72000.,95000.])))
    shore=np.array([shore_y(float(v)) for v in xs])
    # Smooth the coarse offshore refraction profile, allowing the innermost rows to still hug local shingle.
    avg=[np.interp(xs+delta,xs,shore) for delta in (-16.,-8.,0.,8.,16.)]
    smooth_shore=np.mean(avg,axis=0)
    stretch=np.maximum(1.,np.sqrt(1+np.clip(np.gradient(smooth_shore,xs),-1.7,1.7)**2))
    x,dist=np.meshgrid(xs,rows)
    lock=(1.-np.clip((dist-8)/85,0,1))
    offshore_shore=shore[None,:]*lock+smooth_shore[None,:]*(1.-lock)
    # Limit shore scaling to the first few metres so grid columns smoothly align towards the open sea.
    y=offshore_shore-dist-(stretch[None,:]-1)*np.clip(dist,-6,36)
    d=dist.copy()
    # Curvature is imperceptible near land, but distant sea meets the sky at a natural horizon.
    r=np.sqrt((x-1600)**2+y*y)
    z=-(np.maximum(r-3500.,0.)**2)/(2*6371000.)
    phase=(d*.355+x*.014+1.65*np.sin(.029*x+.019*d)+2.35*np.sin(.008*x-.014*d)
           +.51*np.sin(.087*x+.063*d))
    cross=(-y*.45+x*.125+1.18*np.sin(.015*x-.021*y)+.69*np.sin(.045*x+.062*y))
    damp=(1-np.clip((d-56)/380,0,1))*(1-np.clip((abs(x-1610)-2600)/1300,0,1))
    damp*=np.clip((d+18.)/16.,0,1)*(.86+.14*np.sin(.016*x+.009*d))
    resolved=np.clip((d-82.)/112.,0,1)
    damp*=1-resolved*resolved*(3-2*resolved)
    damp*=1-.58*np.clip((d-12)/70,0,1)
    ny,nx=x.shape
    vertices=np.stack([x,y,z],axis=-1).astype(np.float32).reshape(-1,3)
    a=np.arange((ny-1)*nx,dtype=np.int32).reshape(-1,nx)[:,:-1]
    corners=np.stack([a,a+nx,a+nx+1,a+1],axis=-1).ravel()
    m=bpy.data.meshes.new('Channel surface  •  variable density across the shore')
    m.vertices.add(len(vertices));m.vertices.foreach_set('co',vertices.ravel())
    nface=(ny-1)*(nx-1)
    m.loops.add(4*nface);m.loops.foreach_set('vertex_index',corners)
    m.polygons.add(nface);m.polygons.foreach_set('loop_start',np.arange(nface,dtype=np.int32)*4)
    m.polygons.foreach_set('use_smooth',np.ones(nface,dtype=np.bool_))
    m.update(calc_edges=True)
    for name,vals in ((DIST,d),(PHASE,phase),(CROSS,cross),(RESOLVE,damp)):
        attr=m.attributes.new(name,'FLOAT','POINT')
        attr.data.foreach_set('value',np.asarray(vals,dtype=np.float32).ravel())
    return m


def build():
    from terrain import shore_y
    collection=bpy.data.collections.new('Channel  |  sea and surf')
    bpy.context.scene.collection.children.link(collection)
    obj=bpy.data.objects.new('English Channel  •  tidal shelf to open sea',mesh_water(shore_y))
    collection.objects.link(obj)
    obj.data.materials.append(water_material())
    animate_surface(obj)
    obj['Sea level (m)']=0.0
    obj['Motion']='Native animated swell and crossing wind waves. Foam and underwater chalk follow the bank-distance attribute.'
    import surf_detail
    surf_detail.build(collection,obj)
    return obj
