"""Repair the two photographed Birling-side thickets and the distant Friston tree line."""
import bmesh
import bpy
import numpy as np

VERSION='Birling foliage v1'


def coords(mesh):
    p=np.empty(len(mesh.vertices)*3,dtype='f4');mesh.vertices.foreach_get('co',p)
    return p.reshape(-1,3)


def feather(x,y,area):
    cx,cy,rx,ry=area
    r=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)
    u=np.clip((1-r)/.27,0,1)
    return u*u*(3-2*u)


def scrub_zone(x,y):
    return np.maximum(feather(x,y,(2736,213,205,153)),
                      feather(x,y,(3372,47,116,81)))


def forest_zone(x,y):
    return feather(x,y,(1502,1035,315,469))


def hashed(i,j,k):
    # Spatially stable random samples, including in the negative local coordinates.
    value=np.sin(i*127.1+j*311.7+k*61.51)*43758.5453123
    return value-np.floor(value)


def field(x,y,metres,k):
    x=np.asarray(x,dtype='f8')/metres;y=np.asarray(y,dtype='f8')/metres
    i=np.floor(x);j=np.floor(y);a=x-i;b=y-j
    a=a*a*(3-2*a);b=b*b*(3-2*b)
    return (1-b)*((1-a)*hashed(i,j,k)+a*hashed(i+1,j,k))+b*((1-a)*hashed(i,j+1,k)+a*hashed(i+1,j+1,k))


def crowns(x,y,spacing):
    # Unequal, overlapping tree crowns. The maximum joins the high points rather
    # than engraving evenly spaced lines into a surveyed woodland floor.
    x=x.astype('f8');y=y.astype('f8');gx=np.floor(x/spacing);gy=np.floor(y/spacing)
    top=np.full(len(x),-2.)
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            i=gx+dx;j=gy+dy
            cx=(i+.10+.80*hashed(i,j,1))*spacing
            cy=(j+.10+.80*hashed(i,j,2))*spacing
            r=spacing*(.59+.40*hashed(i,j,3));ratio=.76+.4*hashed(i,j,4)
            d=((x-cx)/r)**2+((y-cy)/(ratio*r))**2
            arch=np.sqrt(np.maximum(0,1-d))*(1.18+.97*hashed(i,j,5))-.91
            top=np.maximum(top,arch)
    return top


def shrubs(obj):
    m=obj.data
    if m.get(VERSION):return 0
    p=coords(m);x,y=p[:,:2].T;z= scrub_zone(x,y);k=np.flatnonzero(z>.001)
    if not len(k):return 0
    x=x[k].astype('f8');y=y[k].astype('f8');weight=z[k]
    a=(field(x,y,13.5,60)-.5)*2
    b=(field(x,y,5.2,61)-.5)*2
    c=(field(x,y,25.9,24)-.5)*2
    count=len(k);rng=np.random.default_rng(140219);young=rng.uniform(-1,1,count)
    growth=m.attributes['Growth'];lean=m.attributes['Lean']
    s=np.empty(p.size,'f4');growth.data.foreach_get('vector',s);s=s.reshape(-1,3)
    r=np.empty(p.size,'f4');lean.data.foreach_get('vector',r);r=r.reshape(-1,3)
    # Existing plants had a median 2.1 by 1.9 m spread to 1.0 m height. Narrow
    # some outer crowns while raising older leaders and leaving low, interlocking skirts.
    s[k,0]*=1+weight*(-.095+.14*a+.105*young+.047*b)
    s[k,1]*=1+weight*(-.091+.08*a-.093*young+.062*b)
    s[k,2]*=1+weight*(.24+.37*a+.20*b+.22*young+.08*c)
    r[k,0]+=weight*(.105*c+.10*young)
    r[k,1]+=weight*(.13*a-.075*young)
    growth.data.foreach_set('vector',s.ravel());lean.data.foreach_set('vector',r.ravel())
    m[VERSION]=True;m.update()
    return count


def thicket(obj):
    m=obj.data
    if m.get(VERSION):return 0
    p=coords(m);x,y=p[:,:2].T;weight=scrub_zone(x,y)
    ids=np.flatnonzero(weight>.001);x=x[ids].astype('f8');y=y[ids].astype('f8')
    # From this shallow direction the interpolated skin connected reflective
    # horizontal slivers between real leaves. Show isolated rounded leaders and more
    # of the true, darker foliage between them while retaining connected thickets.
    broad=field(x,y,8.9,11);small=field(x,y,3.35,52)
    p[ids,2]+=weight[ids]*(-.43+.56*(broad-.5)+.35*(small-.5)+.145*crowns(x,y,7))
    m.vertices.foreach_set('co',p.ravel());m.update();m[VERSION]=True
    return len(ids)


def woodland(obj):
    m=obj.data
    if m.get(VERSION):return 0
    # The original woodland grid is 8 m. Its long straight spans silhouette
    # as dark pyramids against the western sky. Soften only these measured samples.
    p=coords(m);w=forest_zone(p[:,0],p[:,1]);e=np.empty(len(m.edges)*2,'i4');m.edges.foreach_get('vertices',e);e=e.reshape(-1,2)
    counts=np.bincount(e.ravel(),minlength=len(p));n=np.maximum(counts,1)
    delta=np.zeros(len(p),'f8')
    sm=p[:,2].astype('f8')
    for _ in range(3):
        neigh=np.bincount(e[:,0],weights=sm[e[:,1]],minlength=len(p))+np.bincount(e[:,1],weights=sm[e[:,0]],minlength=len(p))
        delta=(neigh/n-sm)*w*.43
        sm+=delta
    p[:,2]=sm;m.vertices.foreach_set('co',p.ravel());m.update()
    bm=bmesh.new();bm.from_mesh(m)
    selected=[edge for edge in bm.edges if w[edge.verts[0].index]>.002 and w[edge.verts[1].index]>.002]
    bmesh.ops.subdivide_edges(bm,edges=selected,cuts=3,use_grid_fill=True,smooth=0)
    bm.to_mesh(m);bm.free();m.update()
    p=coords(m);w=forest_zone(p[:,0],p[:,1]);ids=np.flatnonzero(w>.001);x,y=p[ids,0],p[ids,1]
    top=crowns(x,y,8.1);minor=field(x,y,3.9,82);age=field(x,y,18.,83)
    p[ids,2]+=w[ids]*(1.47*top+.44*(minor-.5)+.30*(age-.5)-.34)
    m.vertices.foreach_set('co',p.ravel())
    a=m.attributes.get('Tissue age')
    if a:
        vals=np.empty(len(p),'f4');a.data.foreach_get('value',vals)
        tint=np.clip(.72+.13*top+.22*(age-.5)+.13*(minor-.5),.30,.99)
        vals[ids]=(1-w[ids])*vals[ids]+w[ids]*tint
        a.data.foreach_set('value',vals)
    m.update();m[VERSION]=True
    return len(ids)


def woodland_edges(obj):
    m=obj.data
    marker='Birling foliage | sheltered woodland edge'
    if m.get(marker):return 0
    # The source DTM–DSM mesh has an open upper surface. At a grazing view, light
    # can pass below a raised boundary. Give the actual mapped forest edge a leafy
    # shoulder and a darker skirt; disconnected clearings outside the canopy stay open.
    p=coords(m);w=forest_zone(p[:,0],p[:,1])
    bm=bmesh.new();bm.from_mesh(m);bm.normal_update()
    edges=[e for e in bm.edges if e.is_boundary and min(w[v.index] for v in e.verts)>.015]
    if not edges:
        bm.free();m[marker]=True;return 0
    age=bm.verts.layers.float.get('Tissue age');layers={}
    for e in edges:
        for v in e.verts:
            k=v.index
            if k in layers:continue
            x,y,z=p[k];depth=(6.5+2.9*float(hashed(x,y,30)))*w[k]
            # Hedges narrow toward their trunks. The sloping sides are faint
            # against the existing real leaves that fringe this same polygon.
            dx=-v.normal.x*.44*w[k];dy=-v.normal.y*.44*w[k]
            shoulder=bm.verts.new((x+.35*dx,y+.35*dy,z-depth*.25))
            lower=bm.verts.new((x+dx,y+dy,z-depth))
            if age is not None:
                shoulder[age]=v[age]*.79;lower[age]=v[age]*.56
            layers[k]=(shoulder,lower)
    for e in edges:
        loop=e.link_loops[0];a,b=loop.vert,loop.link_loop_next.vert
        sa,la=layers[a.index];sb,lb=layers[b.index]
        for ring in ((b,a,sa,sb),(sb,sa,la,lb)):
            face=bm.faces.new(ring);face.smooth=True
    bm.to_mesh(m);bm.free();m.update();m[marker]=True
    return len(edges)


def apply():
    col=bpy.data.collections['Field margins | blackthorn, hawthorn and gorse']
    stand=next(o for o in col.objects if o.name.startswith('Coombe thickets'))
    skin=next(o for o in col.objects if o.name.startswith('Haven Brow and coombes'))
    fringe=next(o for o in col.objects if o.name.startswith('Friston Forest'))
    return {'scrub_instances':shrubs(stand),'thicket_samples':thicket(skin),
            'woodland_samples':woodland(fringe),'sheltered_edges':woodland_edges(fringe)}
