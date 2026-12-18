"""Blender background export. Only Lume's own validated GLB is imported."""
import sys
from pathlib import Path
import bpy
root=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(root/'model.glb'))
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.length_unit='MILLIMETERS'
scene.unit_settings.scale_length=1.0
for o in scene.objects:
    if o.type=='MESH':
        o.name='Lume 3D'
        o.select_set(True)
        bpy.context.view_layer.objects.active=o
        for f in o.data.polygons:
            f.use_smooth=True
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            s=area.spaces.active
            s.clip_start=.0001
            s.region_3d.view_distance=max(o.dimensions)*2
            s.region_3d.view_location=(0,0,o.dimensions.z/2)
            s.shading.color_type='VERTEX'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'model.blend'),compress=True)

