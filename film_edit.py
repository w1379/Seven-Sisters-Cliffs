"""A native, frame-accurate three-shot edit in a dedicated Blender scene."""
from pathlib import Path

import bpy


def _shot_grade(source):
    """Bake each camera scene's OCIO view, look and exposure before the edit's Standard display."""
    t=bpy.data.node_groups.new('Film colour | '+source.name,'CompositorNodeTree')
    t.is_strip_modifier=True
    for direction in ['INPUT','OUTPUT']:
        t.interface.new_socket(name='Image',in_out=direction,socket_type='NodeSocketColor')
    inp=t.nodes.new('NodeGroupInput');inp.location=(-560,0)
    gain=t.nodes.new('CompositorNodeExposure');gain.location=(-360,0)
    gain.inputs['Exposure'].default_value=source.view_settings.exposure
    view=t.nodes.new('CompositorNodeConvertToDisplay');view.location=(-145,0)
    view.display_settings.display_device=source.display_settings.display_device
    view.view_settings.view_transform=source.view_settings.view_transform;view.view_settings.look=source.view_settings.look
    view.label=source.view_settings.view_transform
    standard=t.nodes.new('CompositorNodeConvertToDisplay');standard.location=(95,0)
    standard.display_settings.display_device=source.display_settings.display_device
    standard.view_settings.view_transform='Standard';standard.view_settings.look='None'
    standard.inputs['Invert'].default_value=True;standard.label='Return the graded image to linear'
    output=t.nodes.new('NodeGroupOutput');output.location=(340,0)
    for a,b in [(inp,gain),(gain,view),(view,standard),(standard,output)]:
        t.links.new(a.outputs['Image'],b.inputs['Image'])
    return t


def build(day, evening, first_cam, second_cam, last_cam):
    root=Path(__file__).resolve().parent
    edit=bpy.data.scenes.new('Film | The chalk coast')
    edit.frame_start=1
    edit.frame_end=288
    r=edit.render
    r.engine=day.render.engine
    r.resolution_x,r.resolution_y,r.resolution_percentage=1920,816,100
    r.fps,r.fps_base=24,1.0
    r.pixel_aspect_x=r.pixel_aspect_y=1.0
    r.use_sequencer=True
    r.use_compositing=False
    r.use_sequencer_override_scene_strip=False
    edit.sequencer_colorspace_settings.name='Linear Rec.709'
    edit.display_settings.display_device=day.display_settings.display_device
    edit.view_settings.view_transform='Standard'
    edit.view_settings.look='None'
    r.image_settings.media_type='VIDEO'
    r.ffmpeg.format='MPEG4'
    r.ffmpeg.codec='H264'
    r.ffmpeg.constant_rate_factor='HIGH'
    r.ffmpeg.audio_codec='AAC'
    r.ffmpeg.audio_bitrate=192
    r.ffmpeg.audio_mixrate=48000
    r.ffmpeg.audio_channels='STEREO'
    r.filepath='//film/The chalk coast - native edit'

    timeline=edit.sequence_editor_create()
    grades={source:_shot_grade(source) for source in (day,evening)}
    shots=[('01  |  The eastward folds',day,first_cam,120),
           ('02  |  At the waterline',day,second_cam,84),
           ('03  |  Evening on the Downs',evening,last_cam,84)]
    start=1
    for title,scene,camera,frames in shots:
        strip=timeline.strips.new_scene(title,scene,channel=2,frame_start=start)
        strip.scene_input='CAMERA'
        strip.scene_camera=camera
        # A scene strip starts at 1:1 pixels. Fit the horizontal camera gate and crop top/bottom.
        # This matches rendering the original camera directly at the film's wide aspect ratio.
        strip.transform.scale_x=r.resolution_x/scene.render.resolution_x
        strip.transform.scale_y=strip.transform.scale_x
        strip.right_handle=start+frames
        strip.blend_type='REPLACE'
        strip.modifiers.new('Camera colour | '+scene.name,'COMPOSITOR').node_group=grades[scene]
        edit.timeline_markers.new(title,frame=start)
        start+=frames
    ambience=timeline.strips.new_sound('Sussex shingle  |  waves and backwash',str(root/'film'/'Channel ambience.wav'),channel=1,frame_start=1)
    ambience.right_handle=289
    ambience.sound.pack()
    ambience.sound.filepath='//film/Channel ambience.wav'
    ambience['Field recording']='Waves on Brighton beach • dickiedrummer, November 2016 • Freesound 368389, CC0.'
    ambience['Edit']='Stereo, 48 kHz. The 12-second recording includes a 0.38-second fade in and a 0.85-second fade out.'
    edit.frame_set(1)
    if bpy.context.window and bpy.context.window.scene!=day:
        bpy.context.window.scene=day
    return edit
