"""Seven Sisters, local-metre coastal terrain. Builds editable Blender meshes from the survey atlas.

Local x runs ESE, y runs NNE. At x=y=0, OSGB easting 552120, northing 97600.
The compressed atlas contains the source height transects. The .blend needs no atlas to open.
"""
from pathlib import Path
import math
import numpy as np
import pasture_surface

ROOT = Path(__file__).resolve().parent
ATLAS = np.load(ROOT / "assets/survey/cuckmere_birling_lidar.npz")
X = ATLAS["x"]
EDGE, TOE, SHORE = [ATLAS[k] for k in ("edge", "toe", "shore")]
CREST, BASE, FACE = [ATLAS[k] for k in ("crest", "toez", "face")]
LAND_X, D, LAND = [ATLAS[k] for k in ("landx", "inland", "land")]
ATLAS.close()

def edge_y(x):
    return np.interp(x,X,EDGE)
def toe_y(x):
    return np.interp(x,X,TOE)
def shore_y(x):
    return np.interp(x,X,SHORE)
def path_d(x):
    """Distance inland of the principal South Downs chalk path."""
    return 6.5+11.*_noise1(x/137,513)+4.9*_noise1(x/45,640)+1.6*_noise1(x/17,955)
def path_halfwidth(x):
    return .48+.39*_noise1(x/19,121)+.21*_noise1(x/5.7,847)

def top_z(x, distance_inland):
    xx, dd=np.broadcast_arrays(x,distance_inland)
    ground_y=edge_y(xx)+dd
    dd=dd-(np.interp(xx,X,RAW_EDGE)-edge_y(xx))
    i=np.clip((xx-LAND_X[0])/4,0,len(LAND_X)-1.00001)
    j=np.clip(np.searchsorted(D,dd,side="right")-1,0,len(D)-2)
    r=np.clip((dd-D[j])/(D[j+1]-D[j]),0,1)
    a=i.astype('i4'); f=i-a
    z=(1-r)*((1-f)*LAND[a,j]+f*LAND[a+1,j])+r*((1-f)*LAND[a,j+1]+f*LAND[a+1,j+1])
    # Exact lip common to chalk and turf prevents pinholes along the silhouette.
    correction=(np.interp(xx,X,RAW_CREST)-((1-f)*LAND[a,0]+f*LAND[a+1,0]))*np.exp(-np.maximum(dd,0)/3)
    coarse=z+correction+np.minimum(dd,0)*np.interp(xx,X,LIP_SLOPE)
    return pasture_surface.height(xx,ground_y,distance_inland,coarse)

def _hash(n):
    out=np.sin(n*127.1+46.79)*43758.5453123
    return out-np.floor(out)

def _noise1(t, seed=0, angular=False):
    n=np.floor(t)
    f=t-n
    if not angular: f=f*f*(3-2*f)
    return (1-f)*_hash(n+seed*113)+f*_hash(n+1+seed*113)

def _noise2(x,y,seed):
    # Linear interpolation in skewed cells gives nonrepeating angular faces without a step discontinuity.
    x=x+.23*y; y=y-.16*x
    i=np.floor(x); j=np.floor(y); u=x-i; v=y-j
    k=i+j*1037+seed*171
    return (1-u)*(1-v)*_hash(k)+u*(1-v)*_hash(k+1)+(1-u)*v*_hash(k+1037)+u*v*_hash(k+1038)

# Reconstruct the intersection of the steep upper chalk with the pasture. The last
# raster returns are horizontal turf; retaining them as wall would form a pale apron.
RAW_EDGE=EDGE.copy()
RAW_CREST=CREST.copy()
CLIFF_MASK=np.clip((CREST-BASE-4.)/9.,0,1)
edge_intercept=np.minimum(EDGE,FACE[:,46]+np.clip((FACE[:,46]-FACE[:,43])*.67,0.,1.25))
weathered_edge=(1.65*(_noise1(X/11.6,83,True)-.5)+2.85*(_noise1(X/30.3,98,True)-.5)
                +.31*(_noise1(X/2.2,479,True)-.5))
EDGE=RAW_EDGE*(1-CLIFF_MASK)+(edge_intercept-weathered_edge)*CLIFF_MASK
lip_gradient=np.clip((LAND[:,4]-LAND[:,1])/(D[4]-D[1]),-.25,.32)
LIP_SLOPE=np.interp(X,LAND_X,lip_gradient)
CREST=RAW_CREST-(RAW_EDGE-EDGE)*LIP_SLOPE
# The natural break at the upper face remains a near-vertical tangent all the way to the rim.
for _j in range(45,49):
    frac=(_j-44)/4
    target=FACE[:,44]*(1-frac)+EDGE*frac
    FACE[:,_j]=(1-CLIFF_MASK)*FACE[:,_j]+CLIFF_MASK*target

# At the foot the elevation profile often crosses the shingle berm several metres
# ahead of the steep face. Extrapolate the lower cliff tangent, then grade the beach to it.
toe_slope=np.clip((FACE[:,10]-FACE[:,5])/5.,-.15,.80)
berm=np.maximum(0,FACE[:,5]-5*toe_slope-TOE)*CLIFF_MASK
berm=np.minimum(berm,18.)*(.78+.19*_noise1(X/78,653))
TOE=TOE+berm
BASE=BASE+np.minimum(1.55,.135*berm)
for _j in range(0,6):
    fraction=_j/6.
    FACE[:,_j]=(1-CLIFF_MASK)*FACE[:,_j]+CLIFF_MASK*(TOE*(1-fraction)+fraction*FACE[:,6])

def _exposure_age(x,z):
    # A release plane can be bright for its entire height. Where the neighbouring
    # block survived previous falls, older surfaces collect minerals and carbonaceous stains.
    xx=x+.16*z+11.8*(_noise2(x/65,z/53,301)-.5)
    position=xx/33.; k=np.floor(position);f=position-k
    now=_hash(k+1690);previous=_hash(k-1+1690)
    band=np.clip(f/.085,0,1)
    band=band*band*(3-2*band)
    age=previous*(1-band)+now*band
    return np.clip(.86*age+.26*_noise2(x/33,z/24,59)-.07,.025,.99)

def _grid_ids(nx,ny):
    q=(np.arange(nx-1,dtype='i4')[:,None]*ny + np.arange(ny-1,dtype='i4')).ravel()
    return np.column_stack((q,q+ny,q+ny+1,q+1))

def _mesh(label, xyz, faces, mat, collection, smooth=True):
    import bpy
    me=bpy.data.meshes.new(label)
    xyz=np.ascontiguousarray(xyz,dtype='f4').reshape(-1,3)
    faces=np.ascontiguousarray(faces,dtype='i4')
    n=len(faces); k=faces.shape[1]
    me.vertices.add(len(xyz)); me.vertices.foreach_set("co",xyz.ravel())
    me.loops.add(n*k); me.loops.foreach_set("vertex_index",faces.ravel())
    me.polygons.add(n); me.polygons.foreach_set("loop_start",np.arange(0,n*k,k,dtype='i4'))
    if smooth:me.polygons.foreach_set("use_smooth",np.ones(n,dtype='?'))
    me.update(calc_edges=True)
    ob=bpy.data.objects.new(label,me);collection.objects.link(ob);me.materials.append(mat)
    return ob

def _attribute(obj,name,arr):
    a=obj.data.attributes.new(name,'FLOAT','POINT')
    a.data.foreach_set('value',np.ascontiguousarray(arr,dtype='f4').ravel())
def _stack(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1)

class Surface:
    """Small material construction vocabulary using named, physically scaled signals."""
    def __init__(self,name,base,rough=.85):
        import bpy
        self.mat=bpy.data.materials.new(name)
        self.mat.diffuse_color=(*base,1)
        self.mat.use_nodes=True;self.nt=self.mat.node_tree
        self.bs=next(n for n in self.nt.nodes if n.type=="BSDF_PRINCIPLED");self.bs.name="Principled BSDF"
        self.bs.inputs['Base Color'].default_value=(*base,1)
        self.bs.inputs['Roughness'].default_value=rough
        self.P=self.new('ShaderNodeNewGeometry','Local metres').outputs['Position']
    def new(self,kind,label):
        n=self.nt.nodes.new(kind);n.label=label
        return n
    def feed(self,value,slot):
        if hasattr(value,'is_output'):self.nt.links.new(value,slot)
        else:slot.default_value=value
    def vector(self,co,scale,name):
        n=self.new('ShaderNodeVectorMath',name);n.operation='MULTIPLY'
        self.feed(co,n.inputs[0]);self.feed(scale,n.inputs[1]);return n.outputs[0]
    def noise(self,v,scale,detail,label,rough=.55,dist=0.0):
        n=self.new('ShaderNodeTexNoise',label); self.feed(v,n.inputs["Vector"])
        n.inputs["Scale"].default_value=scale;n.inputs["Detail"].default_value=detail
        n.inputs["Roughness"].default_value=rough;n.inputs["Distortion"].default_value=dist
        return n.outputs["Fac"]
    def attr(self,name):
        a=self.new('ShaderNodeAttribute',name);a.attribute_name=name;return a.outputs['Fac']
    def op(self,op,a,b,label='',clamp=False):
        n=self.new('ShaderNodeMath',label or op.replace('_',' ').title());n.operation=op;n.use_clamp=clamp
        self.feed(a,n.inputs[0]);self.feed(b,n.inputs[1]);return n.outputs[0]
    def mix(self,fac,a,b,label):
        n=self.new('ShaderNodeMixRGB',label);self.feed(fac,n.inputs[0]);self.feed(a,n.inputs[1]);self.feed(b,n.inputs[2]);return n.outputs[0]
    def ramp(self,v,stops,label):
        n=self.new('ShaderNodeValToRGB',label);self.feed(v,n.inputs[0]);r=n.color_ramp
        for i,(pos,col) in enumerate(stops):
            el=r.elements[i] if i<2 else r.elements.new(pos)
            el.position=pos
            el.color=(*((col,)*3 if isinstance(col,(int,float)) else col),1)
        return n.outputs[0]
    def bump(self,height,strength,distance,label,prev=None):
        n=self.new('ShaderNodeBump',label);self.feed(height,n.inputs['Height'])
        n.inputs['Strength'].default_value=strength;n.inputs['Distance'].default_value=distance
        if prev is not None:self.feed(prev,n.inputs['Normal'])
        return n.outputs['Normal']
    def finish(self,color,normal=None):
        self.feed(color,self.bs.inputs['Base Color'])
        if normal is not None:self.feed(normal,self.bs.inputs['Normal'])
        # Read upstream to align node columns and keep important groups visible in the shader editor.
        last=next(n for n in self.nt.nodes if n.type=='OUTPUT_MATERIAL')
        depths={}
        def visit(n,d):
            if depths.get(n.name,-1)>=d:return
            depths[n.name]=d
            for i in n.inputs:
                for l in i.links:visit(l.from_node,d+1)
        visit(last,0)
        row={}
        for n in self.nt.nodes:
            col=depths.get(n.name,0);i=row.get(col,0);row[col]=i+1
            n.location=(-col*245,-i*305);n.width=200 if n.type=='VALTORGB' else 170
        return self.mat

def _scan(a,image_name,coord,scale,caption):
    import bpy
    n=a.new('ShaderNodeTexImage',caption)
    n.image=bpy.data.images.load(str(ROOT/'assets/mineral'/image_name),check_existing=True)
    n.image.colorspace_settings.name='Non-Color'
    # Box projection provides a coherent surface on basal ledges and turned headlands, as well as on the high face.
    n.projection='BOX';n.projection_blend=.16
    a.feed(a.vector(coord,scale,caption+' scale'),n.inputs['Vector'])
    sep=a.new('ShaderNodeSeparateColor',caption+' channels');a.feed(n.outputs['Color'],sep.inputs[0])
    return sep.outputs[0],sep.outputs[1],sep.outputs[2]

def _chalk():
    a=Surface("Seaford Formation | flint seams, joint stains and loess",(.64,.63,.57),.86)
    v=a.P
    # Low-frequency, coherent distortions vary the sampled patch without twisting the bedrock fabric.
    warper=a.new('ShaderNodeTexNoise','Undulations in the exposure')
    a.feed(v,warper.inputs['Vector']);warper.inputs['Scale'].default_value=.039;warper.inputs['Detail'].default_value=2
    warp=a.vector(warper.outputs['Color'],(5.3,4.1,2.5),'Warp across ancient joints')
    add=a.new('ShaderNodeVectorMath','Local coordinates of the exposure');add.operation='ADD'
    a.feed(v,add.inputs[0]);a.feed(warp,add.inputs[1]);uv=add.outputs[0]
    sc,sh,so=_scan(a,'fractured-limestone.jpg',uv,(.14,.14,.20),'Fine white stone, broken grain')
    wc,wh,wo=_scan(a,'weathered-limestone.jpg',uv,(.043,.051,.083),'Rough marine weathering')
    mc,mh,mo=_scan(a,'joint-network.jpg',uv,(.023,.027,.035),'Large joint planes')
    field,field_grain,oxide=_scan(a,'sussex-exposure.jpg',uv,(.039,.047,.023),'Sussex chalk | measured weathering')
    debris,debris_grain,debris_oxide=_scan(a,'chalkfall-debris.jpg',uv,(.027,.030,.044),'Chalkfall | broken weathered sheets')
    flints,nodule_h,halos=_scan(a,'flint-nodules.png',uv,(.057,.065,.072),'Discrete flint beds and isolated nodules')
    pat=a.noise(a.vector(v,(.074,.084,.031),"Erosion by wind and rain"),1,3.4,"Fine weathering",.60,.38)
    age=a.attr('exposure_age')
    age=a.ramp(age,[(.04,.015),(.25,.045),(.46,.27),(.64,.76),(.81,.985),(.98,1.)],'Relative exposure ages of neighbouring release planes')
    # The measured local photograph contributes weathering signals. Opposing sunlight in
    # the source has been removed; surface normals and the scene sun supply the illumination.
    fresh=a.ramp(field,[(.12,(.48,.48,.429)),(.35,(.655,.668,.611)),(.56,(.776,.784,.731)),(.77,(.865,.875,.822)),(.92,(.90,.905,.851))],'Fresh fractures')
    old=a.ramp(field,[(.08,(.083,.093,.078)),(.35,(.169,.181,.149)),(.55,(.24,.253,.207)),
        (.72,(.355,.368,.307)),(.84,(.510,.517,.448)),(.96,(.746,.743,.662))],'Leached and discoloured field chalk')
    crumb=a.ramp(debris,[(.08,(.104,.100,.080)),(.28,(.198,.189,.148)),(.54,(.334,.327,.253)),
        (.73,(.486,.472,.379)),(.93,(.75,.733,.643))],'Fractured weathered sheets')
    old=a.mix(a.ramp(pat,[(.29,.055),(.51,.24),(.74,.47)],'Spalled panels'),old,crumb,'Chalk aggregate in old exposures')
    runnels=a.ramp(oxide,[(.20,.0),(.38,.12),(.53,.48),(.73,.86),(.90,.95)],'Mineral washed into rainwater grooves')
    ochre=a.ramp(field,[(.09,(.083,.068,.037)),(.39,(.171,.139,.085)),(.64,(.271,.227,.146)),
        (.84,(.44,.387,.263)),(.97,(.619,.568,.412))],'Manganese and iron rain tracks')
    old=a.mix(runnels,old,ochre,'Ochre and olive down selected runnels')
    # Fast, independent lateral changes in block age interrupt any repeat of the source field.
    body=a.mix(age,fresh,old,'Adjacent slips of different exposure ages')
    micro=a.ramp(sc,[(.10,(.287,.298,.267)),(.36,(.512,.524,.470)),(.59,(.691,.702,.641)),(.81,(.843,.85,.785))],'Particulate chalk')
    body=a.mix(.12,body,micro,'Fine chalk grains')
    incised=a.op('MULTIPLY',mo,a.op('ADD',.06,a.op('MULTIPLY',age,.23)))
    body=a.mix(incised,body,(.182,.184,.156,1),'Staining deep in older joints')
    weather_sheet=a.noise(a.vector(v,(.021,.035,.033),'Scale of marine stains'),1,2.4,'Wet headlands and sheltered surfaces',.62,.24)
    concentration=a.ramp(weather_sheet,[(.27,.04),(.39,.15),(.50,.43),(.64,.88),(.77,.96)],'Discontinuous nodule exposure')
    dark=a.op('MULTIPLY',flints,concentration)
    body=a.mix(dark,body,(.094,.099,.092,1),'Weathered nodule clusters')
    body=a.mix(a.op('MULTIPLY',halos,.32),body,(.31,.286,.228,1),'Thin ochre rinds around selected flints')
    cap=a.attr("cap_depth")
    thick=a.op('ADD',a.op('MULTIPLY',a.ramp(pat,[(.26,.04),(.49,.24),(.70,.74)],'Patchy loess cover'),2.85),.23)
    depth=a.op('DIVIDE',cap,thick)
    fade=a.ramp(depth,[(0.,1.),(.10,.88),(.43,.64),(.76,.18),(1.,0.)],"Tapered winter loess")
    loess=a.ramp(wc,[(.20,(.149,.101,.051)),(.44,(.31,.237,.127)),(.77,(.51,.414,.254))],"Brown flints and loess")
    body=a.mix(fade,body,loess,"Soil beneath turf cap")
    # On the lowest rock, locally stained flint and ochre mark repeated wetting.
    coords=a.new('ShaderNodeSeparateXYZ','Wave mark height');a.feed(v,coords.inputs[0])
    height=coords.outputs['Z']
    stain_height=a.op('ADD',a.op('MULTIPLY',a.ramp(weather_sheet,[(.29,0.),(.46,.18),(.60,.74),(.73,1.)],'Local iron-rich chalk'),11.),.8)
    stain_edge=a.op('DIVIDE',height,stain_height)
    stain=a.ramp(stain_edge,[(.0,.79),(.21,.67),(.55,.37),(.88,.08),(1.,0.)],'Basal oxide plume')
    mineral=a.ramp(wc,[(.18,(.122,.102,.051)),(.40,(.26,.207,.110)),(.58,(.409,.339,.184)),(.77,(.49,.433,.256))],'Coastal ochre and weathered flints')
    body=a.mix(stain,body,mineral,'Local marine and iron staining')
    moss_h=a.op('ADD',a.op('MULTIPLY',a.ramp(pat,[(.30,.05),(.45,.45),(.61,1.)],'Splash and weed pockets'),2.3),.12)
    moss=a.ramp(a.op('DIVIDE',height,moss_h),[(.0,.84),(.37,.74),(.65,.54),(.88,.14),(1.,0.)],'Irregular splash line')
    weed=a.ramp(sc,[(.16,(.053,.062,.025)),(.48,(.101,.123,.048)),(.81,(.224,.22,.105))],'Olive algal film and barnacles')
    body=a.mix(moss,body,weed,'Tidal splash and algal film')
    # Broad scarp fracture bump plus fine, measured grain read at multiple camera distances.
    normal=a.bump(debris_grain,.48,.106,'Weathered flake relief')
    normal=a.bump(mh,.35,.42,'Open weathered joints',normal)
    a.feed(a.op('ADD',.035,a.op('MULTIPLY',age,.37)),normal.node.inputs['Strength'])
    normal=a.bump(sh,.37,.108,'Friable chalk',normal)
    relief=a.op('ADD',field_grain,a.op('MULTIPLY',nodule_h,.74),'Pitted exposures and protruding flints')
    normal=a.bump(relief,.57,.075,'Pockmarks and flint inclusions',normal)
    return a.finish(body,normal)

def _meadow():
    a=Surface("Chalk downland | grazed turf and sheep paths",(.17,.245,.056),.92)
    v=a.P; pasture=a.noise(a.vector(v,(.014,.021,.012),"Swathes of grazing"),1,4,"Grazed chalk grassland",.57)
    coarse=a.ramp(pasture,[(.20,(.093,.145,.034)),(.38,(.15,.207,.044)),(.50,(.207,.27,.060)),(.65,(.277,.314,.089)),(.84,(.37,.372,.125))],"Fescue, brome and straw")
    grain=a.noise(a.vector(v,(.95,2.1,1.),"Windswept sward"),1.25,3,"Fescue tussocks",.55,.28)
    herbs=a.ramp(grain,[(.2,(.087,.134,.026)),(.50,(.178,.23,.040)),(.70,(.375,.39,.132)),(.85,(.465,.425,.196))],"Grass spears and dry herbs")
    color=a.mix(.34,coarse,herbs,"Patchy summer sward")
    dist=a.attr("path_margin")
    soil=a.noise(v,1.7,4.,"Trod stones and dust")
    margin=a.op('ADD',dist,a.op('MULTIPLY',a.op('SUBTRACT',soil,.5),1.45))
    margin=a.op('ADD',margin,.6)
    mask=a.ramp(margin,[(0.,.86),(.28,.71),(.53,.43),(.82,.13),(1.,0.)],"Broken margin of chalk footpath")
    track=a.ramp(soil,[(.2,(.20,.176,.113)),(.45,(.36,.32,.20)),(.66,(.413,.378,.258)),(.81,(.53,.505,.373))],"Dust, crushed chalk and roots")
    fades=a.noise(a.vector(v,(.071,.019,.020),"Trampled and recovering stretches"),1,2.4,"Uneven grazing and erosion")
    mask=a.op('MULTIPLY',mask,a.ramp(fades,[(.27,.35),(.44,.75),(.68,1.)],"Patchy walking line"))
    color=a.mix(mask,color,track,"South Downs Way footpath")
    normal=a.bump(grain,.23,.08,"Fine sward roughness")
    return a.finish(color,normal)

def _beach():
    a=Surface("Storm beach | wet flint and chalk shingle",(.245,.213,.169),.73);v=a.P
    strata=a.noise(a.vector(v,(.061,.102,.13),"Patchy storm drift"),1,3,"Sorted shingle banks")
    lum,h,occ=_scan(a,'foreshore-cobbles.jpg',v,(.83,.86,.9),'Scanned centimetre cobbles')
    grains=a.ramp(lum,[(.08,(.049,.046,.038)),(.24,(.098,.084,.068)),(.39,(.178,.151,.119)),(.53,(.27,.239,.192)),(.71,(.45,.411,.334)),(.91,(.65,.625,.55))],"Flint nodules, shell and worn chalk")
    bands=a.ramp(strata,[(.20,(.084,.072,.055)),(.39,(.15,.130,.101)),(.55,(.28,.25,.19)),(.75,(.43,.397,.33))],"Winnowed storm bands")
    color=a.mix(.72,bands,grains,"Gravel and lithological variation")
    wet=a.attr("shore_height")
    wetmask=a.ramp(a.op('MULTIPLY',wet,.83),[(0.,.60),(.46,.36),(1.,0.)],"Wet tide-mark")
    color=a.mix(wetmask,color,(.049,.052,.032,1),"Wet wrack and mineral darkening")
    # Exposed abrasion platform has outcropping flint and thin green algae, grading inland to shingle.
    dist=a.attr("waterline_distance")
    rocky=a.ramp(a.op('ADD',a.op('MULTIPLY',dist,.19),.57),[(0.,.97),(.43,.80),(.74,.37),(1.,0.)],"Tidal wave-cut platform")
    rock=a.noise(a.vector(v,(.343,.479,.43),"Wave-cut chalk knobs"),1,4,"Shattered platform and pools",.61)
    ledge=a.ramp(rock,[(.21,(.041,.054,.022)),(.38,(.087,.106,.039)),(.55,(.167,.177,.078)),(.69,(.286,.272,.161)),(.84,(.48,.45,.318))],"Olive wrack beds, pool margins and worn chalk")
    mottled=a.mix(.24,ledge,grains,'Chalk nodules in marine algae')
    estuary=a.attr('shingle_spit')
    rocky=a.op('MULTIPLY',rocky,a.op('SUBTRACT',1.,estuary))
    color=a.mix(rocky,color,mottled,'Intertidal chalk platform')
    normal=a.bump(h,.75,.066,"Scanned pebble relief")
    normal=a.bump(rock,.37,.075,"Worn bedrock amongst cobbles",normal)
    return a.finish(color,normal)

def _relief_at(image,u,v,mirror=True):
    if mirror:
        u=1-np.abs(np.mod(u,2)-1);v=1-np.abs(np.mod(v,2)-1)
    else:
        u=np.mod(u,1);v=np.mod(v,1)
    ny,nx=image.shape
    ix=u*(nx-1);iy=v*(ny-1)
    jj=np.minimum(ny-2,iy.astype('i4'));ii=np.minimum(nx-2,ix.astype('i4'))
    fu=ix-ii;fv=iy-jj
    return (1-fv)*((1-fu)*image[jj,ii]+fu*image[jj,ii+1])+fv*((1-fu)*image[jj+1,ii]+fu*image[jj+1,ii+1])

with np.load(ROOT/'assets/mineral/scarp_relief.npz') as _shapes:
    CHIPS,BENCHES,GRAIN=[_shapes[k].astype('f4') for k in ('chip','bench','grain')]

with np.load(ROOT/'assets/mineral/weathered_chalk_relief.npz') as _shapes:
    RUNNELS,SPALLED=[_shapes[k].astype('f4') for k in ('runnel','scarp')]

def _failure_scars(xs,x,z):
    # Three to six irregular joint planes bound a sheared slab. Differing depth, tilt,
    # spatial coverage and edge softness distinguish complete releases from shallow spalls.
    delta=np.zeros_like(z)
    for k in range(math.floor((xs[0]-55)/23),math.ceil((xs[-1]+55)/23)+1):
        for l in range(-1,math.ceil(np.max(z)/21)+1):
            seed=k+3571*l
            if _hash(seed+91)<.41:continue
            cx=23*(k+.85*_hash(seed+485))
            cz=21*(l+.92*_hash(seed+380))
            wx=5.5+14*_hash(seed+125);wz=3.4+10*_hash(seed+341)
            u=(x-cx+(z-cz)*(.6*_hash(seed+298)-.30))/wx
            v=(z-cz+(.62*_hash(seed+64)-.31)*(x-cx))/wz
            # Clipped internal planes cut out individual uneven polygonal panels.
            extent=np.maximum.reduce(np.broadcast_arrays(abs(u),abs(v),abs(.60*u+.83*v)*(.65+.4*_hash(seed+572)),
                                               abs(.45*u-.80*v)*(.63+.54*_hash(seed+72))))
            blend=np.clip((1-extent)*(3.2+3.8*_hash(seed+194)),0,1)
            plane=(.28+.62*np.clip(.55+.42*u-.20*v,0,1))
            delta+=blend*plane*(.75+3.6*_hash(seed+97))*(1.0 if _hash(seed+675)>.73 else -1.)
    return delta

MARINE_HOLLOWS=[(272,6,4.8,5.1),(623,8.8,5.4,6.5),(953,12.2,6.6,8.5),
    (1082,9,5.2,6),(1328,10,6.7,7.8),(1387,7.5,5.8,5.7),(1943,8.6,5.8,6.8),
    (2009,6,5.0,6),(2482,9.3,5.8,5),(3108,15,4.5,5.1)]

def _face_position(xs, levels):
    """Cross-sections of the lidar wall with relief from joint release and wave quarrying."""
    x=xs[:,None]; t=levels[None,:]
    i=np.clip((xs-X[0]).astype("i4"),0,len(X)-2); fx=(xs-X[0]-i)[:,None]
    j=np.clip((levels*48).astype('i4'),0,47); fj=levels*48-j
    prof=(1-fx)*FACE[i]+fx*FACE[i+1]
    y=prof[:,j]*(1-fj)+prof[:,j+1]*fj
    top=np.interp(xs,X,CREST)[:,None]
    base=np.interp(xs,X,BASE)[:,None]
    z=base+(top-base)*t
    # Relief vanishes at both welded profiles. Fault throw tilts individual sections.
    env=np.minimum(1,t*13)*np.minimum(1,(1-t)*19)*np.clip((top-base-2)/17,0,1)
    tilt=(.34*_noise1(x/148,21)-.17)
    hx=x+tilt*z+4.8*(_noise2(x/41,z/37,72)-.5)
    vz=z+.13*x+2.3*(_noise2(x/31,z/15,34)-.5)
    # Continuous two-dimensional fracture fields preserve oblique joint edges at arbitrary mesh spacing.
    # Rectilinear vertical tower faces alternate with broad sheets shed in mass failures.
    a=_noise2(hx/19,vz/43,34)
    b=_noise2((hx+.18*z)/6.3,(vz-.30*x)/16,8)
    small=_noise2((hx-.2*z)/2.5,(vz+.06*x)/5.4,48)
    plate=1-abs(a-.47)*2.35
    facets=5.7*(plate-.52)+2.75*(b-.5)+.88*(small-.5)
    # Dips and crags cut across the strata; some weathered faces remain almost flat.
    exposure=.36+.99*_noise2(x/61,z/39,54)
    point=np.clip(1.28-2.8*t,0,1)*(3.9*_noise1(hx/29,63,True)**3)
    age=_exposure_age(x,z)
    detail=exposure*facets*(.66+.49*age)+point
    # Physical depth detail measured from real maritime cliff meshes. Broad sheet failures,
    # weathered limestone ledges and much smaller fragments contribute at independent scales.
    coverage=.15+1.0*age
    shiftx=3.2*(_noise2(x/40,z/24,15)-.5)+.12*z
    shiftz=1.7*(_noise2(x/32,z/15,42)-.5)+.046*x
    chip=_relief_at(CHIPS,(x+shiftx)/48.+.05*z/12.,(z+shiftz)/9.2+.07*_noise1(x/12,940))
    bench=_relief_at(BENCHES,(x+shiftx)/64.+.39,(z+shiftz)/18.+.38)
    grain=_relief_at(GRAIN,(x+.12*z)/11.+.2*_noise2(x/22,z/27,71),(z-.08*x)/8.,False)
    local=_relief_at(RUNNELS,(x+shiftx)/29,(z+shiftz)/39)
    granular=_relief_at(SPALLED,(x+.14*z)/36,(z+.028*x)/24)
    detail+=coverage*(.74*chip+.20*bench+.39*grain+2.45*local+1.76*granular)+.68*_failure_scars(xs,x,z)
    # Principal joints are not full-height folds. Some open near the lip, others die
    # out across a sheet or cut slightly diagonally to a ledge at the cliff foot.
    for k in range(math.floor((xs[0]-25)/14),math.ceil((xs[-1]+25)/14)+1):
        if _hash(k+899)<.43:continue
        centre=14*(k+_hash(k+19))
        z0=9.+58*_hash(k+159);span=3.8+15.5*_hash(k+727)
        line=centre+(.09+.43*_hash(k+830))*(z-z0)*(1 if _hash(k+8)>.44 else -1)
        line+=1.45*(_noise1(z/7.3,k+145)-.5)
        section=np.maximum(0,1-np.abs(z-z0)/span)
        across=(x-line)/(1.15+2.9*_hash(k+994))
        asym=np.where(across<0,1.7,.68)
        crease=np.maximum(0,1-np.abs(across)*asym)**1.65
        detail-=section*crease*(.95+3.2*_hash(k+45))

    # Unequal polygonal noses project from the shore, especially at the foot of the large brows.
    pts=np.arange(math.floor((xs[0]-100)/47),math.ceil((xs[-1]+100)/47))
    for k in pts:
        if _hash(k+19)<.49:continue
        loc=k*47+33*_hash(k+981)
        radius=7+20*_hash(k+484)
        head=6+34*_hash(k+94)
        lateral=x-loc+(.1-_hash(k+51)*.23)*z
        shoulder=np.where(lateral<0,1.+.9*_hash(k+32),.60+.42*_hash(k+32))
        footprint=np.clip((1-abs(lateral)/(radius*shoulder))*1.24,0,1)
        break_z=head+(.09+.32*_hash(k+134))*lateral
        crown=np.clip((break_z-z+base)/(.46*head),0,1)
        flank=.49+.51*crown
        detail+=footprint**1.12*crown*flank*(2.1+6.9*_hash(k+551))
    # Avoid a uniform disconnected undercut. Most headlands carry their jointed face
    # down to the shingle; sea caves occur in selected weaknesses only.
    # Breaks a few metres above the beach form recessed marine hollows and a raised lip.
    cave=np.zeros_like(z)
    for center,width,height,depth in MARINE_HOLLOWS:
        if xs[0]-24<=center<=xs[-1]+24:
            horizontal=(x-center+.19*(z-base))/width
            vertical=(z-base-1.20+.073*(x-center))/height
            dome=horizontal**2+vertical**2
            fractures=.14*(_noise2((x+.14*z)/4,(z-.08*x)/2.7,347)-.5)
            opening=np.clip((1+fractures-dome)/.50,0,1)
            rounded=opening*opening*(3-2*opening)
            cave+=depth*rounded*(1-.19*np.minimum(1,dome))
    basal=np.clip(1-t*13,0,1)
    # At the foot, projecting buttresses meet their own sloping beach surface.
    dbase=np.maximum(0,detail[:,0:1])*.96
    y-=env*detail+dbase*basal
    y+=cave
    bottom_at=_beach_z(x[:,0],y[:,0])[:,None]
    z+=np.minimum(0,bottom_at-base-.1)*basal**2
    # DTM interpolation is continuous; oblique planes add pronounced broken panels locally.
    mainfacets=(_noise1((x+.06*z)/26.7,234,True)-.5)*3.7
    y-=mainfacets*np.sin(np.pi*t)*np.clip((top-base)/28,0,1)
    # A few water undercuts run between buttresses. The upper lip is left crisp.
    y+=np.exp(-((z-base-2.4)/1.4)**2)*np.clip((_noise1(x/37,82)-.55)*2,0,1)*1.3*env
    # Return waves quarry unequal pockets into the newly revealed lower stem of
    # each buttress. The formerly buried survey return needs relief at its final height.
    pocket=_noise2((x+.35*z)/2.8,(z-.08*x)/1.75,625)
    notch=_noise2((x-.38*z)/1.34,(z+.21*x)/2.6,349)
    reach=np.clip((base+5.7-z)/4.75,0,1)*np.clip((top-base-3)/10,0,1)
    y+=reach*(.95*(pocket-.48)+.47*(notch-.54)+.48*(2*np.maximum(pocket-.41,0))**2)
    return y,z,top

def _beach_z(x,y):
    shore=shore_y(x);toe=toe_y(x);base=np.interp(x,X,BASE)
    d=y-shore; w=np.maximum(2.5,toe-shore)
    k=np.clip(d/w,0,1)
    rough=.075*(np.sin(x*1.73+y*.57)+np.sin(x*.43-y*1.33))
    heights=base*(.70*k+.30*k*k)+rough*np.sin(np.pi*k)
    # The rounded Cuckmere shingle spit continues below the moving wash without
    # the chalk platform ledge found underneath the eastern headlands.
    estuary=np.clip((x+824)/78,0,1)*np.clip((108-x)/92,0,1)
    shelf=-.24*(1-estuary)-np.maximum(0,-d)*(.054+.048*estuary)
    # Uneven algal ledges briefly emerge among wash lines.
    shelf+=np.clip(-d/4,0,1)*(.12*_noise2(x/5.5,y/3.7,94)+.24*_noise1(x/63,41)-.23)
    # In the western spit each wet swale is centimetres deep; the irregular margin
    # continues through zero height rather than jumping at the still-water datum.
    waves=(.032*np.sin(x*.49+y*.79)+.021*np.sin(y*1.16-x*.71)+.018*(2*_noise2(x/1.8,y/.9,57)-1))
    damp=np.exp(-np.square(d/8.5))
    return np.where(d<0,shelf,heights)+estuary*waves*damp

def _rubble(chalk,beach,col):
    # Mixed shingle banks and scars of previous rockfalls form separate depositional fans.
    rng=np.random.default_rng(19167)
    stones=[]
    for count, near, far, general_id in [(35200,.09,.68,0),(23500,.10,.65,1)]:
        x=rng.uniform(-2800,6000,count)
        k=rng.beta(1.3,1.4,count)
        y=toe_y(x)+(shore_y(x)-toe_y(x))*k
        radius=rng.lognormal(np.log(.27 if general_id==0 else .19),.54,count)
        size=radius*(.8+.34*rng.random(count))*(1-.42*k)
        stones.append((x,y,size,np.full(count,general_id)))
    for pos in [115,254,358,475,610,736,915,1062,1190,1350,1496,1664,1834,1928,2070,
                2179,2370,2515,2596,2742,2936,3090,3218,3420,3527,3890,4250,4750,-960,-1470]:
        spread=rng.uniform(9,29);count=int(rng.uniform(90,380))
        x=rng.normal(pos,spread,count)
        # Large blocks lodge at the cliff toe and occasional fragments roll to the wet margin.
        travel=rng.exponential(rng.uniform(2.0,5.4),count)
        y=toe_y(x)-travel
        size=np.clip(rng.lognormal(np.log(.55),.66,count),.19,3.2)*(.68+.55*np.exp(-travel/6))
        stones.append((x,y,size,np.zeros(count)))
    x,y,size,matid=[np.concatenate(a) for a in zip(*stones)]
    ok=(np.interp(x,X,CREST)>7)
    x=x[ok];y=y[ok];size=size[ok];matid=matid[ok].astype('i4')
    for mat_index,(name,material) in enumerate([("Chalkfall | jointed blocks and talus",chalk),("Flint | shingle cobbles",beach)]):
        mask=matid==mat_index;xx=x[mask];yy=y[mask];ss=size[mask];num=len(xx)
        zz=_beach_z(xx,yy)-ss*.22
        rings=6
        az=rng.uniform(-np.pi,np.pi,(num,1))
        angles=np.arange(rings)*2*np.pi/rings+az+rng.uniform(-.16,.16,(num,rings))
        sx=ss*rng.uniform(.68,1.19,num); sy=ss*rng.uniform(.5,.97,num); sz=ss*rng.uniform(.45,1.11,num)
        shape=rng.uniform(.78,1.1,(num,rings))
        blocks=[]
        slope=rng.uniform(-.24,.24,num)
        for h,r in [(-.25,.80),(.25,1.),(.84,.68)]:
            twist=rng.uniform(-.14,.14,(num,1));rr=rng.uniform(.85,1.1,(num,rings))*r*shape
            u=np.cos(angles+twist)*rr; v=np.sin(angles+twist)*rr
            blocks.append(_stack(xx[:,None]+sx[:,None]*u,yy[:,None]+sy[:,None]*v,
                    zz[:,None]+sz[:,None]*(h+slope[:,None]*u+.12*rng.normal(0,1,(num,rings)))))
        coords=np.stack(blocks,axis=1).reshape(-1,3)
        # Triangulation keeps freshly broken blocks faceted at close range.
        tris=[]
        for j in range(rings):
            k=(j+1)%rings
            for l in [0,1]:
                a=l*rings+j;b=l*rings+k
                tris.extend([(a,b,b+rings),(a,b+rings,a+rings)])
        for k in range(1,rings-1):tris.append((2*rings,2*rings+k,2*rings+k+1))
        idx=(np.arange(num,dtype='i4')[:,None,None]*3*rings+np.array(tris,dtype='i4')).reshape(-1,3)
        ob=_mesh(name,coords,idx,material,col,smooth=(mat_index==1))
        if mat_index==0:
            # Zero depth is reserved for soil, positive depths expose chalk in this material.
            _attribute(ob,'cap_depth',np.full(len(coords),20,dtype='f4'))

def _spit_shingle(col):
    """Centimetre-scale rounded flint accumulated in the Cuckmere shingle spit."""
    import bpy
    rng=np.random.default_rng(129740)
    library=bpy.data.collections.new('Cuckmere | washed pebble specimens')
    lithology=[
        (.077,.071,.058),(.090,.082,.067),(.128,.117,.099),(.053,.057,.056),
        (.189,.149,.105),(.254,.230,.202),(.348,.339,.312),(.53,.512,.455)]
    for k,base in enumerate(lithology):
        surf=Surface(f'Cuckmere pebble | lithology {k+1:02}',base,.52 if k<6 else .66)
        pores=surf.noise(surf.P,94.,2.2,'Pits and rind')
        tones=surf.ramp(pores,[(.18,tuple(v*.52 for v in base)),(.53,base),
                               (.84,tuple(min(1.,v*1.43+.018) for v in base))],'Worn flint cortex')
        mat=surf.finish(tones,surf.bump(pores,.24,.004,'Pitted surface'))
        # Rings give an asymmetrical worn stone; distinct lengths and flattening come per point.
        rings=9;points=[(0,0,-.72)];faces=[]
        for j,(z,rad) in enumerate([(-.60,.65),(-.21,.96),(.27,.92),(.60,.59)]):
            angle=2*np.pi*(np.arange(rings)+.17*(j%2))/rings
            widths=rad*rng.uniform(.87,1.13,rings)
            points+=list(zip(np.cos(angle)*widths,np.sin(angle)*widths,z+rng.uniform(-.075,.075,rings)))
        points.append((.07,-.01,.77));north=len(points)-1
        for i in range(rings):
            a=1+i;b=1+(i+1)%rings;faces.append((0,b,a))
            faces.append((north,a+3*rings,b+3*rings))
            for j in range(3):
                c=a+j*rings;d=b+j*rings
                faces.extend([(c,d,d+rings),(c,d+rings,c+rings)])
        _mesh(f'Washed flint {k+1:02}',points,faces,mat,library)
    count=122000
    x=rng.uniform(-695,-419,count);d=rng.uniform(-.85,26.,count)
    mask=rng.random(count)<(.44+.49*np.exp(-((d-4.8)/7.)**2))*(.72+.32*_noise2(x/9,d/3.4,112))
    x=x[mask];d=d[mask];n=len(x);y=shore_y(x)+d
    # The finest fraction is represented in the measured cobble shader beneath the stones.
    radius=np.clip(rng.lognormal(np.log(.054),.44,n),.03,.18)
    scale=np.column_stack((radius*rng.uniform(.92,1.63,n),radius*rng.uniform(.60,1.02,n),radius*rng.uniform(.43,.84,n)))
    rot=np.column_stack((rng.normal(0,.19,n),rng.normal(0,.20,n),rng.uniform(0,2*np.pi,n)))
    z=_beach_z(x,y)+scale[:,2]*rng.uniform(.21,.54,n)
    me=bpy.data.meshes.new('Cuckmere | flint deposits')
    me.vertices.add(n);me.vertices.foreach_set('co',np.asarray(_stack(x,y,z),dtype='f4').ravel())
    for name,data in [('pebble_axes',scale),('pebble_angle',rot)]:
        a=me.attributes.new(name,'FLOAT_VECTOR','POINT')
        a.data.foreach_set('vector',np.asarray(data,dtype='f4').ravel())
    typ=me.attributes.new('pebble_type','INT','POINT')
    typ.data.foreach_set('value',rng.choice(len(lithology),n,p=[.23,.17,.18,.10,.13,.105,.058,.027]).astype('i4'))
    ob=bpy.data.objects.new('Cuckmere spit | rounded wet flints',me);col.objects.link(ob)
    tree=bpy.data.node_groups.new('Rounded flint deposits | scale and orientation','GeometryNodeTree')
    tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    inlet=tree.nodes.new('NodeGroupInput');source=tree.nodes.new('GeometryNodeCollectionInfo')
    source.inputs['Collection'].default_value=library;source.inputs['Separate Children'].default_value=True
    source.location=(-530,110);inlet.location=(-530,270)
    inst=tree.nodes.new('GeometryNodeInstanceOnPoints');inst.location=(-90,240)
    inst.inputs['Pick Instance'].default_value=True
    tree.links.new(inlet.outputs['Geometry'],inst.inputs['Points'])
    tree.links.new(source.outputs['Instances'],inst.inputs['Instance'])
    for j,(typ,att,slot) in enumerate([('INT','pebble_type','Instance Index'),('FLOAT_VECTOR','pebble_angle','Rotation'),('FLOAT_VECTOR','pebble_axes','Scale')]):
        nd=tree.nodes.new('GeometryNodeInputNamedAttribute');nd.data_type=typ;nd.inputs['Name'].default_value=att;nd.location=(-530,-45-130*j)
        tree.links.new(nd.outputs['Attribute'],inst.inputs[slot])
    outlet=tree.nodes.new('NodeGroupOutput');outlet.location=(150,240);tree.links.new(inst.outputs['Instances'],outlet.inputs[0])
    mod=ob.modifiers.new('Editable rounded flint specimens','NODES');mod.node_group=tree


def build():
    import bpy
    col=bpy.data.collections.new("White cliffs | field-survey terrain")
    bpy.context.scene.collection.children.link(col)
    chalk,grass,beach=_chalk(),_meadow(),_beach()
    sections=[(-4100,-2000,5.),(-2000,-875,3.),(-875,-480,1.1),(-480,72,2.),(72,620,.85),
              (620,1270,1.),(1270,1890,1.),(1890,2490,1.),(2490,3040,1.),(3040,3750,.95),
              (3750,4500,2.),(4500,5600,3.2),(5600,6600,4.),(6600,7600,7.)]
    turf_d=np.unique(np.r_[np.arange(0,33,.8),np.arange(33,73,2.6),np.arange(75,170,7),
                           np.arange(170,450,12),np.arange(450,1300,30),np.arange(1300,4400,66),4350.]).astype('f4')
    for xi,xe,step in sections:
        # Shore-aligned quads keep the model human-editable at the lip and under the breakers.
        step=step*.74 if 72<=xi<3750 else step
        xx=np.linspace(xi,xe,round((xe-xi)/step)+1)
        local_caves=[(center,w) for center,w,_,_ in MARINE_HOLLOWS if (xi<center+1.5*w and xe>center-1.5*w)]
        levels=np.linspace(0,1,112 if 0<=xi<3800 else 54)
        if local_caves:
            extra=[np.arange(max(xi,center-1.5*w),min(xe,center+1.5*w),.25) for center,w in local_caves]
            # Replace the regular samples within fine zones to avoid nearly coincident edges.
            keep=np.ones(len(xx),bool)
            for center,w in local_caves:keep&=(abs(xx-center)>1.5*w)
            xx=np.unique(np.concatenate([xx[keep],np.array([xi,xe])]+extra))
            levels=np.unique(np.r_[np.arange(0,.29,.003),levels[levels>=.29]])
        yy,zz,top=_face_position(xx,levels)
        wall=_mesh(f"Chalk face | {xi:+05d} to {xe:+05d} m",_stack(xx[:,None],yy,zz),_grid_ids(len(xx),len(levels)),chalk,col)
        wall.data.set_sharp_from_angle(angle=math.radians(44))
        _attribute(wall,"cap_depth",top-zz)
        _attribute(wall,"exposure_age",_exposure_age(xx[:,None],zz))
        # Terrain x-coordinates start at the same samples as the uppermost cliff row.
        dd=turf_d[None,:];px=xx[:,None];py=edge_y(xx)[:,None]+dd
        pz=top_z(px,dd)
        meadow=_mesh(f"Downland | {xi:+05d} to {xe:+05d} m",_stack(px,py,pz),_grid_ids(len(xx),len(turf_d)),grass,col)
        _attribute(meadow,"inland",np.broadcast_to(dd,pz.shape))
        dist=np.abs(dd-path_d(px))-path_halfwidth(px)
        # The South Downs path diverts around the Cuckmere floodplain.
        dist=np.where((px>-642)&(px<50),dist+60.,dist)
        _attribute(meadow,"path_margin",dist)
        # Foreshore and intertidal platform meet the cut at its exact surveyed base.
        shore=shore_y(xx)[:,None];toe=toe_y(xx)[:,None]
        shore_x=xx
        if xi in (-875,-480):
            # Ground-level views look tangentially across the wet shingle, magnifying metre-size facets.
            # Refine only this section of the beach; keep the terrain and lip spacing economical.
            shore_x=np.linspace(xi,xe,math.ceil((xe-xi)/.24)+1)
            off=np.r_[-180.,-100.,-64.,-38.,-24.,-16.,-11.,np.arange(-8,0.01,.24)]
            ky=np.linspace(.0067,1,149)
        else:
            off=np.array([-180.,-100,-64,-38,-24,-16,-10,-7,-4,-2,-1.,0.])
            ky=np.linspace(.06,1,14)
        px=shore_x[:,None];shore=shore_y(shore_x)[:,None];toe=toe_y(shore_x)[:,None]
        yy=np.concatenate((shore+off,shore+(toe-shore)*ky),axis=1)
        zz=_beach_z(px,yy);zz[:,-1]=np.interp(shore_x,X,BASE)
        if local_caves:
            floor_length=np.zeros((len(shore_x),1))
            for center,width in local_caves:
                floor_length=np.maximum(floor_length,np.clip((width*1.5-abs(px-center))*1.25,0,11))
            # The shingle extends under the rock and remains visible inside marine recesses.
            extension=np.maximum(.3,floor_length)
            yy=np.concatenate((yy,toe+extension*.48,toe+extension),axis=1)
            zz=np.concatenate((zz,zz[:,-1:]+.017*extension,zz[:,-1:]+.043*extension),axis=1)
        bank=_mesh(f"Shingle and wave-cut platform | {xi:+05d} m",_stack(px,yy,zz),_grid_ids(len(shore_x),yy.shape[1]),beach,col)
        _attribute(bank,"shore_height",zz)
        _attribute(bank,"waterline_distance",yy-shore)
        spit=np.clip((px+824)/78,0,1)*np.clip((108-px)/92,0,1)
        _attribute(bank,'shingle_spit',np.broadcast_to(spit,yy.shape))
    _rubble(chalk,beach,col)
    _spit_shingle(col)
    pasture_surface.apply()
    col["Source"]="Contains Environment Agency information © Environment Agency copyright and/or database right 2022. Open Government Licence v3.0."
    col["Datum"]="EPSG:27700. Project origin E552120 N97600. Local MSL set at 1.55 m ODN for an intermediate tide."
    return col
