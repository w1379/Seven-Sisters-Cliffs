"""Render the selected timeline camera at the production gate and sample count."""
from pathlib import Path
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import studio

shot, *selection = sys.argv[sys.argv.index("--") + 1:]
edit = bpy.data.scenes["Film | The Chalk Coast • Extended"]
strip = next(s for s in edit.sequence_editor.strips if s.type == "SCENE" and s["Camera ID"] == shot)
scene = strip.scene
bpy.context.window.scene = scene
scene.camera = strip.scene_camera
studio.gpu()
render = scene.render
botanical = shot == "10"
render.resolution_x, render.resolution_y = (2560,1088) if botanical else (1920,816)
render.pixel_aspect_x = render.pixel_aspect_y = 1
render.resolution_percentage = 100
render.use_persistent_data = True
render.use_border = render.use_sequencer = False
render.image_settings.media_type = "IMAGE"
render.image_settings.file_format = "PNG"
render.image_settings.color_mode, render.image_settings.color_depth = "RGB","16"
render.image_settings.compression = 20
scene.cycles.samples = {"09":30,"11":32,"10":84,"14":40,"06":36,"12":30}[shot]
scene.cycles.adaptive_threshold = .020 if botanical else .032 if shot in ("14","06") else .036
scene.cycles.use_adaptive_sampling = scene.cycles.use_denoising = True
scene.cycles.use_animated_seed = False
out = ROOT / "outputs" / "native" / shot
out.mkdir(parents=True, exist_ok=True)
count = int(strip.right_handle - strip.left_handle)
for n in (list(map(int, selection)) or range(1, count+1)):
    if not 1 <= n <= count:
        raise ValueError(f"Frame {n} outside this shot (1–{count})")
    scene.frame_set(n)
    filename = out / f"frame_{n:04d}.png"
    temp = filename.with_suffix(".partial.png")
    render.filepath = str(temp)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    temp.replace(filename)
