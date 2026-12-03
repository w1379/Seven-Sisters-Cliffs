"""The low, rough vegetation of the Haven Brow slopes and sheltered Cuckmere barrier."""
from pathlib import Path
import math,random,bpy,numpy as np
import details,terrain
ROOT=Path(__file__).resolve().parent

def pixels(filename):
    im=bpy.data.images.load(str(ROOT/'assets/survey'/filename),check_existing=True)
    im.colorspace_settings.name='Non-Color'
    w,h=im.size[:];q=np.empty(w*h*4,dtype='f4');im.pixels.foreach_get(q);return q.reshape(h,w,4)
def sample(im,x,y,x0,y0,dx,dy):
    i=np.clip(((x-x0)*im.shape[1]/dx).astype('i4'),0,im.shape[1]-1)
    j=np.clip(((y-y0)*im.shape[0]/dy).astype('i4'),0,im.shape[0]-1)
    return im[j,i,:3]
def specimens():
    lib=bpy.data.collections.new('Specimens | rough fescue, downland herbs and sea kale')
    mats=[details.pigment('Fescue | blue-green leaf',(.083,.109,.038),(.230,.263,.098),.14),
          details.pigment('Brome | straw and awns',(.216,.173,.072),(.492,.380,.186),.17),
          details.pigment('Creeping herbs | dark green blades',(.072,.095,.035),(.198,.229,.084),.22),
          details.pigment('Sea kale | waxy glaucous leaf',(.075,.122,.103),(.221,.300,.241),.19)]
    for i in range(9):
        r=random.Random(2104+i*775);g=details.Geometry()
        if i<6:
            # Open tufts of brome and fescue break up short grazing in the dry coombes.
            for j in range(r.randint(7,15)):
                az=r.uniform(0,math.tau);rad=r.random()**.64*r.uniform(.25,.73);x=rad*math.cos(az);y=rad*math.sin(az)
                for k in range(r.randrange(14,32)):
                    a=r.uniform(0,math.tau);ll=r.uniform(.075,.255);hh=r.uniform(.065,.235)
                    g.blade((x+r.gauss(0,.044),y+r.gauss(0,.044),-.012),a,ll,hh,r.uniform(.003,.008),.43,r.choice((0,1,1,2) if i%2 else (0,0,1,2)),r,r.uniform(.48,1))
                for k in range(r.randrange(1,5)):
                    az=r.uniform(0,math.tau);z=r.uniform(.20,.52)
                    tip=(x+.14*math.cos(az),y+.14*math.sin(az),z)
                    g.stem((x,y,-.01),tip,.0021,.0013,1,3)
                    for a in range(5):
                        h=z-.02*a
                        g.stem((tip[0],tip[1],h),(tip[0]+.027*math.cos(az+a),tip[1]+.023*math.sin(az+a),h+.041),.005,.0007,1,3)
        else:
            for j in range(r.randint(9,16)):
                a=j*2.399+.29*r.random();ll=r.uniform(.22,.47);ww=r.uniform(.050,.105);hh=r.uniform(.065,.19)
                rows=[]
                for k in range(11):
                    u=k/10;l=ll*u;z=hh*(math.sin(u*2.5)*1.3+u*.43)
                    w=ww*(math.sin(math.pi*u)**.71)*(1+.24*math.sin(u*21+a))
                    cross=[]
                    for v in (-1,0,1):
                        cross.append(g.point((math.cos(a)*l-math.sin(a)*v*w,math.sin(a)*l+math.cos(a)*v*w,z+.021*(1-abs(v))+.014*math.cos(u*27+a)*abs(v)),.43+.45*u))
                    if rows:
                        for s in range(2):g.polygon((rows[-1][s],cross[s],cross[s+1],rows[-1][s+1]),3)
                    rows.append(cross)
        g.make_object(f'{i:02d} | '+('Rough brome and fescue' if i<6 else 'Crambe maritima'),lib,mats)
    return lib

def build():
    root=bpy.data.collections.new('West bank and Haven Brow | rough sward and shingle flora');bpy.context.scene.collection.children.link(root)
    lib=specimens();group=details.instance_group(lib);group.name='Rough chalk grassland | sea breeze'
    ground=details.Ground(terrain)
    atlas=pixels('chalk-pasture-fabric.jpg');canopy=pixels('first-return-canopy.png')
    paths=pixels('western-paths.png');bar=pixels('haven-barrier.png')
    rng=np.random.default_rng(7739)
    cx=rng.uniform(-130,1005,9500);cy=terrain.edge_y(cx)+rng.uniform(1.,650.,len(cx))
    weights=sample(atlas,cx,cy,-1140,-350,3810,1760)
    canopy_factor=sample(canopy,cx,cy,-2000,-800,8400,4000)[:,1]
    p=np.clip((weights[:,2]-.37)*1.9,.025,1)*(1-canopy_factor)**3
    keep=rng.random(len(cx))<p;cx=cx[keep];cy=cy[keep];wid=rng.uniform(.85,6.6,len(cx))
    n=rng.integers(8,59,len(cx));cx=np.repeat(cx,n);cy=np.repeat(cy,n);wid=np.repeat(wid,n)
    x=cx+rng.normal(0,wid);y=cy+rng.normal(0,wid*.74)
    d=y-terrain.edge_y(x);ok=(d>.14)&(sample(paths,x,y,-1200,-550,2880,1770)[:,0]<.18)
    x,y=x[ok],y[ok]
    species=rng.integers(0,6,len(x));scale=rng.uniform(.48,1.35,len(x))
    plants=[(x,y,species,scale)]
    x=rng.uniform(-700,35,27000);y=terrain.edge_y(x)+rng.uniform(7,194,len(x))
    a=sample(bar,x,y,-865,-510,975,770)
    ok=(a[:,0]<.87)&(rng.random(len(x))<(.32*a[:,2]**3+.14*a[:,1]**3))
    plants.append((x[ok],y[ok],rng.integers(6,9,np.count_nonzero(ok)),rng.uniform(.44,1.24,np.count_nonzero(ok))))
    for label,(x,y,sp,sc) in zip(('Rough grass islands | on Haven Brow','Sea kale | vegetated shingle'),plants):
        verts=[];kinds=[];ang=[];sizes=[]
        for i,(px,py,kind,sz) in enumerate(zip(x,y,sp,sc)):
            z=ground.z(px,py,py-terrain.edge_y(px))
            if z is None:continue
            verts.append((px,py,z-.012));kinds.append(int(kind))
            ang.extend((rng.uniform(-.09,.09),rng.uniform(-.09,.15),rng.uniform(0,math.tau)))
            sizes.extend((sz*rng.uniform(.80,1.19),sz*rng.uniform(.82,1.16),sz*rng.uniform(.77,1.22)))
        details.point_object(label,root,verts,kinds,ang,sizes,group)
        print(label,len(verts),flush=True)
