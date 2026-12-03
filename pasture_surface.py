"""Haven Brow and the valley-side slope, meshed directly in local horizontal metres."""
from pathlib import Path
import numpy as np

with np.load(Path(__file__).resolve().parent/'assets/survey/haven_brow_ground.npz') as data:
    ORIGIN=data['origin'];HEIGHT=.01*data['height_cm'].astype('f4')
    HEEL=.01*data['heel_cm'].astype('f4')


def smooth(a,b,x):
    f=np.clip((x-a)/(b-a),0,1)
    return f*f*(3-2*f)


def sample(raster,u,v):
    u=np.clip(u,0,raster.shape[1]-1.001);v=np.clip(v,0,raster.shape[0]-1.001)
    i=u.astype('i4');j=v.astype('i4');u-=i;v-=j
    return (1-v)*((1-u)*raster[j,i]+u*raster[j,i+1])+v*((1-u)*raster[j+1,i]+u*raster[j+1,i+1])


def height(x,y,inland,coarse):
    """Use the one-metre raster in fixed XY; join the exact cliff lip and neighbouring terrain."""
    x,y,inland,coarse=np.broadcast_arrays(x,y,inland,coarse)
    heel=(x>0)&(x<43)&(y>-100)&(y<30)
    keep=(x>-480)&(x<620)&(y>ORIGIN[1])&(y<614)&((inland>0)|heel)
    if not np.any(keep):return coarse
    xx=x[keep];yy=y[keep];d=inland[keep]
    sampled=sample(HEIGHT,xx-ORIGIN[0],yy-ORIGIN[1])
    blend=(smooth(-480,-452,xx)*smooth(620,584,xx)*smooth(614,520,yy)*smooth(0,7.5,d))
    out=coarse.copy();out[keep]+=blend*(sampled-coarse[keep])
    if np.any(heel):
        hx=x[heel];hy=y[heel];clipped=sample(HEEL,hx*4,(hy+100)*4)
        f=smooth(0,10,hx)*smooth(43,27,hx)*smooth(-100,-89,hy)*smooth(30,14,hy)
        out[heel]+=f*(clipped-out[heel])
    return out


def _join_columns(a,b,ia,ib):
    # Step to the closest edge midpoint, keeping cells small even where the rim turns inland.
    sa=.5*(a[:-1]+a[1:]);sb=.5*(b[:-1]+b[1:]);order=np.argsort(np.concatenate((sa,sb)),kind='stable');left=order<len(sa)
    ix=ia+np.cumsum(left)-left;iy=ib+np.cumsum(~left)-(~left)
    return np.column_stack((ix,iy,np.where(left,ix+1,iy+1)))


def apply():
    import bpy
    import terrain as t
    for ob in list(bpy.context.scene.objects):
        if not ob.name.startswith(('Downland | -0480 to +0072','Downland | +0072 to +0620')):continue
        old=ob.data
        if old.get('Fixed XY survey'):continue
        positions=np.empty(len(old.vertices)*3,dtype='f4');old.vertices.foreach_get('co',positions);positions=positions.reshape(-1,3)
        first=np.r_[True,np.diff(positions[:,0])!=0];xx,rim_y,rim_z=positions[first].T
        local_cols=positions[:np.count_nonzero(positions[:,0]==xx[0]),1]-rim_y[0]
        # The last row of the actual editable chalk mesh is authoritative at the contact.
        wall=bpy.data.objects.get(ob.name.replace('Downland |','Chalk face |',1))
        if wall is not None:
            points=np.empty(len(wall.data.vertices)*3,dtype='f4');wall.data.vertices.foreach_get('co',points);points=points.reshape(-1,3)
            ends=points[np.r_[np.diff(points[:,0])!=0,True]]
            rim_y=np.interp(xx,ends[:,0],ends[:,1]);rim_z=np.interp(xx,ends[:,0],ends[:,2])
        x=np.unique(np.r_[xx,np.arange(max(-112.,xx[0]),min(96.,xx[-1]),.75),np.arange(max(10.,xx[0]),min(23.,xx[-1]),.20)])
        # Include the original boundary samples; very close additional columns would make slivers.
        add=np.setdiff1d(x,xx);right=np.clip(np.searchsorted(xx,add),1,len(xx)-1)
        add=add[(np.minimum(abs(add-xx[right]),abs(add-xx[right-1]))>.13)];x=np.sort(np.r_[xx,add]);base=np.interp(x,xx,rim_y)
        rows=[];points=[];faces=[];inlands=[];margins=[];n=0;prev_i=0
        near=np.r_[np.arange(-220.,95.,1.),np.arange(95.,240.,1.6),np.arange(240.,440.,2.8),np.arange(440.,570.,4.)]
        for k,(at,edge) in enumerate(zip(x,base)):
            if at in (-480.,620.):
                yy=edge+local_cols
            else:
                # In the valley, strictly world-aligned rows cut across the former transect fold.
                contact=edge+np.array([0.,.50,1.25,2.25,3.5]);grid=near[near>contact[-1]+.7]
                rest=edge+local_cols;rest=rest[rest>=574]
                yy=np.concatenate((contact,grid,rest))
            dd=yy-t.edge_y(at);zz=t.top_z(at,dd)
            # New lip vertices between the rock samples lie directly on the original chalk mesh edge.
            zz[0]=np.interp(at,xx,rim_z);dd[0]=0
            points.append(np.column_stack((np.full(len(yy),at),yy,zz)).astype('f4'))
            inlands.append(dd.astype('f4'));margins.append(np.asarray(abs(dd-t.path_d(at))-t.path_halfwidth(at)+(60 if -642<at<50 else 0),dtype='f4'))
            if k:faces.append(_join_columns(rows[-1],yy,prev_i,n).astype('i4'))
            rows.append(yy);prev_i=n;n+=len(yy)
        label=ob.name;mat=old.materials[0];collection=ob.users_collection[0]
        other=t._mesh(label+' | surveyed mesh',np.concatenate(points),np.concatenate(faces),mat,collection)
        t._attribute(other,'inland',np.concatenate(inlands));t._attribute(other,'path_margin',np.concatenate(margins))
        other.data['Fixed XY survey']='Environment Agency 1 m DTM, cross-slope horizontal sampling at Haven Brow'
        ob.data=other.data;bpy.data.objects.remove(other,do_unlink=True)
        if old.users==0:bpy.data.meshes.remove(old)
        print('Haven ground:',label,n,'vertices',flush=True)
