"""Build the extended native edit, then publish a portable copy with two editable audio stems."""
from pathlib import Path
import sys

import bpy


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
from film_edit import _shot_grade


CUT = "Film | The Chalk Coast • Extended"
PROJECT = ROOT / "film" / "The Chalk Coast - Extended.blend"
ORDER = [
    ("09", 120, "Glide over Haven Brow"),
    ("11", 84, "At the waterline"),
    ("10", 96, "Wind through the knapweed"),
    ("14", 96, "Water against the groynes"),
    ("06", 96, "A shower at Coastguard Cottages"),
    ("12", 84, "Last light at Birling"),
]


def create_visual():
    from insert_art import build
    base = bpy.data.scenes["Film | The chalk coast"]
    sources = {strip.scene_camera.name[:2]: (strip.scene, strip.scene_camera)
               for strip in base.sequence_editor.strips if strip.type == "SCENE"}
    inserts = build()
    assert set(inserts) == {"10", "14", "06"}
    for number, (scene, camera) in inserts.items():
        assert camera.name in scene.objects
        scene.frame_start, scene.frame_end = 1, 96
        scene.camera = camera
        render = scene.render
        render.resolution_x, render.resolution_y, render.resolution_percentage = 1920, 816, 100
        render.fps, render.fps_base = 24, 1
        render.pixel_aspect_x = render.pixel_aspect_y = 1
        render.use_sequencer = False
        scene["Insert camera"] = number
    sources.update(inserts)
    edit = bpy.data.scenes.new(CUT)
    edit.frame_start, edit.frame_end = 1, 576
    render = edit.render
    render.engine = "CYCLES"
    render.resolution_x, render.resolution_y, render.resolution_percentage = 1920, 816, 100
    render.fps, render.fps_base = 24, 1
    render.use_sequencer = True
    render.use_compositing = False
    render.use_sequencer_override_scene_strip = False
    render.image_settings.media_type = "VIDEO"
    render.ffmpeg.format = "MPEG4"
    render.ffmpeg.codec = "H264"
    render.ffmpeg.audio_codec = "AAC"
    render.ffmpeg.audio_channels = "STEREO"
    render.ffmpeg.audio_mixrate = 48000
    render.ffmpeg.audio_bitrate = 320
    render.filepath = "//The Chalk Coast - Native extended edit"
    edit.sequencer_colorspace_settings.name = "Linear Rec.709"
    edit.display_settings.display_device = base.display_settings.display_device
    edit.view_settings.view_transform = "Standard"
    edit.view_settings.look = "None"
    timeline = edit.sequence_editor_create()
    grade = {}
    first = 1
    for index, (number, length, name) in enumerate(ORDER, 1):
        source, camera = sources[number]
        assert source.frame_start == 1
        label = f"{index:02d} | {name}"
        strip = timeline.strips.new_scene(label, source, channel=3, frame_start=first)
        strip.scene_input, strip.scene_camera = "CAMERA", camera
        strip.transform.scale_x = strip.transform.scale_y = 1920 / source.render.resolution_x
        strip.right_handle = first + length
        strip.blend_type = "REPLACE"
        strip["Camera ID"] = number
        if source not in grade:
            grade[source] = _shot_grade(source)
        strip.modifiers.new("Camera colour", "COMPOSITOR").node_group = grade[source]
        edit.timeline_markers.new(name, frame=first)
        first += length
    assert first == 577
    edit.frame_set(1)
    bpy.context.window.scene = edit
    bpy.context.preferences.filepaths.save_version = 0



def publish():
    edit = bpy.data.scenes[CUT]
    assert len([s for s in edit.sequence_editor.strips if s.type == "SCENE"]) == 6
    for ch, name, label in [(1, "sea", "Sussex shingle | Sea and backwash"),
                            (2, "music", "Music | Background score")]:
        path = HERE / "audio" / (name + ".wav")
        strip = edit.sequence_editor.strips.new_sound(label, str(path), channel=ch, frame_start=1)
        strip.right_handle = 577
        strip.sound.pack()
        strip.sound.filepath = bpy.path.relpath(str(path))
        assert strip.sound.packed_file and strip.right_handle == 577
    local_note = HERE / "credits.txt"
    text = bpy.data.texts.new("Film credits and editing notes")
    text.write(local_note.read_text(encoding="utf8"))
    edit["Edition"] = "Birling Sunset Cut | original aerial opening and revised sunset meadow"
    edit.frame_set(1)
    bpy.context.window.scene = edit
    # Opening the file exposes the actual six camera cuts and the individual audio faders.
    layout = bpy.context.window.screen
    area = max((a for a in layout.areas if a.type in {"VIEW_3D", "SEQUENCE_EDITOR"}),
               key=lambda a: a.width * a.height, default=None)
    if area:
        area.type = "SEQUENCE_EDITOR"
        area.spaces.active.view_type = "SEQUENCER_PREVIEW"
        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        if region:
            with bpy.context.temp_override(area=area, region=region):
                if bpy.ops.sequencer.view_all.poll():
                    bpy.ops.sequencer.view_all()
    bpy.context.preferences.filepaths.save_version = 0
    PROJECT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(PROJECT), compress=True)
    print("EXTENDED NATIVE EDIT READY", PROJECT, flush=True)


if __name__ == "__main__":
    create_visual()
    publish()
