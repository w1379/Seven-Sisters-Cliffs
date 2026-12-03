"""Run inside Blender. Inspect the packed media, cuts, camera and Birling meadow."""
from hashlib import sha256
import json
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
expected = json.loads((ROOT / "tools/inputs.json").read_text(encoding="utf8"))["files"]
edit = bpy.data.scenes["Film | The Chalk Coast • Extended"]
video = sorted((s for s in edit.sequence_editor.strips if s.type == "SCENE"), key=lambda s:s.left_handle)
assert (edit.frame_start, edit.frame_end, edit.render.fps, edit.render.fps_base) == (1,576,24,1)
assert (edit.render.resolution_x, edit.render.resolution_y) == (1920,816)
assert [(s["Camera ID"], s.left_handle, s.right_handle) for s in video] == [
    ("09",1,121), ("11",121,205), ("10",205,301), ("14",301,397), ("06",397,493), ("12",493,577)]
for strip in video:
    assert strip.scene_camera and strip.scene_camera.name in strip.scene.objects
    assert strip.scene_input == "CAMERA"
    assert any(m.type == "COMPOSITOR" and m.node_group for m in strip.modifiers)
opening = video[0]
opening.scene.frame_set(1)
assert abs(opening.scene_camera.data.lens - 42) < .01
assert (opening.scene_camera.location - __import__("mathutils").Vector((40,-262,133))).length < .01
assert bpy.data.node_groups.get("Birling | curing on the open chalk shoulders")
assert any(keys.key_blocks.get("Birling | pasture survey relief") for keys in bpy.data.shape_keys)
assert not list(bpy.data.libraries)
images = [i for i in bpy.data.images if i.source == "FILE"]
assert all(i.packed_file and i.packed_file.size for i in images)
audio = sorted((s for s in edit.sequence_editor.strips if s.type == "SOUND"),key=lambda s:s.channel)
assert len(audio) == 2
for track, stem in zip(audio, ("sea", "music")):
    assert (track.left_handle,track.right_handle,track.mute) == (1,577,False)
    assert sha256(track.sound.packed_file.data).hexdigest() == expected[f"work/extended/audio/{stem}.wav"]
print(f"Verified 6 cuts, original 42 mm opening, Birling meadow, {len(images)} packed images and 2 stems.")
