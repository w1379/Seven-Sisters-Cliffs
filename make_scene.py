from pathlib import Path
import sys, os, bpy
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import studio, terrain, coast, details, haven, lighthouse, film_edit, rainlight, haven_shore, pasture_light

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=studio.configure()
studio.daylight()
studio.broken_light()
terrain.build()
studio.summer_fields()
coast.build()
import sea_breeze
sea_breeze.apply()
haven.build()
haven_shore.build()
lighthouse.build()
if os.getenv('SS_SCOUT')!='1':
    details.build(anchors=[(355,4),(3280,4),(-876,float(-265-terrain.edge_y(-876))),(-825,3.4)])
    import scrub
    scrub.build()
    import rough_pasture
    rough_pasture.build()
pasture_light.apply()
details.dress_cottage_ground()
studio.atmosphere()
studio.cameras()
details.plant_camera()
def camera(n):
    return next(o for o in scene.objects if o.type=='CAMERA' and o.name.startswith(n+' |'))
late=studio.evening(scene,camera('12'))
rainlight.build(scene,camera('13'))
pasture_light.afternoon(scene,camera('06'))
film_edit.build(scene,late,camera('09'),camera('11'),camera('12'))
if os.getenv('SS_SCOUT')!='1':
    sys.path.insert(0,str(ROOT/'work/pasture-finish'))
    import canopy as birling_canopy
    import ground as birling_ground
    import meadow_colour
    birling_canopy.apply()
    birling_ground.apply()
    meadow_colour.apply()
guide=ROOT/'THIRD_PARTY.md'
if guide.exists():
    t=bpy.data.texts.new('START HERE | 场景说明与来源');t.write(guide.read_text(encoding='utf8'))
bpy.ops.file.pack_all()
scene.render.filepath='//renders/Seven Sisters'
out=Path(os.getenv('SS_OUTPUT',str(ROOT/'Seven Sisters.blend')))
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
print('SAVED ARTIST SCENE',out,flush=True)
