"""Batch render selected editable cameras, without modifying the saved scene."""
from pathlib import Path
import os,sys,bpy,time
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
import studio
if os.getenv('SS_SCENE'):
    bpy.context.window.scene=bpy.data.scenes[os.environ['SS_SCENE']]
studio.gpu()
s=bpy.context.scene
w=int(os.environ.get('SS_WIDTH',960));h=int(os.environ.get('SS_HEIGHT',round(w*9/16)))
s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100
s.cycles.samples=int(os.environ.get('SS_SAMPLES',8));s.cycles.adaptive_threshold=float(os.environ.get('SS_THRESHOLD','.045'))
s.render.image_settings.file_format=os.environ.get('SS_FORMAT','JPEG');s.render.image_settings.quality=93
if s.render.image_settings.file_format=='PNG':
    s.render.image_settings.color_depth=os.getenv('SS_DEPTH','8')
    s.render.image_settings.compression=int(os.getenv('SS_COMPRESS','30'))
s.render.use_persistent_data=True
out=Path(os.environ.get('SS_OUTDIR',root/'work'/'proofs'));out.mkdir(exist_ok=True,parents=True)
names={'01':'Haven Brow','02':'Seven Sisters','03':'Birling Gap','04':'Chalk and flint','05':'South Downs Way','06':'Cuckmere Haven','07':'Tidal shelves','08':'Chalk grassland','09':'Channel flight','10':'Knapweed above the Channel','11':'At the surf line','12':'Last light at Birling','13':'Sunbreak on Haven Brow','14':'The shingle spit'}
for cam in os.environ.get('SS_CAMERAS','01,02,03,04,05,06,07,08').split(','):
    s.camera=next(o for o in s.objects if o.type=='CAMERA' and o.name.startswith(cam+' |'))
    if 'SS_FILM' not in os.environ and 'SS_HEIGHT' not in os.environ:
        s.render.resolution_x,s.render.resolution_y=(round(w*.75),w) if cam=='07' else (w,round(w*.75)) if cam=='10' else (w,round(w*.64)) if cam in ('13','14') else (w,h)
    if 'SS_FILM' in os.environ:
        s.frame_start=int(os.getenv('SS_FIRST','1'));s.frame_end=int(os.getenv('SS_LAST','144'))
        s.render.filepath=str(out/'Channel-')
        bpy.ops.render.render(animation=True)
    else:
        s.frame_set(int(os.environ.get('SS_FRAME','1')))
        s.render.filepath=str(out/(cam+' - '+names[cam]+s.render.file_extension))
        start=time.perf_counter()
        bpy.ops.render.render(write_still=True,scene=s.name)
        print('PROOF SAVED',str(s.render.filepath),round(time.perf_counter()-start,1),'seconds',flush=True)
